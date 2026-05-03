# Phase 4: ChatKit Integration - Context

**Gathered:** 2026-05-03
**Status:** Ready for planning

<domain>
## Phase Boundary

The backend mounts ChatKit's `ChatKitServer` (subclass `AgentKitServer`) natively at `POST /api/chatkit`, with `PgChatKitStore` as the **only** write path for ChatKit thread/item state (Pitfall #1). The pre-chat name screen submits `{user_name}` to `POST /api/chatkit/session`, which atomically (1) inserts a `Conversation` row carrying `user_name` and a freshly-generated `conversation_id` (= ChatKit `thread_id`), (2) sets an HttpOnly signed-JWT user-session cookie (sliding 1h TTL) bound to that `conversation_id`, (3) calls `openai.chatkit.sessions.create(...)` to mint a `client_secret`, (4) returns `{client_secret, conversation_id}`. All subsequent `/api/chatkit*` calls (POST `/api/chatkit`, POST `/api/chatkit/refresh`, attachments) require the cookie via a router-level FastAPI dep that mirrors Phase 3's `Depends(get_current_admin)` pattern.

Attachments live on a Docker volume mounted at `/app/runtime_attachments/` (mirrors Phase 2 D-13 CRM `/api/images/` pattern); metadata in a new `chatkit_attachments` table owned by Phase 4's own Alembic migration; MIME validated server-side via `filetype.py` (pure-Python, no libmagic system dep) with a 25MB cap and the locked allowlist from SC3 (`image/png`, `image/jpeg`, `image/webp`, `application/pdf`); reject 413 (oversize) / 415 (claimed-vs-sniffed mismatch or allowlist miss).

`respond()` is a stub echo (a no-op `Agent[ChatKitUserContext]` piped through `chatkit.agents.stream_agent_response` so the Phase 5 swap is one-line: replace the no-op echo Agent with `await self._agents_factory.build_triage(agent_ctx.db)` + add `hooks=PersistRunHooks(agent_ctx)`). SC5 verification ("thread + item rows persist exactly once via the Store") falls out of using `stream_agent_response` because that helper triggers `Store.add_thread_item` once per `ThreadItem`.

Production-secret enforcement: Phase 3 D-04 explicitly deferred two entries to Phase 4. Phase 4 adds `chatkit_domain_key: "domain_pk_local_dev"` and `user_session_secret: "user-session-secret-change-me"` to the `_DEV_DEFAULTS` dict in `app/settings.py`. The existing `@model_validator(mode='after')` gate (Phase 3 D-05) iterates over `_DEV_DEFAULTS` — adding entries is sufficient; no validator code change needed.

This phase locks in the **ChatKit-as-transport, Postgres-as-source-of-truth** contract that Phase 5 (Multi-Agent AI Core + PersistRunHooks) and Phase 6 (Admin REST + WebSocket Live Stream) build on.

**Out of scope for Phase 4** (covered elsewhere):
- Real Agents SDK orchestration (triage + 3 subagents, handoffs, dynamic `AgentFactory`, dynamic `/v1/models` load) — Phase 5 (AI-01..AI-10)
- `PersistRunHooks` writing normalised `Turn` + `ToolCall` rows + Prometheus metric observations — Phase 5 (OBS-01..OBS-05)
- `ConversationBus` in-process pub/sub + admin WebSocket fan-out — Phase 5 (OBS-05) + Phase 6 (WS-01..WS-04)
- Per-agent `input_guardrail` for prompt-injection detection on document-derived context (Pitfall #10 second half) — Phase 5 (AI-08)
- Per-agent least-privilege tool subsets (Order Lookup read-only; only Returns/Cancel mutates) — Phase 5 (AI-03)
- Admin REST endpoints (`/conversations`, `/agents`, `/stats`) and admin WebSocket — Phase 6
- User frontend pre-chat name screen + ChatKit panel — Phase 7 (UFE-01..UFE-07)
- Grafana provisioning + cassette-based LLM mocks for fully-offline `make test` — Phase 8 (TOOL-* + TEST-05)
- Attachment retention/cleanup (volume grows monotonically in v1) — Phase 8 demo seed (POL-01) or fork-time (FORK_CHECKLIST §3)
- AUTH-05 / AUTH-06 admin-frontend JWT storage — Phase 7

</domain>

<decisions>
## Implementation Decisions

### User-session identity (user-selected)

- **D-01:** **HttpOnly cookie identity model.** Backend issues a `Set-Cookie` at `/api/chatkit/session` time. Subsequent `/api/chatkit` and `/api/chatkit/refresh` requests carry the cookie automatically. Aligns with **Pitfall #11** ("the `name` input is *not* authentication — it's a label; the session cookie is what authenticates"). XSS-resistant; no `localStorage`. Commercial forks swap the user-session cookie for real auth (OAuth, magic link, etc.) by replacing the cookie issuance + verification helper without touching the chat path.

  **Architectural contradiction resolved:** ARCHITECTURE.md §3.8 currently calls `/api/chatkit*` "public — protected only by ChatKit's own session token mechanism." Phase 4 explicitly resolves this in favor of Pitfall #11's stricter posture (cookie-protected). Researcher to consider a clarifying edit to ARCHITECTURE.md §3.8 at planning time.

- **D-02 [informational]:** **One-call mint at `/api/chatkit/session` — atomic.** *Note: SUPERSEDED by D-19 in `<post_research_reconciliation>` below. The `client_secret` minting in step 4 + `client_secret` field in step 5's return body are no longer applicable; self-hosted ChatKit needs neither. Steps 1-3 still hold (body validation + Conversation row + Set-Cookie). Tagged informational so the decision-coverage gate skips it.* Original wording preserved as historical context: Single FastAPI endpoint does:
  1. Validate body `{user_name: str}` (length 1..255, stripped, non-empty).
  2. INSERT a `Conversation` row with `user_name` + freshly-generated `conversation_id` (UUID v4).
  3. Issue `Set-Cookie` carrying a signed JWT (HS256, `USER_SESSION_SECRET`, exp = now + 3600s).
  4. Call `openai.chatkit.sessions.create(...)` to mint a `client_secret` (live OpenAI in dev/prod; mocked in tests via the layered LLM-mocking strategy from Phase 1 D-14).
  5. Return JSON `{client_secret, conversation_id}`.

  Frontend (Phase 7) only knows one chat-init endpoint. Cookie is bound BEFORE `client_secret` is returned — `client_secret` cannot leak without the cookie also being set on the same response. **Researcher MUST NOT introduce a separate `/api/users/session` endpoint.**

- **D-03:** **Cookie payload = signed JWT (HS256), separate `USER_SESSION_SECRET`.** Reuses Phase 3's PyJWT helper at `services/backend/app/auth/jwt.py` (which already enforces `algorithms=["HS256"]` list defense AND `options={"require": ["sub", "iat", "exp"]}` required-claim enforcement per Phase 3 D-09 + 03-11 gap closure). Stateless — no DB roundtrip per `/api/chatkit` hit; matches single-worker uvicorn (BEND-07).

  Payload (4 claims, mirroring admin-side defense-in-depth):
  ```python
  {
      "sub": str(conversation_id),    # UUID; required claim
      "user_name": str,                # the captured name; admin sees this
      "iat": int,                      # required claim
      "exp": int,                      # iat + USER_SESSION_TTL_SECONDS; required claim
  }
  ```

  Signed with a **separate** `USER_SESSION_SECRET` (NOT `JWT_SECRET`). Rationale: a leaked `JWT_SECRET` would compromise both admin auth and user sessions; separation gives independent rotation per FORK_CHECKLIST §2. Phase 4 adds:
  - New env var `USER_SESSION_SECRET` (Settings field `user_session_secret: SecretStr`).
  - `"user_session_secret": "user-session-secret-change-me"` entry to `_DEV_DEFAULTS` dict in `app/settings.py` (D-12).
  - New env var `USER_SESSION_TTL_SECONDS=3600` (Settings field `user_session_ttl_seconds: int = 3600`).

  Implementation seam: a new module `services/backend/app/auth/user_session.py` mirroring `services/backend/app/auth/jwt.py` — separate `encode_user_session(...)` / `decode_user_session(...)` pair (the cleanest seam) OR extending `encode_token`/`decode_token` with a `secret` parameter. Researcher's call; **separate module is preferred** because the user-session cookie has a different shape (4 claims vs admin's 4-but-different) and the cleaner separation makes the fork story easier.

- **D-04:** **Sliding 1h TTL refreshed on `/api/chatkit` activity.** Every successful `/api/chatkit` and `/api/chatkit/refresh` request reissues a `Set-Cookie` with `exp = now + 3600s`. Idle for >1h → cookie missing/expired → 401 → FE detects the 401 and re-prompts the name screen.

  Implementation: a FastAPI dep `get_user_session(...)` reads the cookie, decodes the JWT (with the same defensive `ValueError` + `jwt.InvalidTokenError` catch from Phase 3 03-11 gap closure), validates `exp`, and on success issues a new cookie via `Response.set_cookie(...)` before the handler returns. This dep is router-level on the `/api/chatkit` cookie-protected subset (matching Phase 3 D-10 admin pattern of router-level `Depends(get_current_admin)`).

  **Set-Cookie attributes** (Claude's discretion to refine — defaults below):
  - `HttpOnly` — mandatory; XSS protection.
  - `SameSite=Lax` — cross-origin subdomain in dev; not `Strict` because that breaks the pre-chat → chat redirect; not `None` because that requires `Secure` and drops the "demo on plain HTTP" path.
  - `Secure` — mandatory in production (gated by `settings.environment == "production"`); opt-out in development for `localhost` over plain HTTP.
  - `Path=/api/chatkit` — scoped to the chat path; doesn't bleed into `/api/admin`. Phase 6 admin endpoints are unaffected.
  - Cookie name: `agentkit_user_session`.

### Attachment storage + metadata (user-selected)

- **D-05:** **Local Docker volume for byte storage.** Named volume `backend_attachments` mounted at `/app/runtime_attachments/` inside the backend container; configured in:
  - `services/backend/Dockerfile` — declare `VOLUME /app/runtime_attachments` if needed (planner's call).
  - `docker-compose.yml` — backend service spec gets `volumes: - backend_attachments:/app/runtime_attachments`; top-level `volumes:` block declares `backend_attachments:` named volume.
  - `docker-compose.override.yml` — same volume mount on the dev overlay (bind mounts are unchanged).

  Backend writes from `POST /api/chatkit/attachments/{id}/upload`; reads from `GET /api/chatkit/attachments/{id}/content`. Mirrors Phase 2 D-13 CRM `/api/images/` runtime-volume pattern. Survives container restart; commercial forks replace `app/chatkit/attachments.py` to swap in S3 / GCS / Azure Blob without touching the chat code path. **Researcher MUST NOT pick MinIO or Postgres bytea.**

- **D-06:** **Dedicated `chatkit_attachments` table.** Phase 4 owns its own Alembic migration (separate from Phase 3's initial migration). Schema:

  ```python
  # services/backend/app/persistence/models/chatkit_attachment.py
  class ChatKitAttachment(Base):
      __tablename__ = "chatkit_attachments"

      id: Mapped[str] = mapped_column(String(255), primary_key=True)  # ChatKit-issued
      org_id: Mapped[uuid.UUID] = mapped_column(
          nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
      )
      conversation_id: Mapped[uuid.UUID] = mapped_column(
          ForeignKey("conversations.id"), nullable=False, index=True,
      )
      filename: Mapped[str] = mapped_column(String(512), nullable=False)
      sniffed_mime: Mapped[str] = mapped_column(String(64), nullable=False)
      claimed_mime: Mapped[str] = mapped_column(String(64), nullable=False)
      size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
      created_at: Mapped[datetime] = mapped_column(
          DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False,
      )

      __table_args__ = (
          Index("ix_chatkit_attachments_org_id_id", "org_id", "id"),
      )
  ```

  All 4 mitigations from Pitfall #9 are already in `services/backend/alembic/env.py` from Phase 3 — Phase 4's migration generates via `make migrate-backend-revision MSG="add chatkit_attachments table"` and runs via `make migrate-backend`. Re-export the new module in `services/backend/app/persistence/models/__init__.py` for autogenerate (Phase 3 D-15 pattern).

  Phase 3 D-08 explicitly deferred this table to Phase 4. **Researcher MUST NOT pick "JSONB-only on `chatkit_items`" or "both."**

- **D-07:** **`filetype.py` for MIME sniffing (pure-Python, no libmagic).** Reject paths:
  1. Reject 413 (oversize) — both client-side (advisory; clients lie per Pitfall #10) AND server-side (`Content-Length > 26_214_400` OR streamed bytes exceed cap mid-upload).
  2. Read first ~262 bytes (filetype's recommended buffer); call `filetype.guess(buffer)`.
  3. If `guess is None` OR `guess.mime not in {"image/png", "image/jpeg", "image/webp", "application/pdf"}`: reject 415 (allowlist miss).
  4. If `guess.mime != claimed Content-Type` from upload form: reject 415 (MIME mismatch — claim vs sniff).
  5. Persist bytes to `/app/runtime_attachments/{attachment_id}{ext}` (where `{ext}` derives from `guess.extension`).
  6. INSERT a `chatkit_attachments` row with `(id, conversation_id, filename, sniffed_mime, claimed_mime, size_bytes, created_at, org_id)`.

  Add `filetype>=1.2` to `services/backend/pyproject.toml` runtime deps. Pure Python — no `apt-get install libmagic1` in the Dockerfile runtime stage. **Researcher MUST NOT pick `python-magic`.**

- **D-08:** **25MB attachment cap.** `MAX_ATTACHMENT_BYTES = 26_214_400` (constant in `app/chatkit/attachments.py` OR env-driven via Settings — researcher decides; env-driven is more flexible, hardcoded is simpler). Comfortable headroom for fat PDFs (multi-page invoices, manuals); under OpenAI's 32MB PDF tier. Allowlist locked from SC3 (PNG/JPEG/WEBP/PDF) — already covers the demo's needs.

### Claude's Discretion

The user did not select these gray areas — researcher and planner pick concrete details aligned with the locked decisions above and the CRM/backend precedents from Phase 2/3.

- **D-09 (delegated):** **Stub `respond()` shape — closest-to-Phase-5 echo.** Implement a no-op echo Agent so the Phase 5 swap is one line: replace `echo_agent` with `await self._agents_factory.build_triage(agent_ctx.db)` and add `hooks=PersistRunHooks(agent_ctx)` to the `Runner.run_streamed(...)` call.

  Sketch:
  ```python
  # services/backend/app/chatkit/server.py
  class AgentKitServer(ChatKitServer[ChatKitUserContext]):
      async def respond(self, thread, item, context):
          agent_ctx = AgentKitContext.build(
              thread=thread, request_context=context,
              store=self.store,
              # Phase 5 will add: bus=self._bus, db=session, repos=...
          )
          # Phase 4: hardcoded no-op echo agent; Phase 5 swaps in factory + hooks.
          echo_agent = Agent[ChatKitUserContext](
              name="EchoAgent",
              model=settings.echo_stub_model,  # e.g. "gpt-5.4-mini"
              instructions=(
                  "You are a Phase 4 echo stub. Return the user's last message "
                  "verbatim, prefixed with '[Phase 4 echo] '. Phase 5 will replace "
                  "you with a real triage agent."
              ),
              tools=[],
          )
          input_items = [...]   # ChatKit history → Agents-SDK input format via chatkit.agents helper
          result = Runner.run_streamed(echo_agent, input_items, context=agent_ctx)
          async for ev in stream_agent_response(
              agent_ctx, result, converter=ResponseStreamConverter(),
          ):
              yield ev
  ```

  This satisfies SC5 because `stream_agent_response` triggers `Store.add_thread_item` exactly once per `ThreadItem`. **Test posture:** the echo Agent's actual OpenAI call is mocked at the `openai` client level via the layered LLM-mocking strategy (Phase 1 D-14 unit-mocks layer). Researcher to verify whether Agents SDK can run with a fake/local model adapter or whether the test fixture must monkeypatch `Runner.run_streamed`. Either approach is acceptable; the constraint is "respond() persists thread + item rows in Postgres exactly once via the Store."

- **D-10 (delegated):** **CORS / cross-origin posture — `CORSMiddleware` with env-driven allowlist.** Add to `services/backend/app/main.py`:

  ```python
  from fastapi.middleware.cors import CORSMiddleware
  app.add_middleware(
      CORSMiddleware,
      allow_origins=settings.frontend_origins,
      allow_credentials=True,            # CRITICAL for cookie-based auth (D-01..D-04)
      allow_methods=["GET", "POST", "OPTIONS"],
      allow_headers=["*"],               # researcher refines if ChatKit's SSE shape needs specifics
  )
  ```

  New env var `FRONTEND_ORIGINS` (comma-separated); default `http://localhost:5173` for dev. Settings field `frontend_origins: list[str]` parsed from CSV via `field_validator`. `allow_credentials=True` is mandatory for the cookie to traverse cross-origin requests from Phase 7's user-FE on `:5173` to backend on `:8000`.

  Phase 7 admin-frontend (different port) lands later; whoever adds the admin FE port to `FRONTEND_ORIGINS` does so in their own phase. Phase 8 demo profile collapses origins via nginx → `FRONTEND_ORIGINS` becomes the demo URL.

- **D-11 (delegated):** **`/api/chatkit/refresh` wire shape.** Match `openai-chatkit`'s `getClientSecret(currentToken)` client-side helper (FE provides current token; backend rotates). Concrete:
  - `POST /api/chatkit/refresh`, body `{current_client_secret: str | None}`, requires user-session cookie (router-level `Depends(get_user_session)` — same as `/api/chatkit`).
  - Calls `openai.chatkit.sessions.refresh(...)` (verify exact API name from `openai-chatkit==1.6.3` docs at the start of the phase per the ROADMAP research flag).
  - Returns `{client_secret, expires_at}` for the FE to swap into the live ChatKit panel.
  - Sliding cookie behavior identical to `/api/chatkit` (D-04).

- **D-12 (delegated):** **`CHATKIT_DOMAIN_KEY` + `USER_SESSION_SECRET` production gates.** Phase 3 D-04 explicitly deferred adding the ChatKit domain key to the Phase 4 `_DEV_DEFAULTS`. Phase 4 adds **two** entries (one new in this discussion: USER_SESSION_SECRET):

  ```python
  # services/backend/app/settings.py — Phase 4 additions
  _DEV_DEFAULTS = {
      "jwt_secret": "dev-secret-change-me",
      "admin_password": "admin-change-me",
      "openai_api_key": "sk-REPLACE-ME",
      "chatkit_domain_key": "domain_pk_local_dev",      # Phase 4 addition (CHAT-06)
      "user_session_secret": "user-session-secret-change-me",  # Phase 4 addition (D-03)
  }
  ```

  Add Settings fields:
  - `chatkit_domain_key: SecretStr` (required; reads `CHATKIT_DOMAIN_KEY` from `.env`).
  - `user_session_secret: SecretStr` (required; reads `USER_SESSION_SECRET` from `.env`; Phase 4 must add this to `.env.example`).
  - `user_session_ttl_seconds: int = 3600` (reads `USER_SESSION_TTL_SECONDS` from `.env`).
  - `frontend_origins: list[str] = ["http://localhost:5173"]` (CSV parse via `field_validator`).
  - `echo_stub_model: str = "gpt-5.4-mini"` (researcher's call on whether to env-drive or hardcode the stub model name; convenient for testing).

  Module docstring updates to mention the two new gated keys (existing module docstring D-04 carve-out: "Phase 4 will add the ChatKit domain key entry"). The existing `@model_validator(mode='after')` gate fires for ALL keys in `_DEV_DEFAULTS` — adding entries is sufficient; **no validator code change needed.**

- **D-13 (delegated):** **Test posture mirrors Phase 3 (D-16).** Add to `services/backend/tests/`:
  - `test_chatkit_session.py` — unit tests for `/api/chatkit/session`: name validation (1..255, stripped, non-empty), Conversation row insert, cookie issued (Set-Cookie present + correct attrs), mocked `openai.chatkit.sessions.create`, returned `{client_secret, conversation_id}` shape.
  - `test_user_session_cookie.py` — unit tests for the `get_user_session` FastAPI dep: valid JWT cookie → user session loaded; expired → 401; missing → 401; tampered signature → 401; sliding refresh issues new `Set-Cookie` on a fresh cookie.
  - `test_attachment_validation.py` — fixture-driven: 25MB+1 byte rejected 413; PNG bytes with `claimed=image/jpeg` rejected 415 (MIME mismatch); fake `.exe` with `claimed=image/png` rejected 415 (allowlist miss); valid PNG accepted; `chatkit_attachments` row inserted with `sniffed_mime`, `claimed_mime`, `size_bytes`, `filename`.
  - `test_settings_chatkit.py` — extend Phase 3's `test_settings.py` with two new prod-gate cases: `chatkit_domain_key` placeholder fires; `user_session_secret` placeholder fires. Demo/development still skip.
  - `test_chatkit_endpoint_smoke.py` — integration: with `respond()` returning the echo stub, `POST /api/chatkit` persists thread + item rows in Postgres exactly once (assertions on `chatkit_threads` + `chatkit_items` row counts pre/post). Verifies SC5.

  Mock `openai.chatkit.sessions.create/refresh` + `Runner.run_streamed` via dep-injection at test fixture level (no real OpenAI calls in tests; aligns with Phase 1 D-14 layered LLM-mocking strategy unit layer).

- **D-14 (delegated):** **`pyproject.toml` deps for Phase 4.** Runtime additions to `services/backend/pyproject.toml`:
  - `openai-chatkit>=1.6,<2` (locked in STACK.md).
  - `openai-agents>=0.15,<1` (locked in STACK.md; Phase 5 also pins this — Phase 4 needs the `Agent` class for the echo stub).
  - `openai>=2.33` (locked in STACK.md; transitive dep of openai-chatkit + openai-agents).
  - `filetype>=1.2` (D-07 — MIME sniffing).
  - `python-multipart>=0.0.20` — verify whether Phase 3 already pinned this; FastAPI brings it transitively but explicit pinning is required for ChatKit's customer-support sample's multipart upload pattern. Add it explicitly if not present.

  Dev deps: no additions (pytest + httpx + pytest-asyncio already in place from Phase 3).

  Pitfall F lockstep: `.pre-commit-config.yaml` Ruff version stays in sync with `pyproject.toml`. Phase 4 doesn't bump Ruff; only adds runtime deps.

- **D-15 (delegated):** **`.env.example` updates required by Phase 4** (the only spec edits Phase 4 makes outside its own service):
  - `USER_SESSION_SECRET=user-session-secret-change-me` (D-03; required; gated in prod via `_DEV_DEFAULTS`).
  - `USER_SESSION_TTL_SECONDS=3600` (D-04; default 1h sliding).
  - `FRONTEND_ORIGINS=http://localhost:5173` (D-10; CORS allowlist; comma-separated for multiple origins).
  - Optional: `MAX_ATTACHMENT_BYTES=26214400` (D-08 — researcher decides whether to env-drive or hardcode in code).
  - Optional: `ECHO_STUB_MODEL=gpt-5.4-mini` (D-09 — researcher decides whether to env-drive or hardcode).
  - **Already present** (no Phase 4 edit needed): `CHATKIT_DOMAIN_KEY=domain_pk_local_dev` (Phase 1), `OPENAI_API_KEY=sk-REPLACE-ME` (Phase 1), `VITE_CHATKIT_DOMAIN_KEY=${CHATKIT_DOMAIN_KEY}` (Phase 1).
  - All new variables get `[Phase 4]` group tags in the `.env.example` comments per Phase 1 D-04 calcified pattern.

- **D-16 (delegated):** **Prompt-injection guardrail posture for document-derived context — deferred to Phase 5.** Pitfall #10's second half ("untrusted-source" tagging on tool calls from document context) is NOT implemented in Phase 4 — agents land in Phase 5 and that's where `input_guardrail` and per-agent tool-subset boundaries take effect (AI-08 + AI-03). Phase 4 only enforces the size/type/sniff boundary on the storage layer; Phase 5 owns the agentic-side guardrails. Pitfall #10 is mapped to BOTH Phase 4 (Demo Hardening) and Phase 5 (AI Core) per the pitfall doc.

  Phase 4 captures attachment metadata in the `chatkit_attachments` row (D-06); Phase 5 `PersistRunHooks` can read from `chatkit_attachments` to tag tool calls with attachment provenance later if desired. No Phase 4 code change for this beyond ensuring the table is queryable (the FK + index are in place).

- **D-17 (delegated):** **`/api/chatkit/attachments/{id}/content` per-conversation auth + cache headers.** Per OpenAI's production guidance (Pitfall #10): "Authorize access to threads and attachments based on your own user and tenant model. Even single-tenant, do per-user authorization on the attachment fetch endpoint, so attachments from session A can't be loaded into session B."

  Implementation:
  - The content endpoint requires the user-session cookie (router-level `Depends(get_user_session)` — same as the rest of `/api/chatkit`).
  - Verify in handler that `conversation_id` from the JWT cookie matches the attachment's `conversation_id` row. Reject 403 if mismatch.
  - Cache-Control: `private, max-age=300` (5min FE-side cache; private because per-user). The 5min TTL reduces redundant fetches if the FE re-renders the same attachment on a turn refresh.

- **D-18 (delegated):** **`chatkit_attachments` cleanup/retention — write-only in Phase 4.** Phase 4 implements upload + serve only; no cleanup, no retention policy, no quota enforcement. Volume grows monotonically. Handled later by:
  - FORK_CHECKLIST §3 ("Wipe demo data") — covers volume reset on commercial fork.
  - Phase 8 demo seed (POL-01) may add a `make wipe-attachments` target if needed.
  - v2 admin-management UI (FUT-03) could expose a per-conversation "delete attachment" button.

  No Phase 4 work for cleanup.

### Folded Todos
None — no pending todos matched this phase (`gsd-sdk query todo.match-phase 4` ran clean).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level (must-read)
- `.planning/PROJECT.md` — §"Active" requirements (rows 3, 9-10, 11 of the active list — backend with ChatKit + Agents SDK, native ChatKit + Agents media handling); §"Constraints" (Tech stack — AI: ChatKit server-hosted + Agents SDK + GPT-5 family — locked); §"Key Decisions" (Backend DB is source of truth for conversations; REST default + WS for live-chat-history streaming; Single-tenant; Don't wrap ChatKit/Agents primitives behind unnecessary abstractions).
- `.planning/REQUIREMENTS.md` — Phase 4 maps to: **CHAT-01, CHAT-02, CHAT-03, CHAT-04, CHAT-05, CHAT-06** (6 requirements). UFE-* (Phase 7 user-FE), AFE-* (Phase 7 admin-FE), AI-* + OBS-* (Phase 5) are out of scope here.
- `.planning/ROADMAP.md` §"Phase 4: ChatKit Integration" — Goal, 5 success criteria (all directly addressed by D-01..D-08), guardrails referencing PITFALLS #1, #2, #10, #11. **Research flag (load-bearing):** "ChatKit token-refresh mechanics, `getClientSecret(currentToken)` client-side pattern, attachment storage convention — verify against current SDK at the start of this phase." This research is required before plan write.
- `CLAUDE.md` — Convention summary; "Conventions" section is authoritative:
  - "Don't wrap ChatKit / Agents SDK primitives. No `BaseAgent`, no `IChatService`. Allowed wrappers are exactly: the `Store` impl, `function_tool` definitions for the dummy CRM, the `RequestContext` dataclass, and `AdminAuthService`. The fork story depends on this." → Phase 4 produces the `Store` impl (`PgChatKitStore`) and the `RequestContext`/`ChatKitUserContext` dataclass; nothing else.
  - "Backend Postgres is the source of truth for conversations. ChatKit hosted state is treated as transport. The single `Store[RequestContext]` subclass is the only thread-state write path."
  - "REST default; WebSocket only for the admin live conversation-detail stream. No WS proliferation." → Phase 4's chat path is REST + ChatKit's own SSE; no WS.
  - "Single-worker uvicorn in v1." → user-session cookie can be stateless (signed JWT) without distributed-revocation concerns.

### Stack & architecture (must-read for planner)
- `.planning/research/STACK.md`:
  - §"Idiomatic ChatKit + Agents SDK Patterns":
    - **Mounting the ChatKit server on FastAPI** — single POST endpoint, do NOT abstract; reference shape from `openai-chatkit-advanced-samples/examples/customer-support/backend/app/main.py`.
    - **Persisting to Postgres without breaking ChatKit** — implement a custom `chatkit.server.Store` subclass; the only change at the ChatKit layer.
    - The `chatkit.agents.stream_agent_response` helper is the official Agents SDK ↔ ChatKit bridge; do not reimplement.
    - Attachments — add `POST/PUT /chatkit/attachments/{id}/upload` and `GET /chatkit/attachments/{id}/content` exactly as the customer-support sample does.
  - §"Core Technologies — Main Backend": `openai-chatkit==1.6.3`, `openai-agents==0.15.0`, `openai>=2.33`. Released 2026-03-04 / 2026-04-23 — verify current versions at planning time per the ROADMAP research flag.
  - §"What NOT to Use": `passlib`, `python-jose`, custom `AgentRunner` wrappers, `Runner.run_sync` (Pitfall #6 lint rule from Phase 1).
  - §"Idiomatic ChatKit + Agents SDK Patterns" → **Mock `openai.chatkit.sessions` + `Runner.run_streamed` in tests** — aligns with D-13.

- `.planning/research/ARCHITECTURE.md`:
  - **§3.1** — Module shape (`app/chatkit/{server.py, store.py, context.py, attachments.py}` directory layout; `app/api/chatkit.py` router file; reference for D-05/D-09/D-12 file additions).
  - **§3.2** — ChatKit ↔ FastAPI mounting — single POST handler delegating to `ChatKitServer.process()`; **APIRouter NOT sub-app** (D-09 mounting style). Code sketch with the `StreamingResponse` for SSE responses (locked).
  - **§3.3** — `AgentKitServer(ChatKitServer[ChatKitUserContext])` subclass; `respond()` shape; `chatkit.agents.stream_agent_response` is the official bridge (D-09 references this directly).
  - **§3.5** — Persistence layer; `chatkit_threads` + `chatkit_items` already shipped Phase 3 EMPTY; `chatkit_attachments` is NEW in Phase 4 (D-06). Two-table strategy for ChatKit JSONB blobs is intentional ("ChatKit's docs explicitly recommend prefer serializing thread items as JSON so schema changes do not break storage").
  - **§3.8** — Auth — **the apparent "ChatKit endpoints are public" framing is resolved by D-01 in favor of Pitfall #11's stricter cookie-protected posture.** Researcher to consider a clarifying edit at planning time.
  - **§6** — `chatkit_attachments` table reference and the `POST /api/chatkit/attachments/{id}/upload` + `GET /api/chatkit/attachments/{id}/content` REST surface (locks D-05/D-06 contract).
  - **§11 Pattern 1** — ChatKit-as-transport, normalised-tables-as-truth (locks Pitfall #1 mitigation strategy).

- `.planning/research/PITFALLS.md`:
  - **#1** Treating ChatKit hosted state as canonical alongside Postgres → `PgChatKitStore` is THE write path; no parallel writes from other code paths. SC5 ("persist thread + item rows in Postgres exactly once") is the verification.
  - **#2** Wrapping ChatKit / Agents SDK behind custom abstractions → `AgentKitServer` subclass + `PgChatKitStore` + `ChatKitUserContext` dataclass + (Phase 5) `function_tool` defs are the ONLY allowed wrappers. No `ConversationService`, no `IChatKitGateway`, no `MyAgent`.
  - **#10** ChatKit attachments — D-05..D-08 implements the size cap + MIME sniff + allowlist on the Phase 4 server side. Per-agent least-privilege (read-only Order Lookup; only Returns/Cancel mutates) is Phase 5 (AI-03). The `input_guardrail` for prompt-injection from document context is Phase 5 (AI-08).
  - **#11** ChatKit `client_secret` / domain-key misconfiguration → D-01..D-04 implements the cookie-protected session model (resolves the apparent ARCHITECTURE.md §3.8 contradiction); D-12 implements the production-secret gate via `_DEV_DEFAULTS` extension. Phase 4 owns the COMPLETE Pitfall #11 mitigation.

- `.planning/research/SUMMARY.md` — Cross-cutting research synthesis.
- `.planning/research/FEATURES.md` — Feature matrix (ChatKit chat panel row).

### Phase 1-3 carry-forward (locked)
- `.planning/phases/01-foundation-build-harness/01-CONTEXT.md` — Phase 4 inherits:
  - **D-04** production-shape Dockerfile (Phase 4 adds runtime deps via pyproject.toml; volume mount on docker-compose.yml).
  - **D-07** hyphenated `<action>-<service>` Make-target naming (Phase 4 adds NO new Make targets — `migrate-backend` and `test-backend` already exist).
  - **D-08** container-as-canonical-execution (Phase 4 runs Alembic + tests via `docker compose exec -T backend uv run …`).
  - **D-12** `org_id` ADR (`chatkit_attachments` carries it per D-06).
  - **D-14** Layered LLM-mocking strategy (Phase 4 IS the first phase to use AI-related mocks — `openai.chatkit.sessions` + the echo-stub Agent).

- `.planning/phases/02-dummy-crm-service-seed/02-CONTEXT.md` — Phase 4 inherits:
  - **D-13** runtime-volume pattern (Phase 4 mirrors for `/app/runtime_attachments/`).
  - **D-15** test posture (pytest + httpx `AsyncClient` pattern Phase 4 reuses for chatkit endpoints).
  - **Pitfall #14 architectural seam** — backend's CRM client is Phase 5; Phase 4 does NOT add a CRM client.

- `.planning/phases/03-backend-foundations-admin-auth/03-CONTEXT.md` — Phase 4 inherits:
  - **D-08** — Phase 3's 7 models + Alembic migration shipped `chatkit_threads` + `chatkit_items` + `Conversation` tables EMPTY. Phase 4 fills via `PgChatKitStore` (the only write path) + the new `chatkit_attachments` table.
  - **D-04..D-07** — `_DEV_DEFAULTS` lockstep + `@model_validator(mode='after')` prod-secret gate. Phase 4 adds two entries (`chatkit_domain_key`, `user_session_secret`) per D-12. The validator code is unchanged.
  - **D-09** — JWT helper at `services/backend/app/auth/jwt.py`. Phase 4 reuses by introducing `services/backend/app/auth/user_session.py` mirroring the same defense-in-depth (`algorithms=["HS256"]` list defense + `options={"require": [...]}` required-claim enforcement from gap closure 03-11). **Required claims for user session:** `["sub", "user_name", "iat", "exp"]`.
  - **D-10** — `/api/admin` router-level `Depends(get_current_admin)` pattern. Phase 4 mirrors with `/api/chatkit` router-level `Depends(get_user_session)` on the cookie-protected subset (POST `/api/chatkit`, POST `/api/chatkit/refresh`, POST/PUT `/api/chatkit/attachments/{id}/upload`, GET `/api/chatkit/attachments/{id}/content`). POST `/api/chatkit/session` is on the non-cookie-protected sibling router (it ISSUES the cookie; can't require it on entry).
  - **D-11** — structlog correlation slots: Phase 4 sets `conversation_id` contextvar in the `/api/chatkit` handler so log lines from `respond()` inherit it (Phase 3 pre-staged the slot).
  - **D-13** — module-level `app = FastAPI(lifespan=lifespan)` shape; Phase 4 extends the existing `lifespan` to construct `AgentKitServer` + `PgChatKitStore` + `AttachmentStore` at startup, binds them to `app.state` for FastAPI deps to read.
  - **D-14** — DB session pattern (`SessionDep`); Phase 4's `PgChatKitStore` acquires `AsyncSession` via the same dep when invoked from a request handler, OR builds its own from `app.state.sessionmaker` for hooks/lifespan-scoped writes. Researcher to confirm whether ChatKit's Store methods receive an explicit session or need to manage their own per the SDK's expected interface.
  - **D-15** — Alembic env.py 4 mitigations already in place; Phase 4's `chatkit_attachments` migration uses `make migrate-backend-revision MSG="add chatkit_attachments table"` then `make migrate-backend`.
  - **D-17** — Phase 3 deps locked. Phase 4 ADDS: `openai-chatkit`, `openai-agents`, `openai`, `filetype` (and confirm `python-multipart`). Pitfall F lockstep.

### Conventions and operational context
- `docs/adr/0001-org-id-convention.md` — `org_id` column shape applies to `chatkit_attachments` table (D-06). Same `Mapped[uuid.UUID] = mapped_column(default=SINGLE_TENANT_ORG_ID, index=True)` pattern + composite `(org_id, id)` index.
- `FORK_CHECKLIST.md` §2 "Rotate secrets" — Phase 4 adds `CHATKIT_DOMAIN_KEY` (already informally listed) + `USER_SESSION_SECRET` (new) to the rotation list. Researcher to verify whether the existing §2 wording covers these or whether a one-line clarification edit is needed.
- `docs/testing/llm-mocking.md` — Phase 1 strategy doc; **Phase 4 is the FIRST phase to use AI-related mocks** (`openai.chatkit.sessions.create/refresh` + the echo-stub Agent in tests). Phase 4 implements the unit-test mocks layer; cassettes + manual smoke land in Phase 8 (TEST-05). Researcher to verify the unit-mock conventions documented in this file.
- `docs/branching.md` — Phase 1 trunk policy; Phase 4 work follows.

### Reference material (read-only — do not modify)
- `PROJECT_KICKOFF.md` (repo root) — §"Backend → AI": "Don't wrap or hide ChatKit/Agents primitives behind unnecessary abstractions." → load-bearing for Phase 4's no-wrapper rule (Pitfall #2).
- `api_products_maslotom.py` (repo root) — Reference parser; not relevant to Phase 4.
- **External (not in this repo):** `openai/openai-chatkit-advanced-samples/examples/customer-support` — reference fork target for Phase 7 user-FE; backend code (`server.py`, `main.py`, `app/server.py`) is the canonical idiomatic shape Phase 4 mirrors. Researcher to verify version + cite specific files (e.g. backend `app/main.py` line numbers) at planning time per ROADMAP research flag.

### Operational state files
- `.env.example` — Phase 4 ADDS three to five variables (with `[Phase 4]` group tags per Phase 1 D-04 calcified pattern):
  - `USER_SESSION_SECRET=user-session-secret-change-me` (D-03; required; gated in prod via `_DEV_DEFAULTS`).
  - `USER_SESSION_TTL_SECONDS=3600` (D-04; default 1h sliding).
  - `FRONTEND_ORIGINS=http://localhost:5173` (D-10; CORS allowlist).
  - Optional: `MAX_ATTACHMENT_BYTES=26214400` (D-08; researcher decides env-driven vs hardcoded).
  - Optional: `ECHO_STUB_MODEL=gpt-5.4-mini` (D-09; researcher decides env-driven vs hardcoded).
  - **Already present** (no Phase 4 edit): `CHATKIT_DOMAIN_KEY=domain_pk_local_dev` (Phase 1), `OPENAI_API_KEY=sk-REPLACE-ME` (Phase 1, gated by Phase 3 D-04), `VITE_CHATKIT_DOMAIN_KEY=${CHATKIT_DOMAIN_KEY}` (Phase 1).

- `docker-compose.yml` — `backend` service block already exists (Phase 1 + Phase 3); Phase 4 ADDS:
  - Named volume mount `backend_attachments:/app/runtime_attachments` to the backend service spec.
  - Top-level `volumes:` entry for `backend_attachments`.
  - Mirrors how Phase 2 D-13 handled `crm_runtime_images` (verify the exact pattern by reading the existing compose.yml).

- `docker-compose.override.yml` — Phase 4 adds the same volume mount to the dev overlay; bind mounts unchanged.

- `services/backend/Dockerfile` — Phase 4 ADDS no system deps (`filetype.py` is pure Python; libmagic NOT needed per D-07); only adds runtime Python deps via `pyproject.toml`. Optional `VOLUME /app/runtime_attachments` declaration (planner's call).

- `services/backend/alembic/` — Phase 3 created this. Phase 4 generates ONE new migration (`chatkit_attachments` table). The 4 Pitfall #9 mitigations in `alembic/env.py` persist; no env.py changes needed.

- `services/backend/app/` — Phase 4 ADDS:
  - `app/chatkit/__init__.py`
  - `app/chatkit/server.py` — `AgentKitServer(ChatKitServer)` subclass; `respond()` with no-op echo Agent (D-09).
  - `app/chatkit/store.py` — `PgChatKitStore(Store)` — the ONLY thread-state write path (Pitfall #1).
  - `app/chatkit/context.py` — `ChatKitUserContext` / `AgentKitContext` dataclass (Pitfall #2 allowed wrapper).
  - `app/chatkit/attachments.py` — local-volume read/write + `filetype` sniff + size cap.
  - `app/api/chatkit.py` — POST `/api/chatkit`, POST `/api/chatkit/session`, POST `/api/chatkit/refresh`, POST/PUT `/api/chatkit/attachments/{id}/upload`, GET `/api/chatkit/attachments/{id}/content`. Two routers: a public `chatkit_session_router` (no cookie dep) and a protected `chatkit_protected_router` (cookie dep). `app.include_router(chatkit_router, prefix="/api")` mounts both.
  - `app/auth/user_session.py` — encode/decode for the user-session signed JWT cookie + the FastAPI dep `get_user_session`; mirrors Phase 3's `app/auth/jwt.py` defense-in-depth.
  - `app/persistence/models/chatkit_attachment.py` — `ChatKitAttachment` model.
  - Edits: `app/persistence/models/__init__.py` re-exports `chatkit_attachment` for Alembic autogenerate; `app/main.py` adds `CORSMiddleware` (D-10) and mounts the chatkit router; `app/settings.py` adds 4 new fields + extends `_DEV_DEFAULTS` with 2 entries (D-12).

### Locked decisions (carrying forward — do NOT re-litigate during planning)
- ChatKit `Store` impl is the ONLY allowed wrapper around ChatKit primitives — no `ConversationService`, no `IChatKitGateway` (CLAUDE.md, Pitfall #2)
- `ChatKitServer` subclass is mounted as `APIRouter`, not as Starlette sub-app (ARCHITECTURE.md §3.2)
- `chatkit.agents.stream_agent_response` is the official Agents SDK ↔ ChatKit bridge — DO NOT reimplement (ARCHITECTURE.md §3.3)
- `chatkit_threads` + `chatkit_items` + `Conversation` tables shipped EMPTY by Phase 3 — Phase 4 writes for the first time via `PgChatKitStore` (Phase 3 D-08 → SC5 verification)
- `Conversation.id == ChatKit thread_id` (UUID stringified for ChatKit) — single ID, two views (ARCHITECTURE §3.5)
- Backend Postgres is the source of truth for conversations; ChatKit hosted state is transport (PROJECT.md, Pitfall #1)
- Single-worker uvicorn (BEND-07); in-process pubsub depends on it (Pitfall #3)
- argon2-cffi for password hashing; PyJWT for JWT (CLAUDE.md, STACK.md "What NOT to Use") — Phase 4 reuses PyJWT for user-session cookie via the SAME defense-in-depth pattern from gap closure 03-11
- pydantic-settings is the ONLY config read mechanism; `.env` is the ONLY config file (FOUND-04)
- `org_id` on every persistence model from day one (ADR 0001) — `chatkit_attachments` carries it
- Container as canonical execution environment — `docker compose exec -T backend uv run …` (Phase 1 D-08)
- Identical-but-duplicated Ruff + mypy lockstep with `.pre-commit-config.yaml` (Phase 1 Pitfall F)
- REST default; WebSocket only for the admin live conversation-detail stream — Phase 4 adds NO WebSocket endpoints (CLAUDE.md, PROJECT.md Key Decisions)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- **`services/backend/app/main.py`** (Phase 3) — module-level `app = FastAPI(lifespan=lifespan)` shape (D-13). Phase 4 extends with: `CORSMiddleware` (D-10), chatkit router include via `app.include_router(chatkit_router, prefix="/api")` (mirrors `admin_router` pattern), and lifespan augmentation to construct `AgentKitServer` + `PgChatKitStore` + `AttachmentStore` on startup. Existing best-effort try/except shutdown (WR-08) extends to any close/cleanup hooks the chatkit components expose.

- **`services/backend/app/auth/jwt.py`** (Phase 3 + 03-11 gap closure) — PyJWT helper with `algorithms=["HS256"]` list defense AND `options={"require": [...]}` required-claim enforcement. Phase 4 reuses by introducing `services/backend/app/auth/user_session.py` that mirrors the same defense-in-depth (`required_claims=["sub", "user_name", "iat", "exp"]`).

- **`services/backend/app/auth/dependencies.py`** (Phase 3 + 03-11 gap closure) — `get_current_admin` FastAPI dep. Catches `jwt.InvalidTokenError` AND `ValueError` (the latter from gap closure 03-11). Phase 4 mirrors for `get_user_session`: same defensive catch pattern; reads cookie via `request.cookies.get("agentkit_user_session")` instead of `Authorization: Bearer`; on decode success, returns a `UserSession` dataclass and reissues `Set-Cookie` with sliding `exp`.

- **`services/backend/app/db.py`** (Phase 3) — `SessionDep` type alias and request-scoped session lifecycle. Phase 4 reuses for handlers. The `get_session` async-generator pattern (commit-on-success / rollback-on-exception) applies to PgChatKitStore writes — researcher to confirm whether ChatKit's Store methods receive an explicit session or need to manage their own from `app.state.sessionmaker`.

- **`services/backend/app/persistence/models/__init__.py`** (Phase 3) — re-export pattern. Phase 4 extends with `chatkit_attachment`. Phase 3 D-15 explicitly documented this for Alembic autogenerate.

- **`services/backend/app/persistence/models/chatkit_thread.py` + `chatkit_item.py`** (Phase 3) — empty tables. Phase 4 fills via `PgChatKitStore`. Schema is documented per ARCHITECTURE §3.5; Phase 4 does NOT modify these models.

- **`services/backend/app/persistence/models/conversation.py`** (Phase 3) — Phase 4 inserts the FIRST `Conversation` row at `/api/chatkit/session` time (`user_name` from request body; `conversation_id` is also the ChatKit `thread_id` per ARCHITECTURE §3.5).

- **`services/backend/app/settings.py`** (Phase 3) — `_DEV_DEFAULTS` dict. Phase 4 extends with two entries (`chatkit_domain_key`, `user_session_secret`) per D-12. The `@model_validator(mode='after')` gate already runs over the dict — no validator code change needed. Module docstring updates to mention the two new gated keys.

- **`services/crm/app/main.py` + `services/crm/Dockerfile`** (Phase 2) — runtime-volume pattern. Phase 4 mirrors for `/app/runtime_attachments/` (Phase 2 D-13 served `/api/images/` from `/app/runtime_images/`). Verify the existing pattern by reading `services/crm/app/main.py` to confirm volume + StaticFiles mount conventions.

- **`services/backend/tests/conftest.py` + `test_health.py` + `test_auth_login.py`** (Phase 3) — pytest + httpx `AsyncClient` + `agentkit_test` DB pattern Phase 4 mirrors for chatkit endpoint tests. The cookie-handling httpx pattern: `httpx.AsyncClient(cookies=...)` automatically follows `Set-Cookie` within the same client session — verify with a smoke test.

- **`services/backend/tests/test_settings.py`** (Phase 3) — 7-case Settings validator test. Phase 4 EXTENDS with two new prod-gate cases (`chatkit_domain_key`, `user_session_secret`).

- **`services/backend/Dockerfile`** (Phase 1 + Phase 3) — production-shape multi-stage with runtime `uv`. Phase 4 only adds runtime Python deps via `pyproject.toml`; NO system-dep apt-get adds (filetype is pure Python). Optional `VOLUME /app/runtime_attachments` declaration.

### Established Patterns
- **Hyphenated `<action>-<service>` Make targets** (Phase 1 D-07) — Phase 4 adds NO new Make targets. `migrate-backend` (Phase 3) runs the Phase 4 migration; `test-backend` runs Phase 4's new tests; `lint-backend` enforces Ruff lockstep on Phase 4 code.
- **`docker compose exec -T backend uv run <cmd>`** (Phase 1 D-08) — Phase 4's Alembic migration generation/run executes via this pattern.
- **`org_id` column shape** (ADR 0001) — `Mapped[uuid.UUID] = mapped_column(default=SINGLE_TENANT_ORG_ID, index=True)` plus composite `(org_id, id)` index. Phase 4's `chatkit_attachments` table (D-06) carries it.
- **Module-level `app = FastAPI(lifespan=lifespan)`** (Phase 3 D-13) — Phase 4 extends the existing lifespan; `TestClient(app)` works directly for handler tests.
- **Router-level `Depends(...)`** (Phase 3 D-10) — Phase 4 mirrors as `Depends(get_user_session)` on the cookie-protected `/api/chatkit` subset. Sibling router for `/api/chatkit/session` has NO dep.
- **`_DEV_DEFAULTS` lockstep with `.env.example` placeholders** (Phase 3 D-04..D-07) — Phase 4 adds two entries; module docstring updates to mention the new keys.
- **Pre-commit Ruff lockstep** (Phase 1 Pitfall F) — Phase 4 deps additions in `services/backend/pyproject.toml` stay in sync with `.pre-commit-config.yaml`.
- **No top-level `packages/shared/`** (Phase 1) — Phase 4 introduces no shared types between FE and backend.
- **Two-network Compose topology (`app` + `data`)** (Phase 1 + Phase 2) — Phase 4 adds no networking changes; backend is already on both networks.
- **Identical-but-duplicated Ruff/mypy configs per service** (Phase 1) — Phase 4 stays inside `services/backend/`'s own config.

### Integration Points
- **`backend:8000` internal / `localhost:8000` external** (Phase 1) — Phase 4's `/api/chatkit/*` endpoints follow the existing routing. Phase 7 user-frontend hits `localhost:8000` (or proxy-forwarded) in dev; Phase 8 demo profile collapses origins via nginx.
- **`infra/postgres/init.sql`** (Phase 2 + Phase 3) — Already creates `agentkit` (Phase 3 backend DB) and `agentkit_test`. NO Phase 4 changes; the `chatkit_attachments` table lives in `agentkit` via the new Alembic migration.
- **`env_file: .env`** (Phase 1) — Phase 4 reads via pydantic-settings: `CHATKIT_DOMAIN_KEY` (existing; gate added), `USER_SESSION_SECRET` (new), `USER_SESSION_TTL_SECONDS` (new), `FRONTEND_ORIGINS` (new). `OPENAI_API_KEY` (existing; Phase 3 gates) consumed at session-mint time by the openai-chatkit client.
- **Pre-commit hooks** — Ruff lockstep enforced; new files in `services/backend/app/chatkit/`, `services/backend/app/api/chatkit.py`, `services/backend/app/auth/user_session.py` must pass `make lint-backend` before commit.
- **Phase 5 hand-off:** Phase 4 ships `respond()` with a no-op echo Agent (D-09). Phase 5 swaps in real triage + 3 subagents + dynamic `AgentFactory` + `PersistRunHooks(agent_ctx)`. The `chatkit.agents.stream_agent_response` glue stays unchanged. `PgChatKitStore` stays unchanged. `ChatKitUserContext` / `AgentKitContext` gain `crm: CrmClient` and `bus: ConversationBus` fields.
- **Phase 6 hand-off:** Phase 4's `chatkit_attachments` table is queryable for Phase 6's `GET /api/admin/conversations/{id}` expansion (admin sees attachment list per conversation). The `agentkit_user_session` cookie does NOT bleed into `/api/admin` (Path=`/api/chatkit`); Phase 3's admin JWT is unaffected.
- **Phase 7 hand-off:** Phase 7 user-frontend submits `{user_name}` to `/api/chatkit/session`; receives `{client_secret, conversation_id}` + `Set-Cookie`; mounts ChatKit panel pointing `api.url=/api/chatkit`; uses `domain_pk_local_dev` in dev (Vite config); on 401 from `/api/chatkit` clears state and re-prompts the name screen. Phase 7 admin-frontend is unaffected by the user-session cookie (Path=`/api/chatkit`).
- **CORS posture (D-10):** Phase 7's `localhost:5173` is in `FRONTEND_ORIGINS` by default. Demo profile (Phase 8) updates `FRONTEND_ORIGINS` to match the demo URL. `allow_credentials=True` is mandatory for the cookie to traverse cross-origin.
- **Dev-vs-Demo Compose:** `make demo` is the primary dev path until DEF-01-01 (Phase 1 deferred) lands in Phase 8. Phase 4 verification runs against `make demo` + `docker compose exec -T backend uv run pytest`.

</code_context>

<specifics>
## Specific Ideas

- **User explicitly chose HttpOnly signed-JWT cookie identity model** (D-01..D-04) — resolves the apparent contradiction between Pitfall #11 ("`/chatkit/session` requires authenticated identity") and ARCHITECTURE.md §3.8 ("ChatKit endpoints are public") in favor of Pitfall #11. Cookie-protected `/api/chatkit*` endpoints; FE re-prompts on 401. Commercial fork swaps the cookie issuance + verification helper without touching the chat path.
- **User explicitly chose one-call mint at `/api/chatkit/session`** — atomic single endpoint creates Conversation row + sets `Set-Cookie` + mints `client_secret` + returns. FE knows one chat-init endpoint. **Researcher MUST NOT introduce a separate `/api/users/session` endpoint.**
- **User explicitly chose a SEPARATE `USER_SESSION_SECRET`** (NOT `JWT_SECRET` reuse) — cleaner secret-rotation story per FORK_CHECKLIST §2; a leaked admin `JWT_SECRET` does not compromise user sessions. Phase 4 owns the lockstep update to `_DEV_DEFAULTS` + `.env.example`.
- **User explicitly chose sliding 1h TTL** for the user-session cookie — every successful `/api/chatkit` and `/api/chatkit/refresh` request reissues `Set-Cookie` with `exp = now + 3600s`. Idle ≥1h → 401 → FE re-prompts the name screen. **Researcher MUST NOT pick a fixed TTL or session-only cookie.**
- **User explicitly chose local Docker volume** for attachment bytes (NOT MinIO/S3, NOT Postgres bytea) — mirrors Phase 2 D-13 CRM `/api/images` runtime-volume pattern. Commercial fork swap is one file (`app/chatkit/attachments.py`).
- **User explicitly chose dedicated `chatkit_attachments` table** for upload metadata — Phase 4 owns its own Alembic migration; admin observability (Phase 6) can query the table directly without JSONB extraction. **Researcher MUST NOT pick "JSONB-only on `chatkit_items`" or "both."**
- **User explicitly chose `filetype.py`** for MIME sniffing — pure-Python, NO libmagic system dep in Dockerfile. **Researcher MUST NOT pick `python-magic`.**
- **User explicitly chose 25MB attachment cap** — `MAX_ATTACHMENT_BYTES=26_214_400`. Allowlist locked from SC3 (PNG/JPEG/WEBP/PDF). Reject 413/415 server-side.
- **Apparent ARCHITECTURE.md §3.8 contradiction resolved** — discussion explicitly chose Pitfall #11's stricter cookie-protected posture over §3.8's "public" framing. Researcher to consider a clarifying edit to ARCHITECTURE.md §3.8 at planning time as a small housekeeping touch.
- **Echo-stub closest-to-Phase-5 shape (Claude's discretion)** — D-09 leans toward a no-op `Agent[ChatKitUserContext]` piped through `chatkit.agents.stream_agent_response` so the Phase 5 swap is one-line. Alternative (synthetic stub-of-Runner) is acceptable if Agents SDK can't run with a mock model adapter; researcher decides at planning time.
- **CORSMiddleware with env-driven `FRONTEND_ORIGINS` (Claude's discretion)** — D-10 leans toward `allow_credentials=True` + comma-separated CSV parsed via `field_validator`. Default `http://localhost:5173`.

</specifics>

<deferred>
## Deferred Ideas

### From this discussion
- **Stub `respond()` shape detail** (D-09 delegated) — researcher confirms whether the no-op echo Agent runs against a mocked openai client or whether a synthetic stub-of-Runner is needed for SC5 verification (test posture detail). Either approach satisfies SC5; the constraint is "thread + item rows persist exactly once via the Store."
- **`/api/chatkit/refresh` wire shape** (D-11 delegated) — exact `openai-chatkit==1.6.3` refresh API name + request/response body shape. Researcher verifies against current SDK at the start of the phase per the ROADMAP research flag.
- **Cookie attribute fine-tuning** (D-04 delegated) — exact `SameSite`, `Path`, `Secure`-in-prod attributes. Defaults captured in D-04 commentary; researcher refines in plan if the dev-vs-demo cookie posture needs more nuance.
- **`MAX_ATTACHMENT_BYTES` env-driven vs hardcoded** (D-08 delegated) — env-driven is more flexible; hardcoded is simpler. Researcher picks at planning time.
- **`ECHO_STUB_MODEL` env-driven vs hardcoded** (D-09 delegated) — env-driven helps test fixtures; hardcoded is one less env var to manage.
- **`chatkit_attachments` cleanup/retention policy** (D-18 delegated) — Phase 4 implements WRITE-only; cleanup is a Phase 8 demo seed concern (POL-01) or fork-time (FORK_CHECKLIST §3 "Wipe demo data"). Phase 4 does not own this.
- **`/api/chatkit/attachments/{id}/content` cache headers + per-conversation auth** (D-17 delegated) — verify `conversation_id` from cookie matches attachment row; `Cache-Control: private, max-age=300`.
- **CORS `allow_methods` + `allow_headers` detail** (D-10 delegated) — base list above; researcher refines for ChatKit's actual SSE request shape (the streaming response may need additional CORS headers).
- **`USER_SESSION_TTL_SECONDS` placement** — env-driven is easier for test fixtures (override in test env); the .env.example default (3600) is stable. Acceptable to env-drive.
- **`agentkit_user_session` cookie name** — could be customized via env; currently hardcoded. Trivial to flip if a commercial fork wants a different name.

### Implicit deferrals (already mapped in ROADMAP.md)
- Real Agents SDK orchestration (triage + 3 subagents, native handoffs, dynamic AgentFactory) — **Phase 5** (AI-01..AI-10)
- `PersistRunHooks` writing normalised `Turn` + `ToolCall` rows + Prometheus metric observations — **Phase 5** (OBS-01..OBS-05)
- `ConversationBus` in-process pub/sub fan-out + admin WebSocket — **Phase 5** (OBS-05) + **Phase 6** (WS-01..WS-04)
- Per-agent `input_guardrail` for prompt-injection detection on document-derived context (Pitfall #10 second half) — **Phase 5** (AI-08)
- Per-agent least-privilege tool subsets (Order Lookup read-only; only Returns/Cancel mutates) — **Phase 5** (AI-03)
- Dynamic `/v1/models` load + caching for the admin's model dropdown — **Phase 5** (AI-09)
- Admin REST endpoints (`/conversations`, `/agents`, `/stats`) and admin WebSocket — **Phase 6**
- User frontend pre-chat name screen + ChatKit panel + handoff indicator — **Phase 7** (UFE-01..UFE-07)
- Grafana dashboard provisioning + cassette-based LLM mocks for fully-offline `make test` — **Phase 8** (TOOL-* + TEST-05)
- Realistic demo seed (50+ conversations across 30 days; faker-generated names) — **Phase 8** (POL-01..POL-02)
- AUTH-05 / AUTH-06 admin-frontend JWT storage and redirect-after-login — **Phase 7**

### Reviewed Todos (not folded)
None — no pending todos matched this phase (`gsd-sdk query todo.match-phase 4` ran clean).

</deferred>

<post_research_reconciliation>
## Post-Research Reconciliation (added 2026-05-03 at plan-write time)

The Phase 4 researcher (04-RESEARCH.md §6) flagged that **self-hosted ChatKit and OpenAI-hosted ChatKit are two different architectural patterns**, and CONTEXT.md's original D-02/D-11/D-13 wording (and REQUIREMENTS.md CHAT-03/CHAT-04) inherited the **OpenAI-hosted** vocabulary (`client_secret`, `getClientSecret`, `sessions.create`/`sessions.refresh`) while every other locked architectural decision (PgChatKitStore, AgentKitServer subclass, native chatkit-python mount, customer-support sample as the canonical reference) is **self-hosted**.

The two patterns do not co-exist; picking one closes a door on the other. The user reconciled at plan-write time:

### D-19: Self-hosted ChatKit, cookie-only auth (LOCKED at plan-write — supersedes D-02 + D-11 + the `client_secret` references in D-13)

**Selected: Option A (cookie-only).** The HttpOnly signed-JWT user-session cookie (D-01..D-04) is the **only** credential. There is no `client_secret`, no `openai.beta.chatkit.sessions.create()` call, no Agent Builder workflow ID, and no `/api/chatkit/refresh` endpoint.

#### Endpoint contract changes (supersedes D-02 + D-11)

- **`POST /api/chatkit/session`** (sibling router; NO cookie dep on entry):
  1. Validate body `{user_name: str}` (length 1..255, stripped, non-empty).
  2. INSERT a `Conversation` row with `user_name` + freshly-generated `conversation_id` (UUID v4).
  3. Issue `Set-Cookie: agentkit_user_session=<HS256-JWT>` (HttpOnly + scoped attrs per D-04).
  4. Return JSON `{conversation_id: str}` ONLY. **No `client_secret` field. No call to OpenAI.**

- **`POST /api/chatkit/refresh` is REMOVED from the endpoint surface.** The frontend's `getClientSecret(currentToken)` helper is **not used** in self-hosted mode. CHAT-04's intent ("authenticated chat session that survives token rotation") is satisfied by the **sliding-TTL cookie reissue** that fires on every successful `/api/chatkit*` request (D-04), which the FE picks up automatically via the `Set-Cookie` response header.

- **`POST /api/chatkit`** (cookie-protected; the ChatKit-protocol endpoint via `ChatKitServer.process()`):
  - Same as before — router-level `Depends(get_user_session)`.
  - The `get_user_session` dep also reissues the sliding cookie (D-04). This dep is the de facto refresh mechanism.

- **`POST/PUT /api/chatkit/attachments/{id}/upload` + `GET /api/chatkit/attachments/{id}/content`**: unchanged — still cookie-protected; D-17 per-conversation auth check still applies.

#### Frontend (Phase 7) wire shape that this implies

Phase 7 user-FE will use:
```javascript
useChatKit({
  api: {
    url: "/api/chatkit",                 // self-hosted endpoint
    domainKey: import.meta.env.VITE_CHATKIT_DOMAIN_KEY,
    fetch: (url, init) => fetch(url, { ...init, credentials: "include" }),
  },
})
```
**No `getClientSecret` callback.** Cross-origin cookie traversal is enabled via `credentials: "include"` in the custom fetch, which pairs with backend `CORSMiddleware(allow_credentials=True, allow_origins=settings.frontend_origins)` (D-10 unchanged).

#### Settings, secrets, and `_DEV_DEFAULTS` (refines D-12)

- **`CHATKIT_DOMAIN_KEY`** still gated. Production startup still fails loudly if it's missing or equals `domain_pk_local_dev` while `ENVIRONMENT=production` (CHAT-06; SC4). Phase 4 still adds `chatkit_domain_key: "domain_pk_local_dev"` to `_DEV_DEFAULTS`.
- **`USER_SESSION_SECRET`** still gated (D-03/D-12 unchanged).
- **No `OPENAI_API_KEY` consumption at session-mint time** — Phase 4 only reads `OPENAI_API_KEY` at **echo-stub respond() time** (the openai-agents `Runner.run_streamed` path, mocked in tests). The session endpoint is pure DB + cookie + 200 OK.

#### Test posture changes (refines D-13)

- **`test_chatkit_session.py`** no longer mocks `openai.chatkit.sessions.create` (no such call exists in the handler). Asserts: name validation rules, Conversation row insert, Set-Cookie header (correct attrs), response shape `{conversation_id}`. **`test_chatkit_session_no_openai_call.py`** can be a tiny spy-style test that asserts no openai HTTP call happens during a session POST (using `respx` or fixture-injected client).
- **No `test_chatkit_refresh.py`** because the endpoint doesn't exist. Sliding-TTL behaviour is fully covered by `test_user_session_cookie.py::test_sliding_refresh_emits_new_set_cookie`.
- The `openai.chatkit.sessions` mocks in D-13 disappear from the Phase 4 test surface; only `Runner.run_streamed` (echo agent) is mocked.

#### REQUIREMENTS.md edit (LOCKED — done in plan-write commit)

CHAT-03 wording is updated in the same commit as plan write. New text (preserving the ID and the SC binding):

> **CHAT-03**: Backend exposes `POST /api/chatkit/session` that establishes an authenticated chat session bound to the user's name captured from the FE — issues an HttpOnly signed-JWT user-session cookie scoped to `Path=/api/chatkit` and returns `{conversation_id}`. Per Pitfall #11, the cookie is the credential; self-hosted ChatKit needs no `client_secret`.

CHAT-04 wording becomes:

> **CHAT-04**: Backend implements sliding-TTL user-session cookie reissue on every successful `/api/chatkit*` request (FastAPI dep `get_user_session` mounted router-level). Idle ≥ 1h → cookie expired → 401 → FE re-prompts the name screen. Replaces the OpenAI-hosted `getClientSecret` refresh pattern (which doesn't apply to self-hosted ChatKit).

The plan-write commit edits these two lines in REQUIREMENTS.md alongside the new PLAN.md files. ROADMAP.md SC2 stays as written (its phrasing — "session minting binds to a server-side identity ... handles near-expiry rotation" — is satisfied by the cookie posture without any wording change).

#### ARCHITECTURE.md §3.8 amendment (LOCKED — done in plan-write commit)

Add the small additive paragraph from RESEARCH.md §13 to ARCHITECTURE.md §3.8 in the same plan-write commit. The phrasing matches the self-hosted, no-`client_secret` posture.

</post_research_reconciliation>

---

*Phase: 04-chatkit-integration*
*Context gathered: 2026-05-03*
*Reconciliation locked: 2026-05-03 (post-research, pre-plan-write)*
