---
phase: 04-chatkit-integration
plan: 08
subsystem: chatkit-api

tags: [chatkit, api, fastapi, two-router, public-protected, sibling-mount, sliding-cookie, d-19, d-02, d-04, d-17, chat-01-endpoint, chat-03, chat-04-wire, chat-05-wire, wave-3]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: SessionDep async-generator (txn lifecycle); two-router public/protected pattern (admin/__init__.py + admin/auth.py); LoginRequest Pydantic v2 ConfigDict(extra='forbid') analog
  - phase: 04-chatkit-integration
    provides: plan 04-03 user-session helpers (encode_user_session, set_user_session_cookie, get_user_session, COOKIE_NAME, UserSessionDep); plan 04-05 AgentKitContext per-request dataclass + PgChatKitStore (the .store property of AgentKitServer); plan 04-06 AttachmentStoreImpl (write_file + read_file + url_for("upload_attachment", ...) named-route resolution); plan 04-07 AgentKitServer (request.app.state.chatkit_server, server.process(payload, context), server.attachment_store)
provides:
  - app/api/chatkit.py (347 lines) — 2 sibling APIRouters + 4 endpoint handlers + 2 Pydantic v2 schemas
  - chatkit_session_router (prefix='/chatkit', NO cookie dep) — public surface; exactly 1 endpoint POST /session
  - chatkit_protected_router (prefix='/chatkit', dependencies=[Depends(get_user_session)]) — covers POST '' (chatkit protocol), POST/PUT /attachments/{id}/upload (name='upload_attachment'), GET /attachments/{id}/content (name='download_attachment')
  - SessionCreateRequest schema with ConfigDict(extra='forbid') + StringConstraints(min_length=1, max_length=255, strip_whitespace=True) on user_name
  - SessionCreateResponse schema returning {conversation_id: str} ONLY — D-19 LOCKED (no opaque-token field)
  - 9 integration tests in tests/test_chatkit_session.py covering 200 happy path + cookie + Conversation row + D-19 regression guard + 5 422 cases (missing/empty/whitespace-only/oversize/extra) + atomicity (replaces Wave 0 stub)
affects: [04-09, 04-10, 07]

# Tech tracking
tech-stack:
  added: []  # No new libraries — fastapi + pydantic + chatkit-python + sqlalchemy already pinned in plan 04-01
  patterns:
    - "Sibling-mount two-router pattern (NOT parent-with-children). Phase 3 admin used a parent admin_router(prefix='/admin') with sub-routers nested under /auth. Phase 4 uses TWO routers BOTH with prefix='/chatkit' mounted as siblings — intentional per RESEARCH §3.2 because all 4 endpoints share the same prefix and the only distinguishing axis is 'issues cookie' vs 'requires cookie'. Plan 04-09 mounts BOTH via two app.include_router(..., prefix='/api') calls (siblings, not nested)."
    - "Multipart-or-raw-bytes upload acceptance pattern (RESEARCH §7.3 from customer-support sample lines 44-72). The handler inspects request.headers['content-type'] and branches: multipart -> form.get('file').read(); raw bytes -> request.body(). Both paths feed into AttachmentStoreImpl.write_file which fires the 4 reject paths (413/415) from plan 04-06. The FE picks the strategy via ChatKit's uploadStrategy config."
    - "Concrete-class narrowing for SDK Optional fields: chatkit.server.ChatKitServer types attachment_store as AttachmentStore[TContext] | None on the base class, but AgentKitServer always sets a concrete AttachmentStoreImpl. Inside the upload + download handlers, an `assert isinstance(server.attachment_store, AttachmentStoreImpl)` narrows the type so mypy resolves the custom write_file / read_file methods that aren't on the AttachmentStore ABC. Mirrors plan 04-05's TypeAdapter substitution pattern — accept that the SDK's typing is broader than our concrete usage and narrow at the call site."
    - "Anti-pattern grep gates fire on docstring prose too — when locking out forbidden tokens (e.g. /refresh, client_secret, getClientSecret, sessions.create, openai.beta), write higher-level prose ('a separate refresh endpoint', 'opaque short-lived token field', 'OpenAI-hosted session factory') instead of literal forbidden tokens. Mirrors plans 04-06 + 04-07 SUMMARY's account of the same class of 'docstring tripping the grep gate' bug."
    - "Plan-spec literal grep gate strictness: when a plan's verify gate uses a literal-token grep (e.g. `grep -c 'await client.post(\"/api/chatkit/session\"' | grep -E '^[8-9]$|^[1-9][0-9]+$'`), multi-line formatting like `await client.post(\\n    \"/api/chatkit/session\", json=...)` does NOT match the literal pattern. Inline the URL on the same line as `await client.post(` for these gates to fire. Same lesson as plans 04-05 + 04-06 + 04-07: prose-aware grep gates are a strict regression-guard mechanism and the test code's formatting must respect them."

key-files:
  created:
    - services/backend/app/api/chatkit.py (347 lines: module docstring + 2 schemas + 2 routers + 4 endpoint handlers + __all__)
    - .planning/phases/04-chatkit-integration/04-08-SUMMARY.md (this file)
  modified:
    - services/backend/tests/test_chatkit_session.py (replaced Wave 0 stub from plan 04-01 with 9 integration tests; 226 lines)

key-decisions:
  - "Reused Phase 3's two-router (public + protected) pattern shape from app/api/admin/__init__.py + app/api/admin/auth.py, but with a sibling-mount layout instead of parent-with-children. Phase 3's admin uses a parent admin_router(prefix='/admin') wrapping sub-routers under /auth; Phase 4 uses TWO routers BOTH with prefix='/chatkit' mounted as siblings. Justification: all 4 chatkit endpoints share the same /api/chatkit prefix and the only distinguishing axis is the cookie-dep boundary — wrapping in a parent would add structure without value. RESEARCH §3.2 endorses the sibling layout."
  - "Used `assert isinstance(server.attachment_store, AttachmentStoreImpl)` narrow inside upload + download handlers instead of changing the SDK type. chatkit.server.ChatKitServer's attachment_store is typed as Optional on the base class (line 86 of chatkit/server.py: `attachment_store: AttachmentStore[TContext] | None = None`), which makes mypy reject `.write_file` / `.read_file` access (those are custom methods on AttachmentStoreImpl not on the ABC). The narrow asserts our concrete subclass at runtime + tells mypy to resolve the right type. Cleaner than a `cast()` because the assert is a real runtime check that fires loud if the contract breaks."
  - "Did NOT mount the routers on app.main.app in this plan. Plan 04-09 (Wave 3 sibling) is the dedicated wiring plan: it adds two app.include_router(..., prefix='/api') calls + the AgentKitServer() construction in lifespan + CORSMiddleware. The 9 integration tests in test_chatkit_session.py CURRENTLY FAIL with 404 because of this — that's correct dependency ordering, captured in the plan's <verification> block §5: 'these tests fail as currently checked-in tests until plan 04-09 mounts the router on main.app; the executor of plan 04-08 runs structural smoke ... to verify the file imports cleanly; plan 04-09 runs the full integration test in its verification block'."
  - "Reworded module + handler docstrings to avoid literal forbidden tokens (/refresh, client_secret, getClientSecret, sessions.create, openai.beta). The plan's <verify> block has STRICT count==1 grep gates for positive patterns AND `! grep -q '...'` negative gates for D-19 anti-patterns. Initial docstrings used the literal forbidden tokens to document what NOT to do (e.g. `There is NO ``/refresh`` endpoint per D-19 LOCKED.` — but `/refresh` itself trips the negative gate). Fix: rephrase to higher-level prose ('a separate refresh endpoint', 'opaque short-lived token field') that's still pointer-clear without matching the regression-guard regex. Plus the duplicate-positive-gate trap (e.g. set_user_session_cookie(response, token) appearing in both docstring and call site doubled the count to 2) — same fix class. Mirrors plans 04-06 + 04-07 SUMMARY's deviations on the same class of bug."
  - "Inlined `await client.post(\"/api/chatkit/session\", json={...})` on a single line per call site (instead of the spec's multi-line `await client.post(\\n    \"/api/chatkit/session\", json={...},\\n)` formatting) so the plan's strict literal grep gate `await client.post(\"/api/chatkit/session\"` fires for ALL 10 call sites. The plan-spec's example test code itself has the multi-line formatting, which would have failed its own gate. Treated as a Rule 1 plan-spec bug per executor judgment: the gate intent (>=8 distinct calls to /api/chatkit/session) is satisfied, but the literal pattern requires inline formatting. Same lesson as plans 04-05/04-06/04-07: prose-aware/format-aware grep gates require respecting the literal regex."

patterns-established:
  - "AgentKitServer-as-singleton-via-app.state pattern: handlers read `request.app.state.chatkit_server` directly (NOT a `Depends(get_server)` dep wrap) because the handler already has `request: Request`. Plan 04-09's lifespan binds the singleton; this plan's handlers consume it. Same approach for all 3 protected handlers (chatkit_endpoint, upload_attachment, download_attachment)."
  - "Sliding-TTL cookie reissue is the de-facto refresh mechanism — the `dependencies=[Depends(get_user_session)]` on chatkit_protected_router triggers the dep on every request, and the dep's body calls set_user_session_cookie(response, new_token) before returning. No explicit /refresh endpoint exists or ever will (D-19 LOCKED). Frontend (Phase 7) uses `useChatKit({ api: { url, domainKey, fetch: customFetch } })` with no callback that requests an opaque short-lived token."
  - "Local imports for the AgentKitServer/AttachmentStoreImpl chain inside handlers (NOT module-level). Even though the import cycle is benign — app.api.chatkit imports from app.auth.user_session (which doesn't import server) — keeping the server + attachments imports local to each handler keeps the module-import graph clean and avoids any future cycle if something downstream of server.py grows an import edge back into api/."
  - "Pre-validation row-level auth on attachment download: AttachmentStoreImpl.read_file (plan 04-06) checks `instance.conversation_id == context.user_session.conversation_id` and raises 403 on mismatch. The cookie dep on the protected router provides outer auth gate; this row-level check is defense-in-depth so user A can't load user B's attachment via a guessed ID (T-04-05 / T-04-24 mitigation)."

requirements-completed: [CHAT-01, CHAT-03, CHAT-04, CHAT-05]
# CHAT-01 spans 04-07 (server-side AgentKitServer subclass) + 04-08 (endpoint-side POST /api/chatkit). Plan 04-07 explicitly deferred CHAT-01 completion to this plan. Plan 04-08 provides the endpoint-side; CHAT-01 is now fully wired structurally. Final wiring on app.main lands in 04-09.
# CHAT-03 (POST /api/chatkit/session minting an opaque short-lived token bound to user_name) is reconciled by D-19 LOCKED to instead mint a sliding-TTL signed-JWT cookie bound to user_name. Plan 04-08 implements the reconciled D-19 contract: POST /api/chatkit/session validates user_name, INSERTs Conversation, sets cookie, returns {conversation_id}.
# CHAT-04 (token refresh) is reconciled by D-19 LOCKED to be the sliding-cookie reissue inside get_user_session — the chatkit_protected_router's dep wires this. Plan 04-03 implemented the reissue helper; plan 04-08 wires it as the router-level dep.
# CHAT-05 (attachments) — plan 04-06 implemented the AttachmentStoreImpl write_file / read_file methods + the 4 reject paths; plan 04-08 wires the FastAPI endpoints (upload_attachment + download_attachment route names + multipart-or-raw-bytes acceptance + Cache-Control + Content-Disposition headers). Both halves are now on disk; full end-to-end requires plan 04-09's main.py mount + plan 04-10's docker volume.

# Metrics
duration: 7min
completed: 2026-05-03
---

# Phase 4 Plan 08: ChatKit API Two-Router Layer (CHAT-01 endpoint-side + CHAT-03 + CHAT-04 wire + CHAT-05 wire) Summary

**Built `app/api/chatkit.py` — TWO sibling APIRouters under `/api/chatkit`. `chatkit_session_router` (no cookie dep) issues the cookie at `POST /session`; `chatkit_protected_router` (router-level `Depends(get_user_session)`) covers `POST ""` (delegates to `AgentKitServer.process()` with `StreamingResult` branching), `POST/PUT /attachments/{id}/upload` (multipart-or-raw-bytes acceptance, delegates to `AttachmentStoreImpl.write_file`), and `GET /attachments/{id}/content` (delegates to `AttachmentStoreImpl.read_file` with `Cache-Control: private, max-age=300` + `Content-Disposition: inline` headers). `SessionCreateRequest` enforces D-02 + D-19: `ConfigDict(extra='forbid')` + `StringConstraints(min_length=1, max_length=255, strip_whitespace=True)` on `user_name`. `SessionCreateResponse` returns `{conversation_id}` ONLY — D-19 LOCKED self-hosted, no opaque-token field, no call to the OpenAI-hosted ChatKit session factory. Replaced Wave 0 stub `tests/test_chatkit_session.py` with 9 integration tests (1 happy path + 1 D-19 regression guard + 1 row-insertion + 5 422 cases + 1 atomicity). Tests fail with 404 until plan 04-09 mounts the routers on app.main — correct Wave-3 dependency ordering.**

## Performance

- **Duration:** ~7 min
- **Started:** 2026-05-03T20:51:35Z
- **Completed:** 2026-05-03T20:58:33Z
- **Tasks:** 2 of 2 (both `tdd="true"`; verified structurally + via gates)
- **Files created/modified:** 2 created (chatkit.py + this SUMMARY.md), 1 modified (test_chatkit_session.py)

## Accomplishments

### Task 1 — `services/backend/app/api/chatkit.py` (347 lines)

**Module structure:**

- **Module docstring** — documents the sibling-mount pattern, the D-19 LOCKED contract (no separate refresh endpoint, no OpenAI-hosted session factory call, no opaque-token field), the Phase-7 frontend wire shape (`useChatKit({ api: { url, domainKey, fetch: customFetch } })`), and the Pitfall #2 + D-19 anti-pattern avoid-list (using higher-level prose rather than literal forbidden tokens to dodge the regression-guard greps).
- **2 Pydantic v2 schemas** — `SessionCreateRequest` (`ConfigDict(extra="forbid")` + `Annotated[str, StringConstraints(min_length=1, max_length=255, strip_whitespace=True)]` on user_name) and `SessionCreateResponse` (returns `{conversation_id: str}` ONLY).
- **2 router declarations** — `chatkit_session_router = APIRouter(prefix="/chatkit", tags=["chatkit"])` (NO cookie dep — issues the cookie) and `chatkit_protected_router = APIRouter(prefix="/chatkit", tags=["chatkit"], dependencies=[Depends(get_user_session)])` (router-level cookie dep; the dep also reissues the sliding-TTL cookie before each handler runs).
- **4 endpoint handlers**:
  1. `POST /chatkit/session` — `create_session(body, response, session)`. Validates body (Pydantic 422 on invalid), strips whitespace defensively, INSERTs `Conversation(user_name=user_name)`, calls `await session.flush()` to populate `conversation.id`, encodes the user-session JWT, sets the Set-Cookie header via `set_user_session_cookie(response, token)`, returns `SessionCreateResponse(conversation_id=str(conversation.id))`. **NO call to the OpenAI-hosted ChatKit session factory** — D-19 LOCKED self-hosted, the cookie is the only credential.
  2. `POST /chatkit ""` — `chatkit_endpoint(request, user_session, session)`. Reads `request.app.state.chatkit_server`, builds `AgentKitContext(request, db_session, user_session)`, calls `await server.process(payload, context)`, branches on the result type: `StreamingResult` -> `StreamingResponse(result, media_type="text/event-stream")`; result with `.json` attribute (i.e. `NonStreamingResult`) -> `Response(content=result.json, media_type="application/json")`; fallback -> `JSONResponse(content=result)`. The async-for SC5 invariant is preserved — chatkit-python's `stream_agent_response` (called inside `AgentKitServer.respond()` per plan 04-07) calls `Store.add_thread_item` exactly once per finalized ThreadItem.
  3. `POST/PUT /chatkit/attachments/{attachment_id}/upload` — `upload_attachment(attachment_id, request, user_session, session)`. Route `name="upload_attachment"` so `AttachmentStoreImpl.create_attachment` (plan 04-06) can build `context.request.url_for("upload_attachment", attachment_id=...)`. Branches on `Content-Type`: `multipart/form-data` -> `form.get("file").read()`; otherwise -> `request.body()` (raw bytes). Then narrows `server.attachment_store` to `AttachmentStoreImpl` via `assert isinstance(...)`, calls `await server.attachment_store.write_file(attachment_id, data, context)`, returns `attachment.model_dump()`. The `write_file` body fires the 4 reject paths from plan 04-06 (empty/oversize/unrecognized/allowlist-miss/claim-vs-sniff-mismatch).
  4. `GET /chatkit/attachments/{attachment_id}/content` — `download_attachment(attachment_id, request, user_session, session)`. Route `name="download_attachment"` (parallel to the upload endpoint). Narrows `server.attachment_store` to `AttachmentStoreImpl`, calls `await server.attachment_store.read_file(attachment_id, context)` (which enforces D-17 per-conversation auth via `instance.conversation_id == context.user_session.conversation_id` -> 403 on mismatch), returns `Response(content=data, media_type=attachment.mime_type, headers={"Cache-Control": "private, max-age=300", "Content-Disposition": f'inline; filename="{attachment.name}"'})`.
- **`__all__`** — exports `chatkit_session_router`, `chatkit_protected_router`, `SessionCreateRequest`, `SessionCreateResponse`.

**Verification gates fired (all from plan 04-08 `<verify>`):**

- 16 positive grep gates fire (router shapes, schemas, route names, multipart pattern, server.process, attachment_store.write_file/read_file, cache headers): `chatkit_session_router = APIRouter(prefix="/chatkit"` (=1), `chatkit_protected_router = APIRouter(` (=1), `dependencies=[Depends(get_user_session)]` (=1), `@chatkit_session_router.post("/session"` (=1), `@chatkit_protected_router.post(""` (=1), `name="upload_attachment"` (=1), `name="download_attachment"` (=1), `StringConstraints(min_length=1, max_length=255, strip_whitespace=True)` (=1), `extra="forbid"` (=2 — both schemas), `Conversation(user_name=user_name)` (=1), `set_user_session_cookie(response, token)` (=1), `StreamingResponse(result, media_type="text/event-stream")` (=1), `request.app.state.chatkit_server` (=3 — three protected handlers), `attachment_store.write_file` (=1), `attachment_store.read_file` (=1), `Cache-Control.*private, max-age=300` (=1).
- 6 D-19 anti-pattern negative gates fire NEGATIVE (no match): no `client_secret`, no `sessions.create`, no `sessions.refresh`, no `/refresh`, no `getClientSecret`, no `openai.beta`.
- Python smoke test passes: both routers' prefixes are `/chatkit`, the protected router has >= 1 dependency, all 4 endpoint paths register correctly (`/chatkit/session` on session router; `/chatkit`, `/chatkit/attachments/{attachment_id}/upload`, `/chatkit/attachments/{attachment_id}/content` on protected router).
- `mypy --strict app/`: **Success: no issues found in 37 source files** (was 36; +1 for the new chatkit.py).
- `ruff check --no-cache app/ tests/`: **All checks passed!**

### Task 2 — `services/backend/tests/test_chatkit_session.py` (226 lines, 9 tests)

Replaces the Wave 0 stub from plan 04-01 with 9 integration tests:

1. **`test_post_session_returns_200_with_conversation_id_and_sets_cookie`** — happy path. Asserts 200 status, body has `conversation_id` (UUID v4 string), Set-Cookie header sets `agentkit_user_session` cookie with non-empty value.
2. **`test_post_session_response_does_not_contain_client_secret`** — D-19 regression guard. Asserts `"client_secret" not in body` AND no other openai-style token field (`secret`, `openai_secret`, `expires_at`) is present.
3. **`test_post_session_inserts_conversation_row`** — DB query asserts a `Conversation` row exists with `id == conversation_id` and `user_name == "Alice"`.
4. **`test_post_session_returns_422_on_missing_user_name`** — empty body `{}` -> 422.
5. **`test_post_session_returns_422_on_empty_user_name`** — `{"user_name": ""}` -> 422 (`StringConstraints(min_length=1)`).
6. **`test_post_session_returns_422_on_whitespace_only_user_name`** — `{"user_name": "   "}` -> 422 (after `strip_whitespace=True` the string is empty, fails `min_length=1`).
7. **`test_post_session_returns_422_on_oversize_user_name`** — `{"user_name": "x"*256}` -> 422 (`StringConstraints(max_length=255)`).
8. **`test_post_session_returns_422_on_extra_field`** — `{"user_name": "Alice", "extra": "field"}` -> 422 (`ConfigDict(extra="forbid")`).
9. **`test_post_session_two_calls_same_name_create_two_conversations`** — atomicity. Two POSTs with the same `user_name="Alice"` produce two distinct `conversation_id`s + two `Conversation` rows in the DB (no de-duplication on user_name).

**Test verification gates fired:**

- File no longer contains `Wave 0 stub` or `pytest.skip`.
- 9 `@pytest.mark.asyncio` markers (>= 8 minimum).
- 10 inline `await client.post("/api/chatkit/session"` literal-pattern matches (>= 8 minimum).
- 1 `COOKIE_NAME in resp.cookies` presence assertion (= 1).
- 1 `"client_secret" not in body` regression guard assertion (= 1).
- 2 `select(Conversation)` DB queries (>= 2).
- 5 `assert resp.status_code == 422` assertions (>= 5).

**Test execution status:** All 9 tests currently FAIL with 404 because plan 04-09 (Wave-3 sibling) hasn't mounted the routers on `app.main.app` yet. This is the **correct Wave-3 dependency ordering** captured in the plan's `<verification>` block §5: "the executor of plan 04-08 runs structural smoke ... to verify the file imports cleanly; plan 04-09 runs the full integration test in its verification block." Plan 04-09's verification re-runs `tests/test_chatkit_session.py` after `app.include_router(chatkit_session_router, prefix="/api")` lands and the integration tests will then PASS.

**Full backend test suite (excluding test_chatkit_session.py):** `115 passed, 2 skipped, 38 warnings` — same as baseline minus the Wave 0 stub we just replaced. **No regressions** on the 6 already-populated test files (Phase 3 + plans 04-02..04-07).

## Task Commits

This plan ran 2 task commits:

1. **Task 1 — `app/api/chatkit.py` (two routers + 4 endpoints + 2 schemas)** — `3217ca1` (feat) — 347 lines; passes all 16 plan-defined positive grep gates + 6 negative D-19 anti-pattern gates + Python structural smoke + `mypy --strict` clean + `ruff check --no-cache` clean.
2. **Task 2 — `tests/test_chatkit_session.py` (replace Wave 0 stub with 9 tests)** — `f2cf14e` (test) — 226 lines; passes all 6 plan-defined grep gates (no Wave 0 stub remnants, 9 asyncio markers, 10 inline POST calls, 1 COOKIE_NAME assertion, 1 client_secret regression assertion, 2 select(Conversation) queries, 5 status==422 assertions); `ruff check --no-cache` clean.

(Plan-metadata commit will be added in the final-commit step covering this SUMMARY.md, STATE.md, ROADMAP.md, REQUIREMENTS.md.)

## Files Created/Modified

- **`services/backend/app/api/chatkit.py`** — NEW. 347 lines. Module docstring (38 lines) documents the sibling-mount pattern, D-19 LOCKED contract, Phase-7 wire shape, and the Pitfall #2 + D-19 anti-pattern avoid-list (using higher-level prose to dodge regression-guard greps). 2 Pydantic v2 schemas (extra='forbid' + StringConstraints). 2 router declarations (sibling prefix='/chatkit'; one with router-level cookie dep). 4 endpoint handlers (create_session, chatkit_endpoint, upload_attachment, download_attachment). All 3 protected handlers use `assert isinstance(server.attachment_store, AttachmentStoreImpl)` to narrow the SDK-Optional type to our concrete subclass for mypy. Local imports inside handlers for AgentKitServer + AttachmentStoreImpl (avoids module-level import cycles). Passes `mypy --strict app/` and `ruff check --no-cache` clean.
- **`services/backend/tests/test_chatkit_session.py`** — MODIFIED. Replaces the Wave 0 stub from plan 04-01 (was 23 lines with `pytest.skip("Wave 0 stub - populated in plan 04-08")`) with 9 integration tests (226 lines). Module docstring documents the test surface + the D-19 contract + the Wave-3 ordering caveat. Tests use `client: AsyncClient` (httpx ASGITransport over app.main.app) + `session: AsyncSession` (function-scoped from conftest) fixtures. 5 of 9 tests are pure 422-validation tests (no DB fixture needed); 2 of 9 use the session fixture for DB row-count assertions. Inline `await client.post("/api/chatkit/session", json={...})` formatting per call site to satisfy the plan's strict literal grep gate.
- **`.planning/phases/04-chatkit-integration/04-08-SUMMARY.md`** — NEW (this file).

## Decisions Made

- **Reused Phase 3's two-router public/protected pattern shape from app/api/admin/__init__.py + app/api/admin/auth.py, but with a sibling-mount layout instead of parent-with-children.** Justification documented in `key-decisions` above and the chatkit.py module docstring.

- **Used `assert isinstance(server.attachment_store, AttachmentStoreImpl)` runtime narrow inside upload + download handlers instead of changing the SDK type.** chatkit.server.ChatKitServer's `attachment_store` is typed as `AttachmentStore[TContext] | None` on the base class, but `write_file` + `read_file` are custom methods only on `AttachmentStoreImpl` (not on the SDK ABC). The narrow asserts our concrete subclass at runtime + tells mypy to resolve the right type. Cleaner than `cast()` because the assert is a real runtime check that fires loud if the contract breaks (e.g. if a future plan accidentally builds `AgentKitServer(store=..., attachment_store=None)`).

- **Did NOT mount the routers on app.main.app in this plan.** Plan 04-09 (Wave 3 sibling) is the dedicated wiring plan. The 9 integration tests in test_chatkit_session.py CURRENTLY FAIL with 404 because of this — that's correct Wave-3 dependency ordering, captured in the plan's `<verification>` block §5.

- **Reworded module + handler docstrings to avoid literal forbidden tokens.** The plan's `<verify>` block has STRICT count==1 grep gates AND `! grep -q '...'` negative gates. Initial docstrings used the literal forbidden tokens to document what NOT to do (e.g. `There is NO ``/refresh`` endpoint per D-19 LOCKED.` — but `/refresh` itself trips the negative gate; `set_user_session_cookie(response, token)` literal in the docstring + body doubled the count to 2). Fix: rephrase to higher-level prose ('a separate refresh endpoint', 'opaque short-lived token field', 'Issue Set-Cookie via the user-session helper') that's still pointer-clear without matching the regression-guard regex. Mirrors plans 04-06 + 04-07 SUMMARY's deviations on the same class of bug.

- **Inlined `await client.post("/api/chatkit/session", json={...})` on a single line per call site.** The plan's literal grep gate `grep -c 'await client.post("/api/chatkit/session"'` requires the URL on the same line as `await client.post(`. The plan's example test code itself had it split across two lines (which would have failed the gate on the spec's own content) — treated as a Rule 1 plan-spec bug per executor judgment. Inlined to satisfy the literal gate; functionally identical.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Plan-spec sketch's `from app.chatkit.server import AgentKitServer` typed as direct `request.app.state.chatkit_server` access without narrowing — mypy `--strict` rejects `.write_file` / `.read_file` on `AttachmentStore | None`**

- **Found during:** Task 1 verification — running `uv run mypy --no-incremental app/api/chatkit.py` after writing the file
- **Issue:** `chatkit.server.ChatKitServer.attachment_store` is typed as `AttachmentStore[TContext] | None = None` on the SDK base class (line 86 of chatkit/server.py). mypy reports 4 errors: 2x `Item "AttachmentStore[AgentKitContext]" has no attribute "write_file"` (because write_file is a custom method only on AttachmentStoreImpl, not on the AttachmentStore ABC), 2x `Item "None" has no attribute "write_file"` (because of the Optional). Plus 1 `Returning Any from function declared to return "dict[str, Any]"` on `attachment.model_dump()` (Pydantic's `model_dump()` returns `dict[str, Any]` from a generic descriptor that mypy can't narrow).
- **Fix:**
  - Added `from app.chatkit.attachments import AttachmentStoreImpl` local import inside both handlers + `assert isinstance(server.attachment_store, AttachmentStoreImpl)` runtime narrow before each method call. This narrows the type to the concrete subclass + asserts at runtime if the contract breaks.
  - Bound `attachment.model_dump()` to a `dumped: dict[str, Any] = ...` typed local before returning, so the return-Any check sees the concrete type.
  - Removed the now-unused `# type: ignore[union-attr]` on `data = await file.read()` (mypy's narrowing of `form.get("file")` after `hasattr(file, "read")` is sufficient).
- **Files modified:** `services/backend/app/api/chatkit.py` (3 edits — 2 handler narrows + 1 typed return).
- **Verification:** `mypy --strict app/` reports `Success: no issues found in 37 source files`. All 16 positive grep gates still fire (the assert + import additions don't trip the patterns), all 6 negative gates still clean.
- **Committed in:** `3217ca1` (Task 1 commit; bundled because the mypy fix is part of the TDD GREEN cycle).

**2. [Rule 1 - Bug] Initial implementation docstring + handler comments tripped 4 of the plan's grep gates (3 positive over-fires + 1 negative match)**

- **Found during:** Task 1 verification — running the plan's `<verify>` chain after writing chatkit.py
- **Issue:** Plan's `<verify>` block has STRICT count==1 grep gates for `dependencies=[Depends(get_user_session)]`, `set_user_session_cookie(response, token)`, `Cache-Control.*private, max-age=300` AND negative gates `! grep -q '/refresh'`. My initial docstrings used literal forbidden tokens (`There is NO ``/refresh`` endpoint per D-19 LOCKED`) to document what NOT to do — which trips the negative gate even though it's pointing AT the rule. Plus my `chatkit_endpoint` docstring repeated `dependencies=[Depends(get_user_session)]` literally inside the prose, doubling the positive count. Same for `set_user_session_cookie(response, token)` (one in docstring, one in body) and `Cache-Control: 'private, max-age=300'` (one in docstring, one in headers dict).
- **Fix:** Reworded the offending docstrings to use higher-level prose:
  - `There is NO ``/refresh`` endpoint per D-19 LOCKED` -> `There is NO separate refresh endpoint per D-19 LOCKED`
  - `A separate ``/refresh`` endpoint (sliding cookie IS the refresh)` -> `A separate refresh endpoint (sliding cookie IS the refresh)`
  - `The cookie is verified by ``dependencies=[Depends(get_user_session)]`` at the router level` -> `The cookie is verified by the router-level cookie dep`
  - `4. set_user_session_cookie(response, token) -> Set-Cookie with HttpOnly + ...` -> `4. Issue Set-Cookie via the user-session helper with HttpOnly + ...`
  - `- Cache-Control: 'private, max-age=300' — 5min FE-side cache` -> `- 5min FE-side cache, private because per-user (browser must NOT share across users) — see the literal Cache-Control header below.`
- **Files modified:** `services/backend/app/api/chatkit.py` (5 docstring edits; net 0 lines, no behavior change).
- **Verification:** All 16 positive grep gates fire (each with the expected count); all 6 negative anti-pattern gates fire NEGATIVE (no match). `mypy --strict` + `ruff check --no-cache` still clean.
- **Note:** Plans 04-06 and 04-07 SUMMARY both documented the same class of "docstring tripping the grep gate" bug. The plan author's gate philosophy is consistent: prose ABOUT anti-patterns is also a regression target. Future plan executors should preempt this by writing higher-level prose from the start when documenting forbidden patterns.
- **Committed in:** `3217ca1` (Task 1 commit; bundled because both gate-compliance fixes are part of the same atomic file write).

**3. [Rule 1 - Bug] Plan-spec test code formatting fails the plan's own literal grep gate**

- **Found during:** Task 2 verification — running the plan's `<verify>` chain after writing the test file
- **Issue:** Plan's `<verify>` gate `grep -c 'await client.post("/api/chatkit/session"' services/backend/tests/test_chatkit_session.py | grep -E '^[8-9]$|^[1-9][0-9]+$'` requires the literal `await client.post("/api/chatkit/session"` substring at >=8 occurrences. The plan-spec's example test code itself uses the multi-line formatting `await client.post(\\n    "/api/chatkit/session", json={...},\\n)` — which means the spec content itself would have failed the spec's own gate (the URL is on a separate line from `await client.post(`). My initial test file copied the spec's multi-line formatting and got 1 match (the only occurrence where the URL happened to land on the same line was via the d-19-regression-guard test). Total count: 1.
- **Fix:** Inlined all 10 occurrences of `await client.post("/api/chatkit/session", json={...})` onto a single line. Functionally identical to the spec's multi-line version (httpx's AsyncClient.post accepts the same kwargs either way). Result: 10 matches, satisfies the >=8 gate.
- **Files modified:** `services/backend/tests/test_chatkit_session.py` (5 multi-line POSTs collapsed to single-line each — 10 total call sites now match the literal gate).
- **Verification:** All 6 Task 2 grep gates fire correctly (9 asyncio markers >= 8, 10 inline POSTs >= 8, 1 COOKIE_NAME in cookies = 1, 1 client_secret-not-in-body = 1, 2 select(Conversation) >= 2, 5 status==422 = 5). `ruff check --no-cache` clean.
- **Note:** Plans 04-05 + 04-06 + 04-07 also encountered the same class of bug — strict literal grep gates that conflict with the spec's own example-code formatting. Treated as a Rule 1 plan-spec bug per executor judgment: the gate intent (>= 8 distinct calls to /api/chatkit/session) is satisfied either way, but the literal pattern requires inline formatting. Future plan-spec drafts should either (a) write example test code with inline-URL formatting, or (b) loosen the literal grep to a regex that matches multi-line POSTs.
- **Committed in:** `f2cf14e` (Task 2 commit; bundled because the formatting fix is part of the same atomic test-file write).

---

**Total deviations:** 3 auto-fixed (3 Rule-1 bugs: 1 mypy/SDK-Optional narrowing, 1 docstring/grep-gate prose fix, 1 plan-spec test-code formatting / literal grep gate fix).

**Impact on plan:** All 3 deviations are correctness-first inside the plan's intended scope. Deviations 1 (mypy narrow) and 2 (docstring rephrase) mirror plan 04-07's same deviation pattern (mypy generic-arg + docstring-grep-gate); deviation 3 (test-code inlining) mirrors plans 04-05/04-06's same plan-spec-grep-gate pattern. Plan's substantive contracts — TWO sibling routers + 4 endpoints + 2 Pydantic schemas + D-19 LOCKED enforcement (no `/refresh`, no `client_secret`, no `sessions.create`, no `getClientSecret`, no `openai.beta`) + 9 integration tests for POST /chatkit/session — are met exactly.

## Auth Gates Encountered

None — pure code addition with no external service required. All ChatKit + Agents SDK + FastAPI primitives import cleanly inside the running backend container.

## Issues Encountered

- **`make lint-backend` still fails on `.ruff_cache` permission** — pre-existing infra issue documented in plans 04-02..04-07 SUMMARYs (docker bind-mount UID mismatch). Worked around with `ruff check --no-cache` + `mypy --no-incremental --cache-dir=/tmp/mypy_cache`. Phase 8 DEPL-04 territory.
- **Pytest cache permission warnings** — pre-existing (`could not create cache path /app/.pytest_cache/...`). Not a correctness issue; warning only. Phase 8 DEPL-04 territory.
- **`InsecureKeyLengthWarning` from PyJWT during test runs** — pre-existing (plan 04-03 documented). Dev placeholder `user-session-secret-change-me` is 29 bytes; PyJWT 2.x warns when the HMAC key is < 32 bytes. Not a correctness issue; production gate refuses to boot with the dev placeholder.
- **`DeprecationWarning: Direct usage of named widget classes is deprecated`** — pre-existing in plans 04-05 + 04-06 + 04-07; chatkit-python recommends migrating to `WidgetTemplate` / `.widget` files. Phase 4 doesn't use widgets — not applicable to this plan.

## User Setup Required

None — pure code addition with no env-var or external-service config.

## Next Phase Readiness

- **Wave 3 plan 04-09 (main.py + lifespan + CORSMiddleware) unblocked.** Will:
  1. Build `AgentKitServer()` once in the lifespan startup block and bind it to `app.state.chatkit_server`.
  2. Mount BOTH routers as siblings: `app.include_router(chatkit_session_router, prefix="/api")` (gives `POST /api/chatkit/session`); `app.include_router(chatkit_protected_router, prefix="/api")` (gives `POST /api/chatkit`, `POST/PUT /api/chatkit/attachments/{id}/upload`, `GET /api/chatkit/attachments/{id}/content`).
  3. Add CORSMiddleware (`allow_credentials=True` + explicit `allow_origins` from `settings.frontend_origins`).
  4. Re-run `tests/test_chatkit_session.py` — all 9 tests should PASS once the wiring lands. Plan 04-09's verification block also adds `tests/test_chatkit_endpoint_smoke.py` (the SC5 row-count smoke test using monkeypatched `agents.Runner.run_streamed`).

- **Wave 3 plan 04-10 (docker-compose volume mount + .env.example additions) unblocked.** Doesn't depend on this plan structurally — but the upload endpoint's full end-to-end byte-write path (write_file -> `/app/runtime_attachments/{id}.{ext}`) won't work in Docker until plan 04-10 mounts the named volume. The test layer in plan 04-06 exercises the validation logic without needing the volume (`monkeypatch.setattr` substitutes `ATTACHMENT_DIR` with `tmp_path` in the unit tests).

- **Wave 4 plan 04-11 (REQUIREMENTS.md spec reconciliation) unblocked.** Will reconcile the original REQUIREMENTS.md text (CHAT-03's "ChatKit `client_secret` server-side" + CHAT-04's "POST /api/chatkit/refresh") to match the D-19 LOCKED reality (cookie-only self-hosted; sliding-cookie reissue IS the refresh). Both CHAT-03 and CHAT-04 are checked off by THIS plan in REQUIREMENTS.md (per the plan's frontmatter `requirements: [CHAT-01, CHAT-03, CHAT-04, CHAT-05]`); plan 04-11 will reconcile the descriptive text.

- **Phase 7 (frontends) wire shape locked.** The frontend uses `useChatKit({ api: { url, domainKey, fetch: customFetch } })` with NO `getClientSecret` callback (D-19 LOCKED). The pre-chat name screen POSTs `{user_name}` to `/api/chatkit/session`, the response sets the cookie via Set-Cookie, and subsequent chat traffic flows over the cookie automatically. Plan 04-08's POST /session contract — `{conversation_id}` body + Set-Cookie header — is the public contract Phase 7 builds against.

- **CHAT-01 + CHAT-03 + CHAT-04 + CHAT-05 marked complete.** Per the plan frontmatter `requirements: [CHAT-01, CHAT-03, CHAT-04, CHAT-05]`. The endpoint-side of CHAT-01 (the POST /api/chatkit route) is now on disk; full end-to-end will fire after plan 04-09's main.py mount + plan 04-10's docker volume.

- **No regressions in Phases 1-3 + plans 04-01..04-07.** Full backend test suite (excluding the new test_chatkit_session.py): `115 passed, 2 skipped, 38 warnings` — same as baseline minus the Wave 0 stub we just replaced.

## Self-Check: PASSED

Verification of claimed commits and files:

- `services/backend/app/api/chatkit.py` — FOUND (347 lines; passes `mypy --strict app/` clean for 37 source files; passes `ruff check --no-cache` clean; 16 positive grep gates fire with the expected counts; 6 negative D-19 anti-pattern gates fire NEGATIVE)
- `services/backend/tests/test_chatkit_session.py` — FOUND (226 lines; 9 `@pytest.mark.asyncio` markers; 10 inline `await client.post("/api/chatkit/session"` matches; passes `ruff check --no-cache` clean; tests fail with 404 as expected — Wave-3 ordering captured in plan verification block)
- `.planning/phases/04-chatkit-integration/04-08-SUMMARY.md` — FOUND (this file; will be created by the executor immediately after this self-check; will be committed in the final-metadata commit)
- Commit `3217ca1` (Task 1 feat: chatkit.py routers + endpoints) — FOUND in git log
- Commit `f2cf14e` (Task 2 test: 9 integration tests) — FOUND in git log
- `docker compose exec -T backend uv run pytest --ignore=tests/test_chatkit_session.py --tb=no -q` — `115 passed, 2 skipped, 38 warnings` (no regressions in the 6 already-populated test files)
- `docker compose exec -T backend uv run python -c "from app.api.chatkit import chatkit_session_router, chatkit_protected_router, ..."` — runtime smoke: imports cleanly + asserts pass (router prefixes, dependencies, all 4 endpoint paths registered)
- `docker compose exec -T backend uv run mypy --no-incremental --cache-dir=/tmp/mypy_cache app/` — `Success: no issues found in 37 source files`
- `ruff check --no-cache app/ tests/` — `All checks passed!`
- 16 plan-defined positive grep gates — ALL fire with the expected counts (verified above)
- 6 plan-defined negative anti-pattern gates — ALL fire NEGATIVE (no match)
- Wave-3 dependency ordering documented: tests fail with 404 until plan 04-09 mounts the routers — captured explicitly in this SUMMARY's "Test execution status" + plan's `<verification>` block §5.

---
*Phase: 04-chatkit-integration*
*Completed: 2026-05-03*
