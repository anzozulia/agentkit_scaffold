---
phase: 04-chatkit-integration
verified: 2026-05-03T22:30:00Z
status: human_needed
score: 6/6 must-haves verified
overrides_applied: 0
human_verification:
  - test: "End-to-end chat: real OpenAI session round-trip"
    expected: "User sends a message via the chat UI; AgentKitServer.respond() invokes Runner.run_streamed against the configured ECHO_STUB_MODEL and returns a streaming text/event-stream; chatkit_threads grows by 1, chatkit_items by ≥2."
    why_human: "All automated tests mock agents.Runner.run_streamed (per RESEARCH §11.2). The ECHO_STUB_MODEL default is 'gpt-5.4-mini' which is not a published OpenAI model ID — a manual smoke against real OpenAI is required to confirm the echo path actually streams (or to flip the env var to a valid model). Phase 5 deletes this field, but Phase 4's demo path needs a sanity check before commit-merge."
  - test: "Cookie attribute audit in browser dev-tools"
    expected: "POST /api/chatkit/session in dev (ENVIRONMENT=development) sets agentkit_user_session cookie with HttpOnly=true, SameSite=Lax, Secure=false, Path=/api/chatkit, Max-Age=3600. In production (ENVIRONMENT=production) Secure=true."
    why_human: "Cookie attribute observability is browser-side; httpx test client reports the bare value but not the live posture. RESEARCH §10 calls this out as needing a manual browser audit before Phase 7 hand-off."
  - test: "Cross-conversation thread-id attack regression test (manual or new test)"
    expected: "User A with cookie A submits a ChatKit-protocol body that references thread_id == B's conversation. Either: (a) PgChatKitStore raises NotFoundError because the cookie's conversation_id does not match thread_id; OR (b) the threat is documented and explicitly accepted as out of scope."
    why_human: "Code review CR-02 identified this as a BLOCKER. PgChatKitStore.add_thread_item / save_item / load_thread / load_thread_items / load_item / delete_thread / delete_thread_item all accept thread_id from the SDK without checking against context.user_session.conversation_id. A user with a valid cookie for conv A can read or write conv B's items. The phase goal SC1 (\"single write path\") is technically satisfied — only PgChatKitStore writes — but the architectural intent (D-17 per-conversation auth, T-04-05 mitigation parity for thread/item operations) is missing. Defer to user: accept as v1 risk, or block phase commit until a guard is added."
gaps: []  # Per the phase's own success criteria text, all 6 SCs verify in code. CR-* findings from code review are surfaced in human_verification + Notable Code-Review Concerns below.
deferred: []
---

# Phase 4: ChatKit Integration Verification Report

**Phase Goal:** The backend mounts ChatKit's `ChatKitServer` natively (no wrappers) at `POST /api/chatkit`, with `PgChatKitStore` as the single write path for thread/item state. Session minting binds to a server-side identity captured from the user-FE name screen, and attachments are validated by size + MIME sniff + type allowlist. This phase locks in the ChatKit-as-transport, Postgres-as-source-of-truth contract.

**Verified:** 2026-05-03T22:30:00Z
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths (Roadmap Success Criteria)

| #  | Truth                                                                                                                                                                                                                                                                                                                                                                                          | Status     | Evidence |
| -- | -- | -- | -- |
| 1  | `POST /api/chatkit` is the single endpoint serving the ChatKit protocol — no other code path writes to ChatKit thread/item tables                                                                                                                                                                                                                                                              | VERIFIED | `app/api/chatkit.py:168` declares the single `POST ""` handler on `chatkit_protected_router` (prefix `/chatkit`); `app/main.py:205` mounts it under `/api`. Grep across `app/` confirms `chatkit_threads`, `chatkit_items`, `ChatKitThread`, `ChatKitItem` are referenced as writes ONLY inside `app/chatkit/store.py` (lines 104, 118, 121, 211, 229, 234, 266 — the only `pg_insert`/`delete` stmts). No code outside `store.py` mutates these tables. |
| 2  | `POST /api/chatkit/session` mints a session-equivalent server-side, requires server-side identity (per CONTEXT.md D-19, the implementation is self-hosted cookie auth — the original "client_secret" wording was reconciled in plan 04-11), and per D-19 there is NO `/refresh` endpoint (sliding-cookie design replaces token refresh) | VERIFIED | `app/api/chatkit.py:120-160` `create_session` validates `{user_name}` (Pydantic `StringConstraints(min_length=1, max_length=255, strip_whitespace=True)`), INSERTs `Conversation` row, calls `encode_user_session(conversation.id, user_name)`, then `set_user_session_cookie(response, token)`, and returns `{conversation_id}` only. `SessionCreateResponse` (line 82-91) has `extra="forbid"` and exposes only `conversation_id`. `grep -rn "client_secret\|openai.chatkit.sessions\|chatkit.beta" app/` returns ZERO matches; `grep -rn "/refresh\|chatkit.refresh" app/` returns ZERO matches. The router (`chatkit_protected_router`) carries router-level `dependencies=[Depends(get_user_session)]` (line 111), so every chat request reissues the cookie via the dep's sliding refresh (`user_session.py:179-184`). |
| 3  | Attachment uploads are rejected (413/415) when oversize, when claimed MIME doesn't match sniffed bytes, or when type not in allowlist (image/png, image/jpeg, image/webp, application/pdf)                                                                                                                                                                                                      | VERIFIED | `app/chatkit/attachments.py:71-76` defines `ALLOWED_MIME = frozenset({"image/png","image/jpeg","image/webp","application/pdf"})` (matches roadmap text exactly). `write_file` (line 207-316) implements 4 reject paths: oversize→413 (line 240), unrecognized→415 (line 257), allowlist miss→415 (line 265), claim-vs-sniff mismatch→415 (line 278). Tests in `tests/test_attachment_validation.py` cover all four paths plus an empty-payload→400 hardening test and an accept-path PNG round-trip; all 8 tests pass. |
| 4  | Backend startup fails loudly if `CHATKIT_DOMAIN_KEY` is missing or equals `domain_pk_local_dev` while `ENVIRONMENT=production`                                                                                                                                                                                                                                                                | VERIFIED | `app/settings.py:36-42` `_DEV_DEFAULTS` includes `"chatkit_domain_key": "domain_pk_local_dev"`. `_refuse_dev_defaults_in_production` model_validator (line 96-120) raises ValueError listing field names if `environment == "production"` and any gated value matches its dev default. Field `chatkit_domain_key: SecretStr` (line 75) is declared without default → pydantic-settings raises ValidationError if env var is missing. Runtime spot-check confirmed: gate fires with "CHATKIT_DOMAIN_KEY" in the message when env=production with dev default. `tests/test_settings_chatkit.py::test_production_with_dev_chatkit_domain_key_raises` asserts this. |
| 5  | The `chatkit_threads` row count grows by exactly 1 and `chatkit_items` by ≥2 per `POST /api/chatkit` user message (SC5)                                                                                                                                                                                                                                                                        | VERIFIED | `tests/test_chatkit_endpoint_smoke.py::test_post_chatkit_persists_thread_and_item_exactly_once` runs end-to-end (httpx AsyncClient → real Postgres test DB), monkeypatches only `agents.Runner.run_streamed` (so `chatkit.agents.stream_agent_response` runs unmocked + invokes `Store.add_thread_item` for real), then asserts `pre_threads == 0`, `pre_items == 0`, `post_threads == 1`, `post_items >= 2` after a single threads.create POST. Test passed in container run (line: `126 passed, 1 skipped`). |
| 6  | `USER_SESSION_SECRET` prod-gate parity with CHATKIT_DOMAIN_KEY                                                                                                                                                                                                                                                                                                                                 | VERIFIED | `app/settings.py:41` `_DEV_DEFAULTS` includes `"user_session_secret": "user-session-secret-change-me"` — same gate pattern. `tests/test_settings_chatkit.py::test_production_with_dev_user_session_secret_raises` asserts ValidationError matching "USER_SESSION_SECRET". Runtime spot-check confirmed both gates fire together when both fields stay at dev defaults. |

**Score:** 6/6 truths verified

### Required Artifacts

| Artifact                                                                | Expected                                                                                  | Status     | Details |
| -- | -- | -- | -- |
| `services/backend/app/api/chatkit.py`                                   | Two routers (session_router public + protected_router with cookie dep); 4 endpoints       | VERIFIED   | 348 lines; declares `chatkit_session_router` (POST /session) and `chatkit_protected_router` (POST "", POST/PUT /attachments/{id}/upload, GET /attachments/{id}/content); the protected router has `dependencies=[Depends(get_user_session)]` at line 111. Imported at `app/main.py:50` and mounted at `:204-205`. |
| `services/backend/app/auth/user_session.py`                             | `encode_user_session`, `decode_user_session`, `get_user_session` dep, sliding cookie set | VERIFIED   | 191 lines; HS256 + 4 required claims (sub/user_name/iat/exp); defensive `(jwt.InvalidTokenError, ValueError)` catch (line 176); sliding refresh on every successful invocation (line 179-184); cookie attrs `Path=/api/chatkit`, `HttpOnly=True`, `SameSite=Lax`, `Secure=(env=='production')` (line 142-150). |
| `services/backend/app/chatkit/store.py` (PgChatKitStore)                | Subclass `Store[AgentKitContext]`; 13 ChatKit Store ABC methods + generate_thread_id     | VERIFIED   | 332 lines; subclasses `Store[AgentKitContext]`; 4 thread methods + 5 item methods + 3 attachment methods + `generate_thread_id` (returns `str(context.user_session.conversation_id)`). All inserts use `pg_insert` with on-conflict-do-update for save_thread/save_item; add_thread_item is INSERT-only (SC5 invariant). No `.commit()` / `.rollback()` calls inside (transaction lifecycle owned by SessionDep). |
| `services/backend/app/chatkit/attachments.py` (AttachmentStoreImpl)     | 4 reject paths + accept; 8-column row INSERT; D-17 per-conv auth on read_file             | VERIFIED   | 376 lines; `ALLOWED_MIME` matches roadmap exactly; `SNIFF_BUFFER_BYTES = 262`; `write_file` enforces all 4 reject paths + INSERTs `ChatKitAttachment` with all 8 typed columns on accept; `read_file` checks `instance.conversation_id == context.user_session.conversation_id` and raises 403 on mismatch (line 352-356). |
| `services/backend/app/chatkit/server.py` (AgentKitServer)               | Subclass `ChatKitServer[AgentKitContext]`; wires PgChatKitStore + AttachmentStoreImpl    | VERIFIED   | 141 lines; subclasses `ChatKitServer[AgentKitContext]`; `__init__` passes `store=PgChatKitStore()` + `attachment_store=AttachmentStoreImpl()` to the SDK constructor; `respond()` uses `chatkit.agents.stream_agent_response` (the SC5-load-bearing helper); echo agent built from `settings.echo_stub_model`. |
| `services/backend/app/chatkit/context.py` (AgentKitContext)             | dataclass(slots=True) carrying request + db_session + user_session                       | VERIFIED   | 55 lines; `@dataclass(slots=True)`; 3 fields exactly as required; threaded through `server.process(payload, context)` from `chatkit_endpoint`. |
| `services/backend/app/main.py`                                          | Lifespan builds `AgentKitServer()` on `app.state.chatkit_server`; CORS + 2 routers       | VERIFIED   | Lifespan step 3 (line 91-97) builds `AgentKitServer()` and binds to `app.state.chatkit_server`; CORS middleware with `allow_credentials=True` and `allow_origins=settings.frontend_origins` at line 148-155; routers mounted at line 204-205 via two `app.include_router(...)` calls under `prefix="/api"`. |
| `services/backend/alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py` | chatkit_attachments table with 8 typed columns + FK to conversations.id                  | VERIFIED   | Migration creates `chatkit_attachments` with 8 columns (id, org_id, conversation_id, filename, sniffed_mime, claimed_mime, size_bytes, created_at) + FK to conversations.id + 3 indexes. |
| `services/backend/app/settings.py`                                      | `chatkit_domain_key` + `user_session_secret` SecretStr; both in `_DEV_DEFAULTS`          | VERIFIED   | Both fields declared without defaults (required → ValidationError if missing). Both in `_DEV_DEFAULTS` dict at line 40-41. Production validator covers both. |

### Key Link Verification

| From                                | To                                          | Via                                                | Status | Details |
| -- | -- | -- | -- | -- |
| `app/api/chatkit.py::chatkit_endpoint` | `app/chatkit/server.py::AgentKitServer.process` | `request.app.state.chatkit_server` + `await server.process(payload, context)` | WIRED | Line 193 reads `request.app.state.chatkit_server`; line 202 calls `await server.process(payload, context)`. Lifespan binds `app.state.chatkit_server = AgentKitServer()`. |
| `app/chatkit/server.py::AgentKitServer.respond` | `app/chatkit/store.py::PgChatKitStore.add_thread_item` | `chatkit.agents.stream_agent_response` (which calls `store.add_thread_item` once per finalized item) | WIRED | `respond()` line 139 yields events from `stream_agent_response(agent_context, result)`. SDK calls `store.add_thread_item` from `_process_events` on assistant message done event (test verifies). |
| `app/api/chatkit.py::chatkit_protected_router` | `app/auth/user_session.py::get_user_session` | `dependencies=[Depends(get_user_session)]` at router declaration | WIRED | Line 111 of `chatkit.py`. Router-level dep means every endpoint on this router invokes `get_user_session` BEFORE the handler runs. |
| `app/auth/user_session.py::get_user_session` | `set_user_session_cookie` | calls `set_user_session_cookie(response, new_token)` after successful decode | WIRED | Line 184 — sliding refresh issues a new cookie on every successful invocation. The `response: Response` param is the sliding-refresh seam. |
| `app/api/chatkit.py::create_session` | `app/persistence/models/conversation.py::Conversation` | `Conversation(user_name=user_name)` + `session.add(conversation)` + `await session.flush()` | WIRED | Line 151-153. Conversation row INSERT precedes cookie issuance; cookie's `sub` claim carries the inserted UUID via `encode_user_session(conversation.id, user_name)`. |
| `app/chatkit/attachments.py::AttachmentStoreImpl.write_file` | `chatkit_attachments` table | `context.db_session.add(row)` + `await context.db_session.flush()` | WIRED | Lines 299-310. Single INSERT path with all 8 typed columns. Test `test_valid_png_accepted_and_row_inserted` confirms via direct ORM query. |
| `app/main.py` (lifespan) | `app.state.chatkit_server` | `app.state.chatkit_server = AgentKitServer()` | WIRED | Line 97. Tests' conftest mirrors this manual bind because ASGITransport doesn't run lifespan (test_chatkit_endpoint_smoke smoke verifies). |

### Data-Flow Trace (Level 4)

| Artifact                          | Data Variable             | Source                                                  | Produces Real Data                | Status |
| -- | -- | -- | -- | -- |
| `chatkit_endpoint` response       | StreamingResponse body    | `await server.process(payload, context)` → SDK stream    | Yes (real Runner stream wrapped by `stream_agent_response`); test mocks only the LLM call, not the Store path | FLOWING |
| `create_session` response         | `{conversation_id}`        | `str(conversation.id)` from Conversation INSERT          | Yes (UUID v4 from DB-side insert) | FLOWING |
| `write_file` response             | FileAttachment            | filetype-sniffed bytes + DB row INSERT                   | Yes (real bytes path + 8-col row) | FLOWING |
| `read_file` response              | bytes from disk           | `ATTACHMENT_DIR.glob(f"{attachment_id}.*")`              | Yes (Path.read_bytes via to_thread) | FLOWING |
| `get_user_session` returns        | UserSession dataclass     | `decode_user_session(token)`                             | Yes (PyJWT decode + UUID parse)   | FLOWING |
| `chatkit_threads` row INSERT      | ChatKitThread             | `pg_insert(ChatKitThread)` in `save_thread`              | Yes (SDK calls save_thread on threads.create) | FLOWING |
| `chatkit_items` row INSERT        | ChatKitItem               | `pg_insert(ChatKitItem)` in `add_thread_item`            | Yes (SDK calls add_thread_item per finalized ThreadItem; SC5 test verifies row count >= 2) | FLOWING |

### Behavioral Spot-Checks

| Behavior                                                  | Command                                                                                                                                              | Result                          | Status |
| -- | -- | -- | -- |
| All Phase 4 imports resolve                               | `python -c "from app.api.chatkit import ...; from app.chatkit.store import PgChatKitStore; from app.chatkit.server import AgentKitServer; ..."`     | imports ok                      | PASS |
| Routers expose 4 endpoints (session + chat + 2 attach)    | inspect `chatkit_session_router.routes` + `chatkit_protected_router.routes`                                                                          | 1 + 3 routes                    | PASS |
| Protected router has cookie dep                           | `len(chatkit_protected_router.dependencies)` should be 1                                                                                             | 1                               | PASS |
| Prod-secret gate fires for both keys                      | `Settings(env=production, chatkit_domain_key=dev_default, user_session_secret=dev_default)`                                                         | ValueError lists CHATKIT_DOMAIN_KEY and USER_SESSION_SECRET | PASS |
| Prod-secret gate passes when rotated                      | `Settings(env=production, all-rotated)`                                                                                                              | constructs OK                   | PASS |
| Full backend test suite (in-container)                    | `docker exec backend uv run pytest tests/ --no-header -q`                                                                                            | 126 passed, 1 skipped, 0 failed | PASS |
| ChatKit tables exist in live DB                           | `psql \dt`                                                                                                                                            | chatkit_threads, chatkit_items, chatkit_attachments all present | PASS |
| No `/refresh` endpoint exists                             | `grep -rn "/refresh\|chatkit/refresh" app/`                                                                                                          | zero matches                    | PASS |
| No `client_secret` minting / OpenAI-hosted ChatKit calls  | `grep -rn "openai.chatkit.sessions\|chatkit.beta\|client_secret" app/` (excl. comments stating "no client_secret")                                  | only the doc-string note in user_session.py confirming absence | PASS |
| Only `store.py` writes to chatkit_threads/items           | grep across `app/` for ChatKitThread/ChatKitItem inserts/updates/deletes                                                                              | only store.py                   | PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| -- | -- | -- | -- | -- |
| CHAT-01 | 04-08 (declared), 04-09 (wired) | Backend mounts ChatKit's `ChatKitServer` (subclass `AgentKitServer`) as a single `POST /api/chatkit` endpoint per the official sample pattern | SATISFIED | `app/api/chatkit.py:168` POST handler; `app/chatkit/server.py:54` `class AgentKitServer(ChatKitServer[AgentKitContext])`; mounted at `app/main.py:205`. Marked Complete in REQUIREMENTS.md traceability table. |
| CHAT-02 | (no plan exclusively owns; 04-05 + 04-07 + 04-09) | Backend implements a `PgChatKitStore` against Postgres as the only write path for ChatKit thread/item state | SATISFIED | `app/chatkit/store.py` is the only writer; SC5 smoke test verifies thread+items grow correctly through this path; Pitfall #1 documented in module docstring. Marked Complete in REQUIREMENTS.md traceability table. |
| CHAT-03 | 04-08 + 04-11 (reconciliation) | Backend exposes `POST /api/chatkit/session` ... issues HttpOnly signed-JWT user-session cookie scoped to `Path=/api/chatkit` and returns `{conversation_id}` | SATISFIED | `create_session` handler + `set_user_session_cookie` set Path=/api/chatkit, HttpOnly=True, returns SessionCreateResponse(conversation_id=...) only. Test `test_post_session_returns_200_with_conversation_id_and_sets_cookie` + 7 422 cases all pass. Marked Complete. |
| CHAT-04 | 04-03 + 04-08 + 04-11 (reconciliation) | Backend implements sliding-TTL user-session cookie reissue on every successful `/api/chatkit*` request (FastAPI dep `get_user_session` mounted router-level) | SATISFIED | `get_user_session` reissues cookie on every successful invocation (user_session.py:179-184). Router-level dep on `chatkit_protected_router`. `test_sliding_refresh_emits_new_set_cookie_on_protected_hit` verifies. Marked Complete. |
| CHAT-05 | 04-04 (model+migration) + 04-06 (impl) + 04-08 (routes) | Image and document attachments via ChatKit's native attachment endpoints; uploads validated by size + MIME sniff + type allowlist | SATISFIED | `AttachmentStoreImpl` 4 reject paths + accept; 8 tests in `test_attachment_validation.py` all pass. Marked Complete. |
| CHAT-06 | 04-02 (settings + .env.example) + 04-10 (env activation) | Backend startup checks fail loudly if domain-key / public-key configuration is missing or wrong | SATISFIED | `_DEV_DEFAULTS` gate; tests `test_production_with_dev_chatkit_domain_key_raises` etc.; runtime spot-check confirmed. Marked Complete. |

All 6 phase-mapped requirements (CHAT-01..CHAT-06) accounted for. No orphaned or unmapped requirement IDs found.

### Anti-Patterns Found

| File                                            | Line          | Pattern                                                                            | Severity | Impact |
| -- | -- | -- | -- | -- |
| `app/api/chatkit.py`                            | 252, 322      | `assert isinstance(server.attachment_store, AttachmentStoreImpl)` for type narrow  | Info     | Stripped under `python -O`; type-narrow becomes a no-op at runtime. Today the duck-typed call still works because Python doesn't enforce, but it's fragile. (REVIEW IN-01.) |
| `app/api/chatkit.py`                            | 337           | `f'inline; filename="{attachment.name}"'` — raw f-string interpolation of DB-stored filename | Warning  | CR-01 BLOCKER from review. Filename injection (CRLF, quote-injection) into Content-Disposition header. ASGI server normally filters CR/LF but the failure mode is fragile. Real exposure is filename rendering edge cases. |
| `app/auth/user_session.py`                      | 179-184       | sliding refresh resets BOTH `iat` and `exp` to now / now+ttl                       | Warning  | WR-02. Loses the "session began at" observability. Inconsistent with the docstring claim of "extends `exp`". Functionally still secure, just not properly sliding (it's "fresh-token issuance"). |
| `app/chatkit/store.py` + `app/api/chatkit.py`   | various        | No check that `thread_id` (from SDK protocol body) matches `context.user_session.conversation_id` | Warning  | CR-02 BLOCKER from review. Cross-conversation read/write — see human verification item 3. The phase goal text "single write path" is met (only store.py writes), but the architectural intent of T-04-05 mitigation parity for ChatKit thread/item ops is missing. |
| `app/chatkit/store.py::delete_thread`           | 114-122       | Deletes from `chatkit_items` + `chatkit_threads` but NOT `chatkit_attachments`     | Warning  | CR-04 BLOCKER from review. On-disk bytes orphan; FK constraint will block deleting Conversation if attachments exist. D-18 documents WRITE-only retention but the call path leaks privacy data on user-driven delete. |
| `app/chatkit/attachments.py::_pending_claims`   | 108           | unbounded in-memory dict — no TTL, no max cap                                      | Warning  | WR-04. Resource leak / DoS via abandoned-upload create_attachment storms. |
| `app/chatkit/attachments.py::read_file`         | 361-367       | `ATTACHMENT_DIR.glob(f"{attachment_id}.*")[0]` non-deterministic on collision      | Warning  | WR-06. attachment_id is constrained by `generate_attachment_id` today, but route doesn't validate the path param against the format. Defensive regex would cost nothing. |
| `app/auth/user_session.py::set_user_session_cookie` | 142-150     | No `domain=` attribute on cookie                                                    | Warning  | WR-01. Sub-domain leakage hardening lapse for prod fork deploys; SameSite=Lax is the chosen mitigation. |
| `app/settings.py`                               | 80            | `echo_stub_model: str = "gpt-5.4-mini"`                                             | Warning  | CR-03 BLOCKER from review. Fictional model ID — would 404 against real OpenAI. Mitigation: tests mock `Runner.run_streamed`; Phase 5 deletes this field. Operational risk only if Phase 4 is run against real OpenAI before Phase 5 lands. |
| `services/backend/pyproject.toml`               | 23            | `"openai>=2.33"` (no upper bound)                                                    | Info     | CR-03 secondary. Other deps in this project use `<N+1` pinning convention. A future major bump could break the SDK chain on `uv lock` refresh. |

### Notable Code-Review Concerns Affecting Goal Achievement

The phase plan's own code review (`04-REVIEW.md`) flagged 4 BLOCKER findings (CR-01..CR-04). Verified status of each against this phase's success criteria:

- **CR-01 (Header injection via `Content-Disposition`)**: Real security warning. Does NOT violate any of the 6 phase success criteria (attachment validation pre-INSERT is correct; the injection is in the DOWNLOAD response). Goal achievement preserved; flag for follow-up patch before Phase 7.
- **CR-02 (Cross-conversation thread-id write)**: Real security warning. SC1 ("no other code path writes to ChatKit thread/item tables") is technically met — `PgChatKitStore` is the only writer — BUT a user with a valid cookie for conv A can use the SDK protocol to drive that single writer against conv B's thread. The architectural intent (D-17 parity) is not met. **Routing to human verification item 3** for explicit accept/block decision.
- **CR-03 (Fictional `gpt-5.4-mini` model literal)**: Real correctness issue at production runtime. Does NOT violate any of the 6 success criteria; tests mock the runner, so SC5 passes. Phase 4 is explicitly an "echo stub" replaced in Phase 5. **Routing to human verification item 1** for a real-OpenAI smoke before commit-merge.
- **CR-04 (`delete_thread` doesn't cascade attachments)**: Real data-integrity / privacy issue. Does NOT violate any of the 6 success criteria. Operational gap; flag for follow-up patch.

The 4 BLOCKERs are operational/security findings that need follow-up but do NOT prevent the literal text of the 6 phase success criteria from being VERIFIED in code. Per the verifier instructions, these are surfaced as warnings + human-verification items rather than gaps.

### Human Verification Required

See the `human_verification` section of the frontmatter. Three items:

1. **End-to-end real-OpenAI smoke** — confirm the echo stub actually runs against a live model (CR-03 mitigation).
2. **Cookie attribute audit in browser dev-tools** — confirm dev/prod posture before Phase 7 hand-off.
3. **Cross-conversation thread-id attack regression** — explicit user decision: accept CR-02 as v1 risk or block until guard added.

### Gaps Summary

No gaps relative to the explicit phase success criteria (SC1-SC6). All 6 are VERIFIED in code. The phase goal is achieved at the success-criteria level.

However, the phase produced 4 BLOCKER findings in code review (CR-01..CR-04) that affect the *spirit* of the architectural intent — particularly CR-02 (cross-conversation thread access) which sits adjacent to SC1 without strictly violating its text. These are surfaced as human verification items rather than gaps because:

- The phase's own code review (`04-REVIEW.md`) already documents them with `status: issues_found`
- They don't violate the literal success criteria text from ROADMAP.md
- They require human decisions (accept v1 risk vs block, real-OpenAI smoke timing, etc.)

The verifier recommends the user EITHER:
- **Accept and proceed:** acknowledge the 4 BLOCKERs as known-followup-items tracked in the review, mark phase done, and address them before Phase 7 (which will exercise the same surfaces from the user-FE).
- **Block and patch:** triage CR-01..CR-04 (especially CR-02 which is a security gap with low-effort fix — one line per Store method) before commit-merge.

---

_Verified: 2026-05-03T22:30:00Z_
_Verifier: Claude (gsd-verifier)_
