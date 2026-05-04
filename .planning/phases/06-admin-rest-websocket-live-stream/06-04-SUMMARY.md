---
phase: 06-admin-rest-websocket-live-stream
plan: 04
subsystem: api
tags: [fastapi, sqlalchemy, pydantic, agents, rest, validation, org-id, in-place-extension]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: authenticated_router pattern + AdminDep + get_current_admin (D-10)
  - phase: 05-multi-agent-ai-core
    provides: AgentRepo (D-17 single-SELECT) + AgentConfig ORM + app.state.available_models lifespan binding (D-14)
  - phase: 06-admin-rest-websocket-live-stream/plan 01
    provides: AgentConfigResponse / AgentConfigUpdateRequest (extra='forbid') / AvailableModelsResponse Pydantic schemas + valid_admin_jwt fixture
  - phase: 06-admin-rest-websocket-live-stream/plan 03
    provides: conversations_router mount precedent (authenticated_router.include_router idiom)
provides:
  - "AgentRepo extended in-place: +list_all() / +get_by_key(key) / +update_by_key(key, *, model, instructions, admin_id) — researcher D-49 (avoid Phase 5 churn)"
  - "GET /api/admin/agents endpoint (REST-03, D-43; not paginated; derived role from _ROLE_BY_KEY)"
  - "GET /api/admin/agents/models endpoint (REST-04 sibling, D-44; passthrough of app.state.available_models)"
  - "PATCH /api/admin/agents/{key} endpoint (REST-04, D-42; handler-side validation against app.state.available_models per RESEARCH §Q3)"
  - "Mount table extended: authenticated_router.include_router(agents_router, prefix='/agents') after conversations_router"
  - "11 new tests in tests/test_admin_agents.py — Wave 0 stub removed; full suite goes 213+5 → 224+4"
affects:
  - "phase 06-05 stats overview — appends stats_router after agents_router in same authenticated_router"
  - "phase 06-06 WS conversation stream — sibling-mounted ws_router (subprotocol auth)"
  - "phase 07 admin frontend Agents page (AGNT-01..AGNT-05) — consumes all 3 endpoints; renders 422 detail.loc/msg/type field-level errors"

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "In-place repo extension over file relocation (D-49): preserves Phase 5 surface; new methods coexist on AgentRepo with shared `_db` + org_id discipline. Only add to `app/persistence/repos/` when the repo is genuinely net-new (per Plan 06-03 ConversationRepo)."
    - "Handler-side validation against app.state for context-dependent checks (RESEARCH §Q3): Pydantic field_validators cannot read request.app.state cleanly, so validation that depends on runtime app state (available_models membership) lives in the handler with structured 422 detail [{loc, msg, type}]."
    - "Module-level _ROLE_BY_KEY mapping with .get(key, fallback) for derived response fields: locked by Phase 5 D-22 seed keys; degrades gracefully when a fork seeds extra keys (returns row.display_name as fallback)."

key-files:
  created:
    - "services/backend/app/api/admin/agents.py — admin agents handler module (149 lines); 3 routes + 1 helper (_to_response) + 1 module mapping (_ROLE_BY_KEY)"
  modified:
    - "services/backend/app/agents/repo.py — appended 3 admin-facing methods to AgentRepo (list_all / get_by_key / update_by_key); preserves Phase 5 get_all_by_key verbatim; +57 lines"
    - "services/backend/app/api/admin/__init__.py — added `from app.api.admin.agents import router as agents_router` import + appended `authenticated_router.include_router(agents_router, prefix='/agents')` after conversations_router (2 lines)"
    - "services/backend/tests/test_admin_agents.py — replaced Wave 0 stub with 11-test integration matrix; -5 lines stub, +244 lines tests"

key-decisions:
  - "In-place AgentRepo extension over relocation: researcher D-49 recommended keeping `app/agents/repo.py` and APPENDING new methods rather than moving the file under `app/persistence/repos/`. This avoids Phase 5 churn (no import sweep through agent_factory + AgentKitContext + chatkit_session_router) and keeps the agent-config repo logic centred where the Phase 5 seed + factory already live. Plan 06-03 took the opposite stance for ConversationRepo because there was no Phase 5 file to preserve — that was a net-new repo."
  - "Handler-side validation per RESEARCH §Open Questions Q3: Pydantic field_validators cannot read `request.app.state.available_models` cleanly (the validator scope doesn't include the request). Putting the membership check in the handler keeps validation co-located with the data lookup while still emitting the structured 422 detail Phase 7 expects (loc=['body','model'], msg='model not in available_models', type='value_error.model_not_available')."
  - "No commit inside repo update_by_key: relies on Phase 3 D-14 SessionDep async-gen finalizer which commits on handler return + rolls back on exception. Mirrors Phase 5 PersistRunHooks discipline; keeps the repo composable with future bulk-update use-cases."
  - "_ROLE_BY_KEY module-level mapping (NOT a DB column): D-43 derives role server-side from the 4 Phase 5 D-22 seed keys; AGNT-01 frontend column reads `row.role` directly without re-mapping. Fallback `_ROLE_BY_KEY.get(key, row.display_name)` degrades gracefully if a commercial fork seeds additional agents."
  - "PATCH validates instructions non-empty (whitespace check) in handler: the Pydantic schema accepts `str | None` so empty strings are syntactically valid. Adding a non-empty check at the handler keeps the 422 surface uniform with the model validation (same `[{loc, msg, type}]` shape) and matches the FE's intent that an admin saving '' is a UX error."

requirements-completed: [REST-03, REST-04]

# Metrics
duration: 6min
completed: 2026-05-04
---

# Phase 6 Plan 4: Agents REST Endpoints + AgentRepo Extension Summary

**Three new admin REST endpoints (`GET /agents`, `GET /agents/models`, `PATCH /agents/{key}`) wired against an in-place AgentRepo extension (3 new methods preserving Phase 5's `get_all_by_key`), with handler-side validation against `app.state.available_models` and an 11-test matrix that replaces the Wave 0 stub.**

## Performance

- **Duration:** ~6 min (3 tasks; 3 atomic commits)
- **Started:** 2026-05-04T18:50:57Z
- **Completed:** 2026-05-04T18:57:27Z
- **Tasks:** 3
- **Files modified:** 4 (1 created + 3 modified)
- **Lines added:** ~360 (149 handler + 57 repo extension + 244 test - 5 stub - removed)

## Accomplishments

- AgentRepo extended in place per researcher D-49: `list_all()` (graceful empty list when unseeded; ORDER BY key for D-43 stable order), `get_by_key(key)` (single-row fetch; org_id-filtered), `update_by_key(key, *, model, instructions, admin_id)` (partial update; sets `updated_at = now(UTC)` + `updated_by_admin_id`; returns `None` on key miss). All 3 new methods preserve the Phase 5 `_db` + `org_id == SINGLE_TENANT_ORG_ID` filter discipline.
- New `app/api/admin/agents.py` handler module shipping 3 routes under `agents_router`:
  - `GET /api/admin/agents` returns `list[AgentConfigResponse]` (NOT paginated — 4 rows max; D-43)
  - `GET /api/admin/agents/models` returns `AvailableModelsResponse` (passthrough of `request.app.state.available_models`; D-44)
  - `PATCH /api/admin/agents/{key}` validates body server-side (handler-side per RESEARCH §Q3) and writes to the row; returns the full updated `AgentConfigResponse`
- Mount table extended: `authenticated_router.include_router(agents_router, prefix='/agents')` appended AFTER conversations_router (Plan 06-03 ordering); inherits Phase 3 D-10 `Depends(get_current_admin)` 401 guard for free.
- 11 new tests in `tests/test_admin_agents.py` covering REST-03 + REST-04 contract: list (4 rows / empty / role-derived), models (passthrough), PATCH happy-path (writes + returns full row + audit fields), PATCH validation matrix (unknown model → 422 with structured detail; empty body → 422 missing_update_field; extra fields → 422 from `extra='forbid'`; whitespace-only instructions → 422; unknown key → 404). Wave 0 stub removed.
- Live runtime check: `curl http://localhost:8000/api/admin/agents{,'/models'}` returns 401 without bearer token — Phase 3 D-10 inheritance confirmed end-to-end.

## Task Commits

Each task was committed atomically (sequential mode, no worktree):

1. **Task 1: Extend AgentRepo with list_all/get_by_key/update_by_key** — `661cee7` (feat)
2. **Task 2: Add admin agents endpoints (REST-03 + REST-04)** — `b312eb9` (feat)
3. **Task 3: Populate /api/admin/agents test matrix (11 tests)** — `8dc7e68` (test)

_(Final metadata commit captures STATE.md, ROADMAP.md, REQUIREMENTS.md, and this SUMMARY.md.)_

## Files Created/Modified

### Created (1 file)

- `services/backend/app/api/admin/agents.py` — admin agents handler module (149 lines):
  - 3 routes: `list_agents`, `list_available_models`, `patch_agent`
  - 1 helper: `_to_response(row: AgentConfig) -> AgentConfigResponse` (maps ORM row + derives role)
  - 1 module mapping: `_ROLE_BY_KEY: dict[str, str]` (Phase 5 D-22 seed keys → display labels)

### Modified (3 files)

- `services/backend/app/agents/repo.py` — appended 3 admin-facing methods to AgentRepo (preserves Phase 5 `get_all_by_key` verbatim); +57 lines net (107 total). New imports: `import uuid` and `from datetime import UTC, datetime`.
- `services/backend/app/api/admin/__init__.py` — added `from app.api.admin.agents import router as agents_router` import (alphabetical with existing) + appended `authenticated_router.include_router(agents_router, prefix='/agents')` AFTER conversations_router (2 lines net).
- `services/backend/tests/test_admin_agents.py` — replaced Wave 0 stub with 11-test integration matrix; -5 stub lines, +244 test lines (251 total).

## AgentRepo Public Method Signatures (after Plan 06-04)

```python
class AgentRepo:
    def __init__(self, db: AsyncSession) -> None: ...

    # Phase 5 D-17 — preserved verbatim (raises RuntimeError on missing keys)
    async def get_all_by_key(self) -> dict[str, AgentConfig]: ...

    # Phase 6 Plan 06-04 — admin REST surface (D-41..D-44)
    async def list_all(self) -> list[AgentConfig]:
        """All rows ORDER BY key. Returns [] when unseeded (graceful)."""

    async def get_by_key(self, key: str) -> AgentConfig | None:
        """Single row by natural string key; org_id-filtered."""

    async def update_by_key(
        self,
        key: str,
        *,
        model: str | None,
        instructions: str | None,
        admin_id: uuid.UUID,
    ) -> AgentConfig | None:
        """Partial update; writes updated_at + updated_by_admin_id; returns None on miss."""
```

**`org_id == SINGLE_TENANT_ORG_ID` filter sites in repo.py: 3** (one per SELECT — Phase 5's `get_all_by_key`, plus new `list_all` and `get_by_key`. `update_by_key` reuses `get_by_key`'s filter rather than duplicating SQL — ADR 0001 invariant satisfied because every SELECT/UPDATE path goes through a filtered fetch.)

## Handler Signatures

```python
@router.get("", response_model=list[AgentConfigResponse])
async def list_agents(session: SessionDep) -> list[AgentConfigResponse]: ...

@router.get("/models", response_model=AvailableModelsResponse)
async def list_available_models(request: Request) -> AvailableModelsResponse: ...

@router.patch("/{key}", response_model=AgentConfigResponse)
async def patch_agent(
    key: str,
    body: AgentConfigUpdateRequest,
    admin: AdminDep,
    session: SessionDep,
    request: Request,
) -> AgentConfigResponse: ...
```

**PATCH validation order (handler-side per RESEARCH §Q3):**
1. Empty body (both fields None) → 422 `value_error.missing_update_field`, `loc=['body']`
2. `body.model` not in `request.app.state.available_models` → 422 `value_error.model_not_available`, `loc=['body','model']`
3. `body.instructions` is whitespace-only → 422 `value_error.empty_instructions`, `loc=['body','instructions']`
4. (Pydantic-side, prior step) extra fields → 422 from `extra='forbid'` (06-01 schema)
5. Repo lookup miss (unknown key) → 404 (no enumeration vector — ORDER BY key contains seeded keys only)

## __init__.py Edit Shape

```diff
 from fastapi import APIRouter, Depends

+from app.api.admin.agents import router as agents_router
 from app.api.admin.auth import protected_router as auth_protected_router
 from app.api.admin.auth import public_router as auth_public_router
 from app.api.admin.conversations import router as conversations_router
 from app.auth.dependencies import get_current_admin
...
 authenticated_router = APIRouter(dependencies=[Depends(get_current_admin)])
 authenticated_router.include_router(auth_protected_router, prefix="/auth")
 authenticated_router.include_router(conversations_router, prefix="/conversations")
+authenticated_router.include_router(agents_router, prefix="/agents")
 admin_router.include_router(authenticated_router)
```

**Final include_router order (after Plan 06-04):**
1. `admin_router.include_router(auth_public_router, prefix="/auth")` — Phase 3 (public /login)
2. `authenticated_router.include_router(auth_protected_router, prefix="/auth")` — Phase 3 (/logout, /me)
3. `authenticated_router.include_router(conversations_router, prefix="/conversations")` — Plan 06-03
4. `authenticated_router.include_router(agents_router, prefix="/agents")` — **THIS plan**
5. `admin_router.include_router(authenticated_router)` — Phase 3 (final mount)

## Test Counts

| | Before | After | Delta |
|---|---|---|---|
| `pytest -q` passed | 213 | 224 | +11 |
| `pytest -q` skipped | 5 | 4 | -1 |

(1 Wave 0 stub removed; 11 new tests pass.)

**Wave 0 skip count remaining: 4** — `test_admin_stats_overview.py` (06-05), `test_admin_ws_conversation.py` (06-06), `test_admin_no_unauth.py` (06-06), and 1 pre-existing skip unrelated to Phase 6.

## Decisions Made

- **In-place AgentRepo extension over file relocation (D-49):** preserves Phase 5 surface with zero churn to `agent_factory.py`, `AgentKitContext`, or `chatkit_session_router`. Plan 06-03's `ConversationRepo` was new; Plan 06-04's repo is an extension. The split is intentional — net-new repos go under `app/persistence/repos/`; existing repos extend in place.
- **Handler-side validation against app.state per RESEARCH §Q3:** Pydantic field_validators cannot access `request.app.state` cleanly. Validation that depends on runtime state (available_models membership) lives in the handler. Trade-off accepted: 1 extra check in the handler vs cleaner separation.
- **No commit inside `update_by_key`:** relies on the Phase 3 D-14 SessionDep async-gen finalizer (commit on handler return; rollback on exception). Mirrors Phase 5 PersistRunHooks discipline; keeps the repo composable with future bulk-update use-cases.
- **_ROLE_BY_KEY module-level mapping with `.get(key, row.display_name)` fallback:** locked by Phase 5 D-22 seed keys (4 keys); commercial forks adding agents fall back to `display_name` rather than crashing.
- **PATCH validates whitespace-only instructions:** Pydantic schema accepts `str | None` so the empty-string edge case slips through. Adding a `.strip() == ""` check at the handler keeps the 422 surface uniform across model and instructions validations (same `[{loc, msg, type}]` shape).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 — Lint] Ruff E501 line-too-long in test docstring**
- **Found during:** Task 3 (lint check after writing the test file)
- **Issue:** `test_role_is_derived` docstring was a single-line summary that exceeded 100 chars (102 including `\""\"`).
- **Fix:** Split the docstring into a one-line summary + a `Example mappings:` line.
- **Files modified:** `services/backend/tests/test_admin_agents.py` (only lines 92-95)
- **Verification:** `docker compose exec -T backend uv run ruff check --no-cache tests/test_admin_agents.py` exits 0; the 11-test pass result was unaffected.
- **Committed in:** `8dc7e68` (Task 3 commit).

### Out-of-scope items deferred (not fixed)

**2. [Pre-existing] `mypy` internal error on `app/agents/repo.py`**
- **Found during:** Task 1 lint check (`mypy app/agents/repo.py` returns "INTERNAL ERROR" from mypy 1.20.2).
- **Verified pre-existing:** `git stash` + re-run mypy shows the same internal error before this plan's edits — NOT caused by Plan 06-04.
- **Action:** Logged here for tracking; out of scope per the deviation rules ("only auto-fix issues DIRECTLY caused by the current task's changes").
- **Recommendation:** Phase 8 hardening or Phase 6 Plan 06-06 (if it touches repo.py) should investigate the mypy crash root-cause. Likely candidates: `Mapped[uuid.UUID | None]` annotation on `AgentConfig.updated_by_admin_id` interacting with mypy's PEP-604 union handling under SQLAlchemy 2.0 stubs. The pytest suite (`uv run pytest -q`) is the canonical type-correctness check for now (224 passed).

### org_id filter accounting note

The plan's Task 1 acceptance criterion stated: "`grep -cE 'org_id == SINGLE_TENANT_ORG_ID' services/backend/app/agents/repo.py` returns at least 3 (one per new method) plus Phase 5's existing one — total >= 4". The actual count after this plan is **3**, not 4, because:

- `list_all` has its own filter (1)
- `get_by_key` has its own filter (1)
- `update_by_key` reuses `get_by_key`'s filter rather than duplicating SQL (delegates via `await self.get_by_key(key)`)
- Phase 5's `get_all_by_key` has its own filter (1)

The ADR 0001 invariant ("filter by org_id on every SELECT/UPDATE") is satisfied — every SELECT path goes through a filtered fetch, and the only UPDATE path (`update_by_key` → mutation on the row returned by `get_by_key`) is gated by the filtered fetch. The literal grep count diverges from the AC text because the AC was written assuming each method would inline its own filter; the implementation is functionally equivalent (and arguably better — no dual-WHERE drift between read and write paths) but yields a count of 3.

**Total deviations:** 1 auto-fixed (Rule 1 — lint cleanup on new test file) + 1 pre-existing item documented for tracking + 1 acceptance-criterion accounting note (no functional impact).

## Issues Encountered

None blocking. The mypy internal error noted above is pre-existing and out of scope. The OpenAI `/v1/models` 401 noise during pytest is also pre-existing — the test environment uses a placeholder API key per `.env.example`; the offline fallback (`["gpt-5.4", "gpt-5.4-mini"]`) is what the conftest fixture binds at the `client` fixture level.

## User Setup Required

None — no new env vars (D-52 invariant); no new dependencies; no external services. The `client` test fixture already binds `app.state.available_models` so the PATCH validation path runs end-to-end under ASGITransport.

## Threat Flags

None — every change is in surface that the plan's `<threat_model>` already covers (T-06-04-01..09). Specifically:

- T-06-04-01 (mass-assignment) — mitigated by `extra='forbid'` on `AgentConfigUpdateRequest` (06-01 schema); verified by `test_patch_extra_field_rejected`.
- T-06-04-02 (invalid model id) — mitigated by handler-side validation against `app.state.available_models`; verified by `test_patch_rejects_unknown_model`.
- T-06-04-03 (empty instructions) — mitigated by handler-side `.strip() == ""` check; verified by `test_patch_empty_instructions_rejected`.
- T-06-04-04 (audit trail) — mitigated by repo writing `updated_at = now(UTC)` + `updated_by_admin_id = admin.id` on every update; verified by `test_patch_writes_updated_at_and_admin_id`.
- T-06-04-05 (cross-org_id read) — mitigated by `get_by_key` filtering on `key` AND `org_id == SINGLE_TENANT_ORG_ID`.
- T-06-04-07 (bearer-less PATCH) — mitigated by router-level `Depends(get_current_admin)` inheritance; verified at runtime via curl returning 401.

No new threat surface introduced.

## Next Phase Readiness

- **Plan 06-05 (stats overview) unblocked:** appends `stats_router` mount AFTER `agents_router` — same pattern as this plan (handler module + `include_router(prefix=...)` append). The mount-table edit shape is identical.
- **Plan 06-06 (WS conversation stream) unblocked:** `ws_router` is mounted as a SIBLING to `authenticated_router` (subprotocol auth doesn't compose with bearer dep — see Plan 06-03 SUMMARY's note). No interaction with `agents_router`.
- **Phase 7 readiness:** Agents page (AGNT-01..AGNT-05) data sources are in place. The FE can:
  - Render the agent list from `GET /agents` (4 rows; uses `role` directly without re-mapping).
  - Populate the model dropdown from `GET /agents/models`.
  - PATCH on save with model + instructions; render field-level 422 errors from the structured `detail[].loc/msg/type` shape (`['body','model']` + `'model not in available_models'`).
  - Show "no restart needed" UX — Phase 5 AgentFactory rebuilds per request (AI-05 / AGNT-05), so the next user message picks up the new config.

## Critical Reminders for Plans 06-05, 06-06

- **Plan 06-05 mount-table edit:** Add `from app.api.admin.stats import router as stats_router` to imports + `authenticated_router.include_router(stats_router, prefix="/stats")` AFTER agents_router.
- **Plan 06-06 mount-table edit:** Add `from app.api.admin.ws import router as ws_router` to imports + `admin_router.include_router(ws_router)` (sibling, NOT under authenticated_router — subprotocol auth lives in the WS handler per D-48).
- **Wave 0 stub count remaining: 4** — `test_admin_stats_overview.py` (06-05), `test_admin_ws_conversation.py` (06-06), `test_admin_no_unauth.py` (06-06), 1 pre-existing skip unrelated to Phase 6.

## Self-Check: PASSED

Verified all created/modified files exist:
- `services/backend/app/api/admin/agents.py` — FOUND (149 lines)
- `services/backend/app/agents/repo.py` — FOUND (107 lines after extension)
- `services/backend/app/api/admin/__init__.py` — FOUND (mount line added)
- `services/backend/tests/test_admin_agents.py` — FOUND (251 lines; 11 tests)

Verified all commits exist (`git log --oneline --all | grep -q <hash>`):
- `661cee7` (Task 1: feat AgentRepo extension) — FOUND
- `b312eb9` (Task 2: feat agents endpoints + mount) — FOUND
- `8dc7e68` (Task 3: test 11-test matrix) — FOUND

Verified key signature checks:
- `AgentRepo` has `get_all_by_key` (Phase 5) + `list_all`, `get_by_key`, `update_by_key` (4 methods total)
- `app/api/admin/agents.py` has `list_agents`, `list_available_models`, `patch_agent` (3 handlers)
- `_ROLE_BY_KEY` module mapping present (4 keys: triage, order, catalog, returns)
- `app/api/admin/__init__.py` has `from app.api.admin.agents import router as agents_router` (1 hit) + `authenticated_router.include_router(agents_router, prefix="/agents")` (1 hit)
- `request.app.state.available_models` referenced in `agents.py` (2 hits — `list_available_models` + `patch_agent` validation)
- `value_error.model_not_available` (1 hit) + `value_error.missing_update_field` (1 hit) + `value_error.empty_instructions` (1 hit) — 3 distinct PATCH validation error types
- `pytest.skip` count in `test_admin_agents.py`: 0 (Wave 0 stub removed)
- 11 test functions matching `^async def test_` in `test_admin_agents.py`
- Live runtime check: `curl http://localhost:8000/api/admin/agents{,'/models'}` + `PATCH /api/admin/agents/triage` all return 401 without bearer (Phase 3 D-10 inheritance)
- Full backend suite: 224 passed + 4 skipped (was 213 + 5 pre-plan; +11 new tests, 1 Wave 0 stub removed)

---
*Phase: 06-admin-rest-websocket-live-stream*
*Plan: 04 (Wave 2 — second of three plans extending /api/admin/* sub-routers)*
*Completed: 2026-05-04*
