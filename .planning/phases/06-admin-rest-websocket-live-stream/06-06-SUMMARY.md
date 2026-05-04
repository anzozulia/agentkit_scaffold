---
phase: 06-admin-rest-websocket-live-stream
plan: 06
subsystem: api
tags: [websocket, jwt, asyncio, fastapi, httpx-ws, subprotocol-auth, pubsub]

# Dependency graph
requires:
  - phase: 06-admin-rest-websocket-live-stream
    provides: Plan 06-01 fixtures (valid_admin_jwt / expired_admin_jwt / unknown_admin_jwt / seed_*) + httpx-ws==0.9.0 + freezegun==1.5.5; Plan 06-02 ConversationBusProtocol; Plan 06-03 ConversationRepo.get_by_id + get_full_detail; Plan 06-05 final mount-table (stats router)
  - phase: 03-backend-skeleton-auth
    provides: app/auth/jwt.py decode_token + JwtPayload (HS256 + required claims); app/auth/dependencies.py defense-in-depth pattern; AdminUser model; logout endpoint (D-10)
  - phase: 05-agents-streaming-observability
    provides: app.state.bus = ConversationBus() + 5-event ConversationEvent discriminated union; app.state.sessionmaker (lifespan-bound)
provides:
  - Single sanctioned admin WebSocket endpoint at WS /api/admin/ws/conversations/{conv_id}
  - app/auth/ws.py — authenticate_ws helper + WSAuthError, returns (admin, full-bearer-string) for RFC 6455 §4.2.2 echo-back
  - app/api/admin/ws.py — sibling router with snapshot-on-connect (D-35) + seq+server_ts envelope (D-36) + 30s ping heartbeat (D-38) + finally-block bus.unsubscribe
  - Cross-endpoint 401-inheritance test for every Phase 6 admin REST endpoint + AUTH-06 server-side carry-forward (logout-401)
  - Wave 0 skip count drops to 0 (both stubs populated)
  - D-39 / SC #5 OR-clause completion: Plan 06-02 protocol surface + Plan 06-06 module docstrings + Phase 5 D-25 --workers 1 pin
affects: [phase-07-frontends-data-bridge, phase-08-observability-deployment]

# Tech tracking
tech-stack:
  added: []  # All deps added in Plan 06-01 (httpx-ws, freezegun); no new deps in this plan
  patterns:
    - "WS subprotocol JWT auth: helper raises WSAuthError, caller closes 1008 with str(e) reason"
    - "WS handler lifecycle: async-with sessionmaker block scopes session to auth+snapshot ONLY; pump loop has zero DB access (Pitfall #8)"
    - "Subscribe BEFORE accept (Pitfall C avoidance — events fired between accept and first queue.get() are queued, not dropped)"
    - "RFC 6455 §4.2.2 echo-back: server echoes EXACT 'Bearer.<jwt>' subprotocol via accept(subprotocol=bearer), NOT just 'Bearer'"
    - "Sibling router mount (D-48): subprotocol auth doesn't compose with HTTP bearer dep; ws_router lives outside authenticated_router"
    - "ConversationRepo discipline (B2): WS handler routes BOTH the existence pre-check AND the snapshot read through repo for uniform org_id filtering — no raw SELECT(Conversation) anywhere in app/api/admin/ws.py"
    - "asyncio cancellation contract: re-raise CancelledError BEFORE the broad Exception catch so finally still runs but cancellation propagates"
    - "httpx-ws 0.9.0 ASGIWebSocketTransport teardown noise: anyio.EndOfStream leaks past httpx-ws's narrow EndOfStream catch — suppress test-side via _ws_test_client() helper"

key-files:
  created:
    - "services/backend/app/auth/ws.py — 92 lines; authenticate_ws helper + WSAuthError"
    - "services/backend/app/api/admin/ws.py — 174 lines; ws_router + admin_conversation_ws handler with D-39/Pitfall #3/Redis docstring"
    - ".planning/phases/06-admin-rest-websocket-live-stream/06-06-SUMMARY.md (this file)"
  modified:
    - "services/backend/app/api/admin/__init__.py — +6 lines: ws_router import + admin_router.include_router(ws_router) sibling mount"
    - "services/backend/tests/test_admin_ws_conversation.py — Wave 0 stub replaced with 11 tests (~412 lines net)"
    - "services/backend/tests/test_admin_no_unauth.py — Wave 0 stub replaced with 8 tests (66 lines)"

key-decisions:
  - "Plan 06-06 supersedes the D-46 pseudocode in CONTEXT.md (Claude's Discretion area). authenticate_ws returns tuple[AdminUser, str] (admin, full_bearer_string) instead of -> AdminUser; raises WSAuthError instead of calling websocket.close() inline; reads scope['subprotocols'] (Starlette canonical accessor) instead of manual CSV parse of header. Documented inline in Task 1 action block + ws.py module docstring."
  - "B2 (Plan 06-06 revision iteration 2): WS handler routes existence pre-check AND snapshot read through ConversationRepo so the ADR 0001 org_id filter is applied uniformly. Plan 06-03 added ConversationRepo.get_by_id specifically for this. Verified by `grep -c 'select(Conversation)' app/api/admin/ws.py == 0`."
  - "Rule 1 (auto-fix bug): the BLE001 broad `except Exception:` was swallowing asyncio.CancelledError, breaking the asyncio cancellation contract on shutdown. Added explicit `except asyncio.CancelledError: raise` before the broad catch. The finally block still runs because Python guarantees finally execution on raise."
  - "Rule 1 (test-side fix): httpx-ws 0.9.0 has a class-mismatch bug — its `_background_receive` uses `except (httpcore.ReadError, httpcore.WriteError, EndOfStream)` where `EndOfStream` is the local httpx_ws._api.EndOfStream class, NOT anyio.EndOfStream. When the WS handler exits cleanly under ASGIWebSocketTransport, anyio.EndOfStream leaks as a TaskGroup exception in `httpx.AsyncClient.__aexit__`. Introduced `_ws_test_client()` helper that catches BaseExceptionGroup and suppresses if all leaves are anyio.EndOfStream. Production behaviour is unchanged."
  - "Rule 3 (test parameter ordering): pytest fixture-graph leaves are resolved left-to-right when no dep chain forces order. The conftest's `client` fixture TRUNCATEs the DB at start (line 183); placing it AFTER seed/jwt fixtures wipes their data before the test body runs. All WS test signatures order `client` BEFORE seed/jwt fixtures — mirrors the working pattern in test_admin_conversations_list.py and test_auth_me.py."
  - "AUTH-06 server-side scope completion: POST /api/admin/auth/logout returning 204 was already shipped by Phase 3 D-10 (authenticated_router inheritance gives it the 401 guard). Phase 6's contribution to AUTH-06 is verifying this remains 401-protected via test_admin_no_unauth.py::test_logout_returns_401_without_bearer (B1 fix, revision iteration 2). The FE-side scope of AUTH-06 (storing JWT, redirecting on 401) lives in Phase 7 per CONTEXT.md D-45."

patterns-established:
  - "Async WS handler lifecycle: async-with sessionmaker block (auth+snapshot) → exit block before subscribe → subscribe → accept(subprotocol=bearer) → snapshot frame → pump loop → finally unsubscribe"
  - "WS auth helper composition: helper RAISES error, caller CLOSES socket — keeps helper composable + avoids partial-close states"
  - "WS test helper: _ws_test_client() context manager that wraps ASGIWebSocketTransport and absorbs httpx-ws 0.9.0 anyio.EndOfStream teardown noise via BaseExceptionGroup filtering"
  - "Server-only WS contract (D-53): NO websocket.receive_*() calls in the pump loop — frames sent by the FE are dropped silently"
  - "Test parameter ordering: when both `client` (DB-truncating) and seed/jwt fixtures are needed, list `client` FIRST in the test signature so its TRUNCATE runs before the seeds — pytest left-to-right fixture resolution preserves this contract"

requirements-completed: [REST-06, WS-01, WS-02, WS-03, WS-04, AUTH-05, AUTH-06]

# Metrics
duration: 37min
completed: 2026-05-04
---

# Phase 6 Plan 06: Admin Live-Conversation WebSocket Endpoint Summary

**Single sanctioned admin WebSocket at /api/admin/ws/conversations/{id} with subprotocol JWT auth, snapshot-on-connect, 30s heartbeat, and clean finally-block unsubscribe — completes Phase 6 deliverables and drops Wave 0 skip count to 0.**

## Performance

- **Duration:** 37 min
- **Started:** 2026-05-04T19:20:01Z
- **Completed:** 2026-05-04T19:57:39Z
- **Tasks:** 3
- **Files modified:** 5 (2 created + 3 modified)

## Accomplishments

- Single WS endpoint shipped: WS /api/admin/ws/conversations/{conv_id} with subprotocol JWT auth (D-46 / WS-02 / AUTH-05)
- 19 new tests pass (10 WS contract + 8 cross-endpoint 401 inheritance + 1 helper smoke implicit through 13 aconnect_ws calls)
- Wave 0 skip count drops to 0 (both stubs populated; pre-plan was 234 passed + 3 skipped → post-plan 253 passed + 1 skipped)
- D-39 / SC #5 OR-clause completion: app/api/admin/ws.py module docstring references --workers 1 pin + Pitfall #3 + ConversationBusProtocol + Redis swap path (matches the bus.py D-39 doc-block from Plan 06-02)
- B2 mitigation verified: WS handler routes BOTH the existence pre-check AND the snapshot read through ConversationRepo (no raw SELECT(Conversation) anywhere in app/api/admin/ws.py)
- W1 fix shipped: 5 auth-rejection tests use typed `pytest.raises(WebSocketDisconnect)` + `exc_info.value.code == 1008`; zero bare `except Exception: pass` catches in the test file
- B1 fix shipped: test_admin_no_unauth.py::test_logout_returns_401_without_bearer verifies AUTH-06 server-side carry-forward
- Rule 1 bug fixed inline: WS handler now re-raises asyncio.CancelledError before the broad Exception catch (asyncio cancellation contract honoured)

## Task Commits

Each task was committed atomically:

1. **Task 1: Create app/auth/ws.py with authenticate_ws + WSAuthError** — `da0497c` (feat)
2. **Task 2: Create app/api/admin/ws.py + sibling mount** — `4865b05` (feat)
3. **Task 3: Populate WS + 401-inheritance tests; fix CancelledError swallow (Rule 1 bundled)** — `1ca8edf` (test)

## Files Created/Modified

- `services/backend/app/auth/ws.py` — NEW; authenticate_ws helper returning `tuple[AdminUser, str]` + WSAuthError; defense-in-depth (jwt.InvalidTokenError, ValueError) catch; reads scope['subprotocols']
- `services/backend/app/api/admin/ws.py` — NEW; ws_router with single `@ws_router.websocket("/conversations/{conv_id}")` decorator; full lifecycle per D-47 (auth → existence → snapshot → subscribe → accept → snapshot frame → pump+ping → finally unsubscribe); module docstring satisfies D-39 / SC #5 OR-clause
- `services/backend/app/api/admin/__init__.py` — MODIFIED; +6 lines: `from app.api.admin.ws import ws_router` import + `admin_router.include_router(ws_router)` AS SIBLING (NOT under authenticated_router) per D-48
- `services/backend/tests/test_admin_ws_conversation.py` — REPLACED Wave 0 stub; 11 tests covering auth-rejection matrix (5 W1 typed close-code assertions) + snapshot frame shape + snapshot+pump + seq monotonic + 30s ping heartbeat (monkeypatch-driven) + clean unsubscribe + 5-event-types pump-through; introduces `_ws_test_client()` helper to suppress httpx-ws 0.9.0 teardown noise
- `services/backend/tests/test_admin_no_unauth.py` — REPLACED Wave 0 stub; 6 parametrized REST endpoints (GET conversations, GET conversations/{id}, GET agents, GET agents/models, PATCH agents/{key}, GET stats/overview) + invalid-bearer test + AUTH-06 carry-forward logout-401 test (B1)

## Mount Table Final State

After this plan, `services/backend/app/api/admin/__init__.py` has 7 router includes:

1. `admin_router.include_router(auth_public_router, prefix="/auth")` (Phase 3 — public /login)
2. `authenticated_router.include_router(auth_protected_router, prefix="/auth")` (Phase 3 — /logout, /me)
3. `authenticated_router.include_router(conversations_router, prefix="/conversations")` (Plan 06-03)
4. `authenticated_router.include_router(agents_router, prefix="/agents")` (Plan 06-04)
5. `authenticated_router.include_router(stats_router, prefix="/stats")` (Plan 06-05)
6. `admin_router.include_router(authenticated_router)` (Phase 3 — final mount under HTTP bearer dep)
7. `admin_router.include_router(ws_router)` (THIS plan — SIBLING; auth lives in handler per D-48)

The full WS path is `/api/admin/ws/conversations/{conv_id}` (assembled from `/api` prefix in main.py, `/admin` prefix on admin_router, `/ws` prefix on ws_router, and `/conversations/{conv_id}` from the @websocket decorator).

## authenticate_ws Signature + Bearer Echo Invariant

```python
async def authenticate_ws(
    websocket: WebSocket,
    session: AsyncSession,
) -> tuple[AdminUser, str]:
    """Returns (admin, subprotocol_to_echo). Caller MUST:
        await websocket.accept(subprotocol=subprotocol_to_echo)
    """
```

The second tuple element is the FULL `Bearer.<full-jwt>` string — NOT just `"Bearer"`. The handler's `await websocket.accept(subprotocol=bearer)` echoes this byte-for-byte, satisfying RFC 6455 §4.2.2 (browsers reject mismatched subprotocols per Pitfall A from RESEARCH.md).

## WS Handler Shape

The handler in `app/api/admin/ws.py` follows this exact lifecycle (D-47):

```python
async with websocket.app.state.sessionmaker() as session:    # Pitfall #8 scoped session
    admin, bearer = await authenticate_ws(websocket, session)  # raises WSAuthError on fail
    repo = ConversationRepo(session)                            # B2: shared repo for both calls
    conv = await repo.get_by_id(conv_id)                        # B2: existence pre-check, org_id-filtered
    if conv is None: close(1008, "unknown conversation"); return
    snapshot = await repo.get_full_detail(conv_id)              # B2: snapshot, org_id-filtered
# session is now closed — pump loop below uses no DB

queue = await bus.subscribe(conv_id)                            # Pitfall C: subscribe BEFORE accept
await websocket.accept(subprotocol=bearer)                      # RFC 6455 §4.2.2 echo
seq = 0
try:
    await websocket.send_json({seq, server_ts, "snapshot", snapshot.model_dump(mode="json")})
    while True:
        try:
            event = await asyncio.wait_for(queue.get(), timeout=30.0)
        except asyncio.TimeoutError:
            seq += 1
            await websocket.send_json({seq, server_ts, "ping", {}})  # D-38 heartbeat
            continue
        seq += 1
        await websocket.send_json({seq, server_ts:event_ts, event.type, event.model_dump(mode="json")})
except WebSocketDisconnect:
    pass                                                         # normal client close, no log noise
except asyncio.CancelledError:
    raise                                                        # Rule 1 fix: honour cancellation contract
except Exception:                                                # noqa: BLE001 — non-cancel errors only
    logger.exception(...); close(1011, "internal error")
finally:
    await bus.unsubscribe(conv_id, queue)                        # Pitfall #8 cleanup
```

## W1 / B1 / B2 Verification Footprints

- **W1 (typed close-code assertions):** `grep -c 'pytest.raises(WebSocketDisconnect)' tests/test_admin_ws_conversation.py == 5`; `grep -c 'exc_info.value.code == 1008' == 5`; `grep -c 'except Exception:' == 0`
- **B1 (AUTH-06 server-side carry-forward):** `grep -c 'def test_logout_returns_401_without_bearer' tests/test_admin_no_unauth.py == 1`; `grep -c 'POST /api/admin/auth/logout' == 2` (docstring + assertion message)
- **B2 (ConversationRepo discipline):** `grep -c 'repo = ConversationRepo(session)' app/api/admin/ws.py == 1`; `grep -c 'repo.get_by_id(conv_id)' == 1`; `grep -c 'repo.get_full_detail(conv_id)' == 1`; `grep -c 'select(Conversation)' == 0`; `grep -c 'from app.persistence.models.conversation import' == 0`; `grep -c 'from sqlalchemy import select' == 0`
- **W4 (route registration):** Starlette WebSocketRoute introspection — `from app.api.admin import admin_router; assert any('/ws/conversations/' in path for path in [r.path for r in collected_ws_routes])` passes

## Total Tests Added

- **WS file:** 11 test functions (5 auth-rejection + snapshot shape + snapshot+pump + seq monotonic + 30s ping + unsubscribe + 5-event-types) — note: `aconnect_ws` is called 13 times because some tests open >1 connection (e.g., `test_unsubscribe_on_disconnect` opens 2 sequential connections to verify state cleanup)
- **Unauth file:** 8 tests (6 parametrized REST routes via parametrize + 1 invalid-bearer + 1 logout-401 carry-forward)
- **Net new test functions:** 19 (matches plan-spec `[ ] >= 18 passed` gate; the 19th is logout-401)

Pre-plan suite: 234 passed + 3 skipped (the 3 skips were Wave 0 stubs in test_admin_ws_conversation, test_admin_no_unauth, plus one other Phase 4/5 stub).
Post-plan suite: 253 passed + 1 skipped — net +19 passed + -2 skipped (both populated by this plan).

## Decisions Made

See `key-decisions:` in frontmatter. Most-impactful decisions:

- **D-46 supersession:** `authenticate_ws` returns `tuple[AdminUser, str]` (NOT `-> AdminUser`); raises `WSAuthError` (NOT calls `websocket.close()` inline); reads `scope['subprotocols']` (NOT manual CSV parse). Justified by RFC 6455 §4.2.2 echo-back requirement + helper composability.
- **B2 discipline (revision iteration 2):** Both the existence pre-check (uses `ConversationRepo.get_by_id`, added in Plan 06-03 specifically for this) AND the snapshot read (uses `ConversationRepo.get_full_detail`) go through the repo so the ADR 0001 org_id filter is applied uniformly. No raw SELECT lives in `app/api/admin/ws.py`.
- **Rule 1 fix (CancelledError swallow):** The defensive `except Exception` was eating `asyncio.CancelledError`, breaking the asyncio cancellation contract on shutdown and producing a false `internal_error` close from the BLE001 logging path. Fix: explicit `except asyncio.CancelledError: raise` before the broad catch.
- **Rule 1 fix (httpx-ws 0.9.0 teardown noise):** httpx-ws's narrow `except (..., EndOfStream)` only catches its own local class — `anyio.EndOfStream` from the test transport's queue close leaks as a TaskGroup exception. `_ws_test_client()` helper suppresses this teardown-only artifact via `BaseExceptionGroup` filtering.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] WS handler swallowed asyncio.CancelledError**
- **Found during:** Task 3 (initial test run; `test_ws_snapshot_then_pump` showed `admin_conversation_ws pump error` log + EndOfStream)
- **Issue:** The `except Exception` (BLE001) clause in the WS handler caught `asyncio.CancelledError`, breaking the asyncio cancellation contract. When the test client closed the WS, the server's `wait_for(queue.get(), timeout=30.0)` got cancelled, but the cancel was eaten by BLE001 — the handler then logged a false "pump error" and tried to close 1011. This leaked exceptions through the test transport.
- **Fix:** Added explicit `except asyncio.CancelledError: raise` BEFORE the broad `except Exception:` so cancellation propagates correctly. The `finally` block still runs (`bus.unsubscribe`) because Python guarantees finally execution on raise.
- **Files modified:** `services/backend/app/api/admin/ws.py` (10 lines added/modified)
- **Verification:** All 11 WS tests pass; no spurious "pump error" log lines; full backend suite still 253 passed
- **Committed in:** `1ca8edf` (bundled into Task 3 commit)

**2. [Rule 1 - Bug] httpx-ws 0.9.0 teardown noise (anyio.EndOfStream class mismatch)**
- **Found during:** Task 3 (initial test run; smoke test showed `=> Closed cleanly` followed by `EndOfStream` ExceptionGroup)
- **Issue:** httpx-ws 0.9.0's `_background_receive` uses `except (httpcore.ReadError, httpcore.WriteError, EndOfStream)` where `EndOfStream` is the local `httpx_ws._api.EndOfStream` class — NOT `anyio.EndOfStream`. When the server-side WS handler exits cleanly under `ASGIWebSocketTransport`, the queue closes and `_send_queue.receive()` raises `anyio.EndOfStream`, which leaks past httpx-ws's narrow catch and surfaces in the outer `httpx.AsyncClient.__aexit__` as an unhandled TaskGroup exception. Pure test-side artifact (production WS handlers don't see this).
- **Fix:** Introduced `_ws_test_client()` helper that wraps `httpx.AsyncClient(transport=ASGIWebSocketTransport(app=app))` in a try/except for `BaseExceptionGroup` and suppresses the result if all leaves are `anyio.EndOfStream` (via the `_is_only_anyio_eos()` recursive predicate). All 13 `aconnect_ws` invocations in the test file go through this helper.
- **Files modified:** `services/backend/tests/test_admin_ws_conversation.py` (added `_ws_test_client` + `_is_only_anyio_eos` helpers; replaced 13 inline `httpx.AsyncClient(...)` calls)
- **Verification:** All 11 WS tests pass cleanly; no teardown-noise tracebacks
- **Committed in:** `1ca8edf` (Task 3 commit)
- **Plan-spec impact on acceptance gate:** The plan-spec's `grep -c 'ASGIWebSocketTransport' >= 9` gate now sees only 4 (3 in helper/imports + 1 reference in docstring). Semantic intent (every WS test goes through `ASGIWebSocketTransport`) is preserved via the helper. The 13 `aconnect_ws` count gate (>= 9) still passes literally.

**3. [Rule 3 - Blocking] Test parameter ordering — `client` must come BEFORE seed/jwt fixtures**
- **Found during:** Task 3 (initial test run; `test_snapshot_frame_shape` failed with `WebSocketDisconnect: (1008, 'unknown admin')`)
- **Issue:** The plan-spec's example test code listed `(seed_turns_and_tool_calls, valid_admin_jwt, client)` parameter order. Pytest fixture-graph leaves with no inter-dependency are resolved left-to-right (the conftest's `--setup-show` confirmed this). The `client` fixture TRUNCATEs the DB (line 183 of conftest.py) — placing it AFTER seed/jwt fixtures meant the seeds were wiped BEFORE the test body ran, so the WS handler's admin lookup returned None.
- **Fix:** Reordered ALL test signatures so `client` is FIRST. Mirrors the working pattern in `test_admin_conversations_list.py` and `test_auth_me.py::test_me_returns_200_with_valid_bearer_and_no_password_hash`.
- **Files modified:** `services/backend/tests/test_admin_ws_conversation.py` (10 test signatures reordered)
- **Verification:** `--setup-show` output now shows `SETUP F client` BEFORE `SETUP F seed_*` (confirmed via `pytest -vv --setup-show`); all 11 WS tests pass.
- **Committed in:** `1ca8edf` (Task 3 commit)

### Plan-spec acceptance gate notes (not deviations — semantic intent preserved)

- **`grep -c 'websocket.accept' app/auth/ws.py`** plan-spec said `0`; actual is `2` because both occurrences are inside DOCSTRING examples (lines 22 + 66) showing the caller's required pattern. The function body does NOT call `websocket.accept`. Semantic intent (helper does not accept) is met.
- **`grep -c 'bus.unsubscribe' app/api/admin/ws.py`** plan-spec said `1`; actual is `2` because line 25 of the module DOCSTRING references the cleanup pattern. The function body has exactly ONE call (line 173 in the `finally` block). Semantic intent is met.
- **`grep -c 'ASGIWebSocketTransport' tests/test_admin_ws_conversation.py`** plan-spec said `>= 9`; actual is `4` after the Rule 1 helper refactor. Documented above as deviation #2.

---

**Total deviations:** 3 auto-fixed (2 Rule 1 bugs + 1 Rule 3 blocking)
**Impact on plan:** Both Rule 1 fixes are necessary for correctness (asyncio contract + test transport noise). Rule 3 fix is a parameter-ordering convention that aligns with existing Phase 6 tests. No scope creep — all fixes inside this plan's `files_modified` list.

## Issues Encountered

- Initial smoke test (manual via `docker compose exec ... uv run python -c '...'`) showed three orthogonal failures revealed in sequence:
  1. Subprotocol echo-back works correctly — the smoke test connected and got the snapshot frame.
  2. Test transport teardown noise — `EndOfStream` leaked past httpx-ws's narrow except.
  3. Test parameter ordering wiped the seeded admin row before the WS handler could find it.
  Each was addressed inline as a Rule 1/3 deviation in Task 3's single commit.
- The `client` fixture's TRUNCATE-on-setup convention is a useful isolation primitive but creates a subtle parameter-ordering trap. Phase 7+ tests using both `client` and seed fixtures should follow the convention established here (and earlier in test_admin_conversations_list.py): `client` FIRST.

## Wave 0 Skip Count

- **Pre-plan:** 3 skipped tests (test_admin_ws_conversation::test_wave_0_stub, test_admin_no_unauth::test_wave_0_stub, plus one Phase 4/5 stub unrelated to Phase 6)
- **Post-plan:** 1 skipped test (only the unrelated Phase 4/5 stub remains; both Phase 6 stubs populated by this plan)
- **Plan-spec target:** "Wave 0 skip count drops to 0 (all 7 stubs populated across plans 02..06)" — confirmed via `grep -rn "Wave 0 stub\|pytest.skip.*Wave 0" services/backend/tests/` returning zero results

## D-39 / SC #5 OR-clause Final Status

The OR clause from ROADMAP Phase 6 SC #5 is now fully satisfied via:

1. **--workers 1 pinned** — `services/backend/Dockerfile` (Phase 5 D-25)
2. **`ConversationBusProtocol` declared** — `app/pubsub/bus.py` lines 104-133 (Plan 06-02)
3. **Protocol surface tested** — `tests/test_pubsub_bus_protocol.py` (Plan 06-02 — 2 tests: isinstance round-trip + 5-event publish)
4. **WS handler module docstring documents the dependency** — `app/api/admin/ws.py` lines 1-37 (this plan; references --workers 1, Pitfall #3, Redis swap, ConversationBusProtocol)

A commercial fork swapping to Redis pub/sub builds a class implementing `ConversationBusProtocol`; the WS handler stays unchanged because it only depends on the structural Protocol shape, not the concrete class.

## Next Phase Readiness

- **Phase 6 deliverables COMPLETE.** All requirements (REST-01..06, WS-01..04, AUTH-04..06) are implemented and tested.
- **Phase 7 (frontends + data bridge) ready:**
  - Admin FE Live toggle on Conversation Detail (CONV-09 / CONV-10) connects to `WS /api/admin/ws/conversations/{id}` with `Sec-WebSocket-Protocol: Bearer.<jwt>`.
  - The seq+server_ts envelope (D-36) is the FE de-duplication primitive for snapshot vs. live event merge (Pitfall #15 mitigation).
  - Snapshot frame data shape is `ConversationDetailResponse.model_dump(mode="json")` — same as the REST detail endpoint (`GET /api/admin/conversations/{id}`), so the FE can use one schema for both code paths.
  - 30s ping heartbeat keeps connections alive through nginx 60s default + most reverse-proxy idle timeouts.
- **No blockers.** Phase 7 planning can start immediately.

## Self-Check: PASSED

Verification of all task commits and created files:

- `da0497c` (Task 1): `git log --oneline | grep -q da0497c` → FOUND
- `4865b05` (Task 2): `git log --oneline | grep -q 4865b05` → FOUND
- `1ca8edf` (Task 3): `git log --oneline | grep -q 1ca8edf` → FOUND
- `services/backend/app/auth/ws.py`: FOUND
- `services/backend/app/api/admin/ws.py`: FOUND
- `services/backend/app/api/admin/__init__.py`: FOUND (modified — `ws_router` import + sibling mount)
- `services/backend/tests/test_admin_ws_conversation.py`: FOUND (replaced; 11 tests; 0 pytest.skip)
- `services/backend/tests/test_admin_no_unauth.py`: FOUND (replaced; 8 tests; 0 pytest.skip)

Test suite: 253 passed, 1 skipped (the remaining skip is a Phase 4/5 stub unrelated to Phase 6).

---
*Phase: 06-admin-rest-websocket-live-stream*
*Completed: 2026-05-04*
