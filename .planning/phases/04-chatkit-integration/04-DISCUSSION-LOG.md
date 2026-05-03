# Phase 4: ChatKit Integration - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-03
**Phase:** 04-chatkit-integration
**Areas discussed:** User-session identity, Attachment storage + metadata
**Areas deferred to Claude's discretion:** Stub `respond()` shape, CORS / cross-origin posture

---

## Gray-area selection (multi-select)

| Option | Description | Selected |
|--------|-------------|----------|
| User-session identity | How the pre-chat name screen establishes backend-issued identity that protects /api/chatkit*. Pitfall #11 vs ARCHITECTURE §3.8 conflict; affects /api/chatkit/session contract, /api/chatkit/refresh shape, Phase 7 user-FE wiring. | ✓ |
| Attachment storage + metadata | Where attachment bytes go (local vs object storage) and whether to add a chatkit_attachments table now. Phase 3 D-08 deferred this table to Phase 4. | ✓ |
| Stub respond() shape | What Phase 4's echo-stub returns given Phase 5 lands real Agents SDK orchestration. SC5 verification path. | |
| CORS / cross-origin posture | How user-frontend (Vite :5173) calls backend (:8000); CORSMiddleware vs reverse proxy vs same-origin static-serve. | |

---

## User-session identity

### Q1: Identity model

| Option | Description | Selected |
|--------|-------------|----------|
| HttpOnly session cookie (Recommended) | Backend issues Set-Cookie (HttpOnly + SameSite=Lax + Secure-in-prod) when /api/chatkit/session is called with {user_name}. Subsequent /api/chatkit calls carry it automatically. Aligns with Pitfall #11; XSS-resistant; commercial forks can swap for real auth without touching the chat path. | ✓ |
| Short-lived JWT in localStorage | Backend returns a signed JWT in JSON; FE stores in localStorage and attaches as Authorization: Bearer. Simpler to debug; reuses Phase 3 PyJWT helper. Weaker XSS posture; doesn't match Pitfall #11. | |
| Trust the name only | No backend-issued credential. Conversation.user_name is the only identifier; ChatKit's own client_secret is the sole protection. Matches ARCHITECTURE §3.8 as written; simplest; accepts Pitfall #11 risk. | |

**User's choice:** HttpOnly session cookie (Recommended)
**Notes:** Resolves the apparent Pitfall #11 ↔ ARCHITECTURE §3.8 conflict in favor of Pitfall #11.

---

### Q2: Mint flow

| Option | Description | Selected |
|--------|-------------|----------|
| One-call — bundle in /api/chatkit/session (Recommended) | POST /api/chatkit/session {user_name} does it all atomically: inserts Conversation row, sets Set-Cookie, calls openai.chatkit.sessions.create(), returns {client_secret, conversation_id}. FE knows one endpoint. Matches ARCHITECTURE §3.2 step ordering. | ✓ |
| Two-call — separate /api/users/session + /api/chatkit/session | POST /api/users/session sets cookie + returns conversation_id. Then POST /api/chatkit/session reads cookie, mints client_secret. Decouples user-session lifecycle from ChatKit init; matches strict reading of Pitfall #11. | |
| Cookie set on first /api/chatkit hit | /api/chatkit/session is anonymous; first message body includes user_name and the response sets the cookie. Avoids the session endpoint. Messier ordering; identity bound after Conversation row exists. | |

**User's choice:** One-call — bundle in /api/chatkit/session (Recommended)
**Notes:** Researcher MUST NOT introduce a separate /api/users/session endpoint.

---

### Q3: Cookie payload shape

| Option | Description | Selected |
|--------|-------------|----------|
| Signed JWT cookie (Recommended) | Cookie value = PyJWT-signed token (HS256) with payload {conversation_id, user_name, iat, exp}. Reuses Phase 3's PyJWT helper; stateless; no DB roundtrip; matches admin-bearer mechanism for codebase consistency. Either reuse JWT_SECRET or add a separate USER_SESSION_SECRET. | ✓ |
| Opaque ID + UserSession DB table | Cookie holds random opaque ID; backend looks up UserSession row in Postgres on every /api/chatkit request. Adds an Alembic migration; stateful (revocation works); heavier per-request. | |
| Reuse the admin JWT_SECRET | Use existing JWT_SECRET; payload distinguishes admin vs user via 'kind' claim. No new secret. Trade-off: leaked JWT_SECRET compromises BOTH admin auth and user sessions; weaker rotation story. | |

**User's choice:** Signed JWT cookie (Recommended) — implicitly with separate USER_SESSION_SECRET
**Notes:** The third option (reuse JWT_SECRET) was explicitly NOT picked. Phase 4 adds a SEPARATE USER_SESSION_SECRET to .env.example + _DEV_DEFAULTS dict. Cleaner secret-rotation story per FORK_CHECKLIST §2.

---

### Q4: Cookie TTL

| Option | Description | Selected |
|--------|-------------|----------|
| Sliding 1h TTL on /api/chatkit activity (Recommended) | Cookie exp = now + 3600s; every /api/chatkit hit refreshes exp via new Set-Cookie. Conversation persists as long as user is actively chatting; idle 1h → 401 → FE re-prompts. Tracks ChatKit's natural rhythm. Adds USER_SESSION_TTL_SECONDS=3600 in .env. | ✓ |
| Fixed 12h TTL — mirror admin JWT | Cookie exp = now + 43200s; no sliding. Matches Phase 3 JWT_TTL_SECONDS=43200 — one TTL knob to reason about. After 12h, user re-enters name regardless of activity. | |
| Session-only cookie (no Max-Age) | Browser deletes cookie on tab close. Each new browser session = new conversation. Demo-friendly. No TTL config or sliding logic. | |

**User's choice:** Sliding 1h TTL on /api/chatkit activity (Recommended)
**Notes:** Researcher MUST NOT pick a fixed TTL or session-only cookie.

---

### Continue check

| Option | Description | Selected |
|--------|-------------|----------|
| Next area | Move on to Attachment storage + metadata. Identity decisions captured. | ✓ |
| More questions | Stay on Identity — refresh-endpoint contract, /api/chatkit/refresh interaction, cookie-expired during streaming, Set-Cookie attributes, test posture. | |

**User's choice:** Next area

---

## Attachment storage + metadata

### Q1: Storage location

| Option | Description | Selected |
|--------|-------------|----------|
| Local Docker volume (Recommended) | Mount a named volume (backend_attachments:/app/runtime_attachments) and write bytes there. FastAPI streams them back from /api/chatkit/attachments/{id}/content. Mirrors CRM Phase 2 D-13. Simplest; fully offline-capable; commercial fork swaps for S3 by replacing one file. | ✓ |
| MinIO (S3-compatible) via aiobotocore | Add MinIO container to docker-compose; upload + serve via boto3-async. More 'production-shape' but adds: a service, a dep, S3 endpoint config, signed-URL gen. Better fork story IF target uses object storage. | |
| Postgres bytea column on chatkit_attachments | Store bytes directly in the table. Single source of truth; no volume to manage. Bloats DB; slow streaming; blocks pool; kills pg_dump performance. Universally a bad idea for media. | |

**User's choice:** Local Docker volume (Recommended)
**Notes:** Researcher MUST NOT pick MinIO or Postgres bytea.

---

### Q2: Metadata strategy

| Option | Description | Selected |
|--------|-------------|----------|
| Dedicated chatkit_attachments table (Recommended) | New SQLAlchemy model + new Alembic migration. Columns: id, conversation_id (FK), filename, sniffed_mime, claimed_mime, size_bytes, created_at, org_id. Phase 3 D-08 explicitly deferred this. Indexable for admin (Phase 6); FK for cascade-delete; queryable for size/quota. | ✓ |
| JSONB-only on chatkit_items | No new table. ChatKit's serialization carries attachment refs; disk filename is the only durable handle. Pros: no migration; ChatKit's own data model is single source of truth. Cons: admin observability has to JSONB-extract for every query. | |
| Both — JSONB on items + dedicated table | Belt-and-braces. Avoid — violates Pitfall #1 (single source of truth for ChatKit-managed state). Listed for trade-off explicitness. | |

**User's choice:** Dedicated chatkit_attachments table (Recommended)
**Notes:** Researcher MUST NOT pick "JSONB-only" or "both."

---

### Q3: MIME-sniffing library

| Option | Description | Selected |
|--------|-------------|----------|
| python-magic (libmagic binding) (Recommended) | Pitfall #10's named recommendation. Catches polyglot files, mismatched extensions, embedded payloads. Requires libmagic1 system package in Dockerfile (1-line apt-get). Mature, well-tested. | |
| filetype (pure-Python) | No system dep. ~50 file types in detection library. Simpler Dockerfile. Less accurate than libmagic on edge cases; smaller signature DB. Acceptable for the strict allowlist (PNG/JPEG/WEBP/PDF). | ✓ |
| Type-specific stdlib + Pillow + pypdf | Pillow for image-magic-byte detection, pypdf for PDF header check, stdlib imghdr for fallback. Most code; tightest control. Reinvents what python-magic gives for free. | |

**User's choice:** filetype (pure-Python)
**Notes:** Researcher MUST NOT pick python-magic. Pure-Python avoids the libmagic1 system dep in the Dockerfile runtime stage. The strict 4-type allowlist is well-served by filetype's signature DB.

---

### Q4: Size cap

| Option | Description | Selected |
|--------|-------------|----------|
| 10MB — conservative + fast (Recommended) | MAX_ATTACHMENT_BYTES=10_485_760. Fits typical product photos (<5MB), slim PDFs (1-3MB), most receipts/screenshots. Fast uploads on demo wifi. Matches lower end of OpenAI's chat-completions vision tier. | |
| 25MB — matches OpenAI's practical PDF tier | MAX_ATTACHMENT_BYTES=26_214_400. Comfortable headroom for fat PDFs; aligns with OpenAI's PDF input ceiling (32MB). Slow uploads on bad connections; bigger volume footprint. | ✓ |
| 5MB — tight, demo-only posture | MAX_ATTACHMENT_BYTES=5_242_880. Forces small files only; demo uploads instant. Rejects normal phone photos (6-8MB); rejects most multi-page PDFs. | |

**User's choice:** 25MB — matches OpenAI's practical PDF tier
**Notes:** MAX_ATTACHMENT_BYTES=26_214_400. Comfortable headroom for fat PDFs without crossing OpenAI's 32MB PDF tier ceiling.

---

### Continue check

| Option | Description | Selected |
|--------|-------------|----------|
| Move on | Attachments captured. Proceed to wrap-up. | ✓ |
| More questions | Stay on Attachments — volume retention/cleanup, /content cache + auth, server.attachment_uploader integration, prompt-injection guardrails, malicious-upload tests. | |

**User's choice:** Move on

---

## Wrap-up

| Option | Description | Selected |
|--------|-------------|----------|
| Ready for context | Lock decisions. Researcher and planner pick the deferred details. Write CONTEXT.md and DISCUSSION-LOG.md, commit, prep for /gsd-plan-phase 4. | ✓ |
| Explore more gray areas | Surface additional gray areas — domain-key validation depth, /api/chatkit/refresh wire shape, cookie attributes detail, attachment cleanup, prompt-injection guardrails, test posture. | |

**User's choice:** Ready for context

---

## Claude's Discretion

The user explicitly did NOT select these gray areas during multi-select. Researcher and planner pick concrete details aligned with the locked decisions:

- **Stub `respond()` shape** (D-09) — Lean toward a no-op `Agent[ChatKitUserContext]` piped through `chatkit.agents.stream_agent_response` so the Phase 5 swap is one line. Synthetic stub-of-Runner is acceptable if Agents SDK can't run with a mock model adapter at test time.
- **CORS / cross-origin posture** (D-10) — Lean toward `CORSMiddleware` with `FRONTEND_ORIGINS` env-driven allowlist, `allow_credentials=True` (mandatory for cookie traversal), default `http://localhost:5173`.
- **`/api/chatkit/refresh` wire shape** (D-11) — Verify against current `openai-chatkit==1.6.3` SDK at start of phase per the ROADMAP research flag.
- **`CHATKIT_DOMAIN_KEY` + `USER_SESSION_SECRET` production gates** (D-12) — Two-line addition to `_DEV_DEFAULTS` in `app/settings.py`; existing `@model_validator(mode='after')` gate fires automatically; no validator code change.
- **Test posture** (D-13) — Mirror Phase 3 (D-16). Five new test files; mock `openai.chatkit.sessions` + `Runner.run_streamed` via dep-injection at fixture level.
- **`pyproject.toml` deps** (D-14) — Runtime: `openai-chatkit`, `openai-agents`, `openai`, `filetype`, `python-multipart` (verify Phase 3 didn't already pin).
- **`.env.example` updates** (D-15) — Three required additions (`USER_SESSION_SECRET`, `USER_SESSION_TTL_SECONDS`, `FRONTEND_ORIGINS`); two optional (`MAX_ATTACHMENT_BYTES`, `ECHO_STUB_MODEL`).
- **Prompt-injection guardrails for document-derived context** (D-16) — Deferred to Phase 5 (AI-08). Phase 4 only enforces size/type/sniff boundary on the storage layer.
- **`/api/chatkit/attachments/{id}/content` per-conversation auth + cache headers** (D-17) — Verify cookie's `conversation_id` matches attachment's row; reject 403 mismatch; `Cache-Control: private, max-age=300`.
- **`chatkit_attachments` cleanup/retention** (D-18) — Phase 4 implements WRITE-only; cleanup is Phase 8 demo seed (POL-01) or fork-time (FORK_CHECKLIST §3).

## Deferred Ideas

### From this discussion
Captured in `04-CONTEXT.md` `<deferred>` block — see the full list there.

### Implicit deferrals (already mapped in ROADMAP.md)
- Real Agents SDK orchestration → Phase 5
- `PersistRunHooks` + normalised `Turn`/`ToolCall` writes → Phase 5
- `ConversationBus` + admin WebSocket → Phase 5/6
- Per-agent `input_guardrail` for prompt-injection → Phase 5 (AI-08)
- Per-agent least-privilege tool subsets → Phase 5 (AI-03)
- Admin REST endpoints + WebSocket → Phase 6
- User-frontend pre-chat name screen + ChatKit panel → Phase 7
- Grafana provisioning + cassette LLM mocks → Phase 8

### Reviewed Todos (not folded)
None — `gsd-sdk query todo.match-phase 4` ran clean.
