---
phase: 06-admin-rest-websocket-live-stream
plan: 03
subsystem: api
tags: [fastapi, sqlalchemy, alembic, postgres, pydantic, indexes, conversation-list, conversation-detail, rest, org-id]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: authenticated_router pattern + get_current_admin dep + AdminUser model + JWT helpers
  - phase: 04-chatkit-integration
    provides: ChatKitItem + ChatKitThread models with FK chain (chatkit_items.thread_id → chatkit_threads.id)
  - phase: 05-multi-agent-ai-core
    provides: Turn (with error column) + ToolCall (arguments_json/result_json columns) + PersistRunHooks
  - phase: 06-admin-rest-websocket-live-stream/plan 01
    provides: 6 conftest fixtures (seed_conversation, seed_turns_and_tool_calls, seed_chatkit_items, valid_admin_jwt, expired_admin_jwt, unknown_admin_jwt) + 25 Pydantic schemas (ConversationListResponse, ConversationDetailResponse, etc.)
provides:
  - "Alembic migration 7702b94e6b6c — ix_turns_conversation_id_started_at + ix_turns_completed_at"
  - "ConversationRepo class (get_by_id + list_with_filters + get_full_detail)"
  - "GET /api/admin/conversations endpoint (REST-01, list with 8 filters, D-30 pagination shape)"
  - "GET /api/admin/conversations/{conv_id} endpoint (REST-02, full detail with embedded turns + tool_calls + chatkit_items, D-40 shape)"
  - "Mount table extended: authenticated_router.include_router(conversations_router, prefix='/conversations')"
  - "ToolCallDetail validation_alias fix — wire shape now correctly emits 'args'/'result' (was 'arguments_json'/'result_json' due to 06-01 schema bug)"
affects: [phase 06-04 agents REST (mounts in same authenticated_router), phase 06-05 stats overview (uses ix_turns_completed_at index), phase 06-06 WS conversation stream (uses ConversationRepo.get_by_id existence check + ConversationDetailResponse for snapshot frame), phase 07-frontends (consumes both REST endpoints)]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Single-SELECT-fat-repo pattern extended (handler-thin / repo-fat per D-49) — ConversationRepo mirrors AgentRepo's constructor + private _db + ADR 0001 filter on every SELECT"
    - "Pydantic v2 validation_alias for one-direction alias mapping — preserves ORM-side from_attributes construction while restoring documented wire shape (Rule 1 fix to 06-01's ToolCallDetail)"
    - "FastAPI Query alias for Python-keyword + reserved-word workarounds — alias='from' (Python keyword) + alias='status' for status_filter (avoids Python builtin name shadow)"
    - "Correlated scalar subquery pattern in list query — turn_count_sq / tool_count_sq / agents_sq with .correlate(Conversation) to avoid cartesian SELECT"
    - "Right-open date range filter (created_at >= from AND created_at < to) per D-27"
    - "Status derivation server-side from ended_at IS NULL (D-26) — NOT a DB column; computed in repo + Pydantic schema literal type"

key-files:
  created:
    - "services/backend/alembic/versions/7702b94e6b6c_phase06_indexes_for_admin_rest_query_paths.py — turns indexes (D-51 ship)"
    - "services/backend/app/persistence/repos/__init__.py — repos package marker; re-exports ConversationRepo + AgentRepo"
    - "services/backend/app/persistence/repos/conversation.py — ConversationRepo class with get_by_id + list_with_filters + get_full_detail"
    - "services/backend/app/api/admin/conversations.py — list_conversations + get_conversation handlers"
  modified:
    - "services/backend/app/api/admin/__init__.py — appended conversations_router mount under authenticated_router"
    - "services/backend/app/api/admin/schemas.py — Rule 1 fix: ToolCallDetail Field(alias=) → Field(validation_alias=) for args/result wire-shape preservation"
    - "services/backend/tests/test_admin_conversations_list.py — populated (12 tests; was Wave 0 stub)"
    - "services/backend/tests/test_admin_conversation_detail.py — populated (5 tests; was Wave 0 stub)"

key-decisions:
  - "Ship indexes now per D-51 researcher recommendation: index migration in this plan (not Phase 8) avoids the post-seed retro-fit cost. Two indexes total (~100KB; +5% INSERT cost)."
  - "ConversationRepo.get_by_id added even though only Plan 06-06's WS handler consumes it — defining the surface here keeps the org_id filter discipline uniform across both REST and WS read paths (B2 mitigation)."
  - "ToolCallDetail schema fix elevated to Rule 1 (bug): the 06-01 schema's Field(alias=) made BOTH input AND output use the DB column name; FastAPI's response_model_by_alias=True default emitted 'arguments_json'/'result_json' in JSON output, contradicting 06-01 SUMMARY's documented 'args'/'result' wire shape. validation_alias is one-direction (validation only) and preserves ORM construction while restoring the wire intent. Required to pass test_tool_calls_embedded_under_turns."
  - "Skipped the third optional `tool_calls(completed_at)` index per researcher's call (existing ix_tool_calls_org_id_id covers most query plans at v1 scale)."

patterns-established:
  - "validation_alias one-direction alias for ORM-column-vs-wire-shape mismatches — applies to any future schema with ORM column names that differ from documented JSON wire shape (StatsRangeMeta + ComparisonPeriodMeta `from`/`from_` are different — that one is Python-keyword vs wire, both directions desired, Field(alias='from') is correct there)"
  - "Index-bundling-with-data-plan pattern — when adding indexes that accelerate query paths a plan introduces (D-40 detail; D-32 stats), bundle the migration with the first plan to ship the queries (avoids post-seed retro-fit cost). Established here for D-51."

requirements-completed: [REST-01, REST-02]

# Metrics
duration: 35min
completed: 2026-05-04
---

# Phase 6 Plan 3: Conversations REST + Indexes Migration Summary

**Conversations list (REST-01, 8 filters, D-30 pagination shape) and detail (REST-02, D-40 nested turns + tool_calls + chatkit_items) endpoints with the ConversationRepo single-SELECT-fat-repo class behind them, an alembic migration adding two turns indexes (D-51 ship), and a Rule 1 fix to 06-01's ToolCallDetail schema that restores the documented args/result wire shape.**

## Performance

- **Duration:** ~35 min (4 tasks; 4 atomic commits)
- **Started:** 2026-05-04T18:09:31Z
- **Completed:** 2026-05-04T18:44:39Z
- **Tasks:** 4
- **Files modified:** 8 (4 created + 4 modified)

## Accomplishments

- Alembic migration `7702b94e6b6c` shipped — `ix_turns_conversation_id_started_at` (D-40 detail-query path) + `ix_turns_completed_at` (D-32 stats-percentile path); upgrade/downgrade round-trip clean; both indexes confirmed in `pg_indexes`
- ConversationRepo class shipped — single-SELECT-fat-repo idiom mirroring AgentRepo; org_id filter on EVERY SELECT (5 occurrences); 3 public methods (get_by_id, list_with_filters, get_full_detail); list_with_filters supports the full D-27 filter matrix (from/to/status/has_tool_calls/agent/user_name/page/page_size); get_full_detail uses Pattern 2 Option A (3 round-trips) for clean separation of conversation row + turns/tool_calls + chatkit_items
- Two REST endpoints mounted under `authenticated_router` — GET /api/admin/conversations (D-30 pagination shape, 401 inheritance verified by curl) + GET /api/admin/conversations/{conv_id} (D-40 detail shape, 404 on miss, no org-leakage enumeration vector)
- 17 new tests added (12 list + 5 detail); 2 Wave 0 stubs removed; full backend suite goes from 196+7 to 213+5 — net +17 tests pass, 2 stubs removed

## Task Commits

Each task was committed atomically (sequential mode, no worktree):

1. **Task 1: Alembic migration for turns indexes (D-51)** — `b99950f` (chore)
2. **Task 2: ConversationRepo with list_with_filters/get_full_detail/get_by_id** — `216ed87` (feat)
3. **Task 3a: Mount /api/admin/conversations REST endpoints (REST-01 + REST-02)** — `b09ef08` (feat)
4. **Task 3b: Populate conversations list + detail tests (17 tests)** — `c76f6af` (test)

_(Final metadata commit captures STATE.md, ROADMAP.md, REQUIREMENTS.md, and this SUMMARY.md.)_

## Files Created/Modified

### Created (4 files)

- `services/backend/alembic/versions/7702b94e6b6c_phase06_indexes_for_admin_rest_query_paths.py` — alembic migration adding ix_turns_conversation_id_started_at + ix_turns_completed_at; down_revision='4a82c1e5d09a' (Phase 5's last)
- `services/backend/app/persistence/repos/__init__.py` — Phase 6 repos package marker; re-exports ConversationRepo + AgentRepo (extend-in-place per researcher D-49)
- `services/backend/app/persistence/repos/conversation.py` — ConversationRepo class (332 lines); 3 public methods; org_id filter on EVERY SELECT
- `services/backend/app/api/admin/conversations.py` — handler module (84 lines) with list_conversations + get_conversation; Pydantic Query bounds enforce D-29

### Modified (4 files)

- `services/backend/app/api/admin/__init__.py` — added `from app.api.admin.conversations import router as conversations_router` import + appended `authenticated_router.include_router(conversations_router, prefix="/conversations")` mount call
- `services/backend/app/api/admin/schemas.py` — Rule 1 fix to ToolCallDetail: changed `Field(alias=...)` to `Field(validation_alias=...)` for both `args` and `result`; added an extended docstring documenting the rationale
- `services/backend/tests/test_admin_conversations_list.py` — populated (was Wave 0 stub from 06-01); 12 tests covering D-26..D-30 + 5 filter matrices + 401 not directly tested here (covered by Plan 06-06's test_admin_no_unauth)
- `services/backend/tests/test_admin_conversation_detail.py` — populated (was Wave 0 stub from 06-01); 5 tests covering D-40 shape + tool_call alias mapping + ordering + 404/422

## ConversationRepo Public Method Signatures

```python
class ConversationRepo:
    def __init__(self, db: AsyncSession) -> None: ...

    async def get_by_id(self, conv_id: uuid.UUID) -> Conversation | None:
        """ADR 0001 / Plan 06-06 B2 mitigation. Lightweight existence check;
        org_id-filtered. Used by WS handler before snapshot read."""

    async def list_with_filters(
        self,
        *,
        from_: datetime | None = None,
        to: datetime | None = None,
        status: Literal["active", "ended"] | None = None,
        has_tool_calls: bool | None = None,
        agent: str | None = None,
        user_name: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[ConversationListItem], int]:
        """D-26..D-30. Sort: last_activity_at DESC. Returns (items, total)."""

    async def get_full_detail(
        self, conv_id: uuid.UUID
    ) -> ConversationDetailResponse | None:
        """D-40. 3 round-trips: conv row + aggregates; turns LEFT JOIN tool_calls;
        chatkit_items by thread_id. Returns None on miss or org mismatch."""
```

**org_id filter count in conversation.py: 5** (acceptance criterion: ≥4)

## Handler Signatures

```python
@router.get("", response_model=ConversationListResponse)
async def list_conversations(
    session: SessionDep,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: Annotated[datetime | None, Query()] = None,
    status_filter: Annotated[
        Literal["active", "ended"] | None,
        Query(alias="status"),
    ] = None,
    has_tool_calls: Annotated[bool | None, Query()] = None,
    agent: Annotated[str | None, Query()] = None,
    user_name: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> ConversationListResponse: ...

@router.get("/{conv_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conv_id: uuid.UUID,
    session: SessionDep,
) -> ConversationDetailResponse: ...
```

**Alias decisions:**
- `from_` ← Query(alias="from") — Python keyword; same alias pattern as Plan 06-01's StatsRangeMeta
- `status_filter` ← Query(alias="status") — Python builtin name + FastAPI status module shadow

## __init__.py Edit Shape

```diff
 from app.api.admin.auth import protected_router as auth_protected_router
 from app.api.admin.auth import public_router as auth_public_router
+from app.api.admin.conversations import router as conversations_router
 from app.auth.dependencies import get_current_admin
...
 authenticated_router = APIRouter(dependencies=[Depends(get_current_admin)])
 authenticated_router.include_router(auth_protected_router, prefix="/auth")
+authenticated_router.include_router(conversations_router, prefix="/conversations")
 admin_router.include_router(authenticated_router)
```

## Test Counts

| | Before | After | Delta |
|---|---|---|---|
| `pytest -q` passed | 196 | 213 | +17 |
| `pytest -q` skipped | 7 | 5 | -2 |

(2 Wave 0 stubs removed; 17 new tests pass.)

## Decisions Made

- **Ship indexes now per D-51 researcher recommendation:** the index migration is bundled in this plan rather than a separate Phase 8 retro-fit. Trade-off accepted: ~100KB index size + 5% INSERT cost. Avoids the post-seed re-migration cost when Phase 8 ships the 50+ conversation seed.
- **Skipped the optional third index `tool_calls(completed_at)`:** researcher's recommendation — existing `ix_tool_calls_org_id_id` covers most query plans at v1 scale; revisit when Phase 7 dashboard tests show seq-scan hot spots.
- **`get_by_id` lightweight existence-check method added in this plan:** Plan 06-06's WS handler is the only consumer. Defining it in ConversationRepo here keeps the org_id filter discipline uniform across REST and WS read paths (B2 mitigation; T-06-03-02 cross-org info disclosure).
- **Pattern 2 Option A (3 round-trips) for detail:** simpler than Option B (single big LEFT JOIN with explosion of rows) at the cost of one extra round-trip. v1 demo scale (<100 turns/conv) makes the trade-off invisible.
- **Right-open date range:** D-27 says `created_at >= from AND created_at < to`. Matches user-facing "May 1–May 2" intent (May 2 NOT included).
- **Sort priority — last_activity_at DESC at the repo level:** D-28 enforced inside ConversationRepo.list_with_filters; handlers don't have to remember.
- **`response_model_by_alias` and the validation_alias fix:** the 06-01 schema's `Field(alias=...)` made BOTH input AND output use the DB column name, contradicting the documented `args`/`result` wire shape. Switched to `validation_alias` (one-direction; populates from ORM column but serializes by field name). Preserves `from_attributes`-driven ORM construction while restoring wire intent. **CRITICAL** for Plan 06-06's WS snapshot frame which reuses `ConversationDetailResponse` — same wire shape now applies via REST and WS.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Container alembic versions/ out of sync with host (pre-existing)**
- **Found during:** Task 1 startup (alembic current failed with "Can't locate revision identified by '3f40089ebf64'")
- **Issue:** The backend container's `/app/alembic/versions/` only had 2 of the 5 migrations on the host (initial + chatkit_attachments). The Phase 4 plan 04-04 + Phase 5 migrations were never copied into the container after their host-side commits. This is a pre-existing infra issue documented in STATE.md "[Phase 04]: Plan 04-04: docker-compose.override.yml does NOT bind-mount alembic/versions/".
- **Fix:** Used `docker compose cp` to copy the 3 missing migrations into the container before starting Task 1.
- **Files modified:** None (container filesystem only — host alembic/versions was already complete)
- **Verification:** `docker compose exec -T backend uv run alembic heads` returned `4a82c1e5d09a` (the actual head); `alembic current` then resolved correctly.
- **Committed in:** N/A (filesystem state recovery; no host-side changes)

**2. [Rule 1 - Lint] Ruff E501/UP037 errors in newly created repos files**
- **Found during:** Task 2 (after writing conversation.py)
- **Issue:** 3 lint errors: (a) E501 line too long in `__init__.py` docstring (line about SELECT/where exceeded 100 chars); (b) UP037 quoted forward-ref `"Conversation | None"` should be unquoted now that Python 3.10+ is the floor; (c) E501 line too long in `ChatKitItemSummary` role-derivation expression in `get_full_detail`.
- **Fix:** (a) Split the long docstring line; (b) removed the quotes around the type annotation; (c) split the role-derivation conditional across multiple lines.
- **Files modified:** `services/backend/app/persistence/repos/__init__.py`, `services/backend/app/persistence/repos/conversation.py`
- **Verification:** `docker compose exec -T backend uv run ruff check --no-cache app/persistence/repos/` exits 0; `mypy` exits 0; full pytest suite still 196+7 (no regression).
- **Committed in:** `216ed87` (Task 2 commit)

**3. [Rule 1 - Bug from 06-01] ToolCallDetail Field(alias=) emitted DB column names in JSON output instead of documented args/result wire shape**
- **Found during:** Task 3b (test_tool_calls_embedded_under_turns failed because response body had 'arguments_json'/'result_json' instead of 'args'/'result')
- **Issue:** Plan 06-01's `ToolCallDetail` schema used `Field(alias="arguments_json")` for the `args` field. Pydantic v2 `Field(alias=)` sets BOTH validation_alias AND serialization_alias. FastAPI's default `response_model_by_alias=True` then emits the alias name in JSON output. Result: the wire shape contradicted the 06-01 SUMMARY's documented `'args'`/`'result'` wire shape. The test caught this end-to-end on first execution; without this plan's tests, the bug would have shipped to Phase 7 frontend integration.
- **Fix:** Changed `Field(alias="arguments_json")` to `Field(validation_alias="arguments_json")` (and same for `result_json`). `validation_alias` is one-direction (validation only), so:
  - ORM construction via `from_attributes=True` still works (reads the `arguments_json`/`result_json` column via the validation_alias)
  - Serialization defaults to using the field name (`args`/`result`)
  - `populate_by_name=True` retained so explicit dict construction with `{"args": ...}` also works
- **Files modified:** `services/backend/app/api/admin/schemas.py` (one schema class — ToolCallDetail; both `args` and `result` fields)
- **Verification:** Re-ran the failing test; passed. Then re-ran full new-test set (17/17 passed) and full backend suite (213 passed + 5 skipped).
- **Note on scope:** `services/backend/app/api/admin/schemas.py` is **not** in this plan's `files_modified` list. The fix was elevated to Rule 1 (bug from prior plan) because the bug blocks plan 06-03 completion (test_tool_calls_embedded_under_turns asserts the documented wire shape) and is contained to a single 2-line change inside a single Pydantic class. Future Phase 6 plans editing schemas.py (none planned) should expect both `validation_alias` and `serialization_alias` patterns to coexist.
- **Committed in:** `c76f6af` (Task 3b commit)

---

**Total deviations:** 3 auto-fixed (1 Rule 3 blocking — alembic container sync; 1 Rule 1 lint — ruff cleanup on new files; 1 Rule 1 bug from prior plan — ToolCallDetail wire shape)

**Impact on plan:** All deviations were necessary for correctness or completion:
- Deviation 1 (alembic container sync) was a one-off filesystem-state recovery; no host-side changes; documented in STATE.md as pre-existing infra issue.
- Deviation 2 (lint) is the standard cleanup after writing new files; no scope creep.
- Deviation 3 (ToolCallDetail) was a 2-line change inside a single class outside the plan's `files_modified`. Without the fix, plan 06-03 cannot complete; with it, the documented wire shape is restored and Plan 06-06's WS snapshot frame reuses the now-correct shape (same `ConversationDetailResponse` is re-emitted).

No scope creep — every deviation stayed within direct, narrow bug fixes; no new features or unplanned files.

## Issues Encountered

- **Container alembic versions/ out of sync with host (pre-existing):** documented above as Rule 3 deviation #1. Resolved by `docker compose cp`. Phase 8 docker-hardening (DEPL-04 / DEF-01-01 followup) should add `./services/backend/alembic:/app/alembic` to `docker-compose.override.yml` to prevent recurrence.
- **DB stale alembic_version pointer:** the agentkit DB had `alembic_version='3f40089ebf64'` but the chain head was actually `4a82c1e5d09a`. Resolved by running `alembic upgrade head` after copying missing migration files into the container.

## User Setup Required

None — no external service configuration required. Plan-spec `_phase_06_indexes` migration ran cleanly inside the existing backend container; no new env vars; no new dependencies.

## Threat Flags

None — every change is in surface that the plan's `<threat_model>` already covers (T-06-03-01..08). The Rule 1 fix to `ToolCallDetail` strengthens T-06-03-08 (mass-assignment defense remains intact since `extra="forbid"` is unchanged); no new threat surface introduced.

## Next Phase Readiness

- **Plan 06-04 (agents REST) unblocked:** mounts under `authenticated_router` after the conversations sub-router; pattern is the same (handler module + `include_router(prefix=...)` append).
- **Plan 06-05 (stats overview) unblocked:** `ix_turns_completed_at` is now in place (D-32 percentile query path).
- **Plan 06-06 (WS conversation stream) unblocked:** `ConversationRepo.get_by_id` exists for the existence pre-check; `ConversationRepo.get_full_detail` returns the `ConversationDetailResponse` that the WS snapshot frame's `data` field reuses (D-37 / D-40 same-shape contract); `ToolCallDetail` wire shape now matches the documented intent so REST + WS payloads are byte-identical.
- **Phase 7 readiness:** REST-01 + REST-02 complete; the FE Conversations List + Conversation Detail data sources are in place.

## Critical Reminders for Plans 06-04, 06-05, 06-06

Each of the next three plans will edit `app/api/admin/__init__.py` to add their own sub-router AFTER 06-03's conversations entry. Sequence them by wave (06-04 → 06-05 → 06-06). The shape to follow:

```python
# After conversations_router (this plan added it):
authenticated_router.include_router(conversations_router, prefix="/conversations")
# Plan 06-04 will add: authenticated_router.include_router(agents_router, prefix="/agents")
# Plan 06-05 will add: authenticated_router.include_router(stats_router, prefix="/stats")
# Plan 06-06 will add: admin_router.include_router(ws_router) at the parent level (sibling to authenticated_router; subprotocol auth doesn't compose with bearer dep — auth in the WS handler).
```

Wave-0 stub count: 5 remaining (test_admin_agents.py [06-04], test_admin_stats_overview.py [06-05], test_admin_ws_conversation.py [06-06], test_admin_no_unauth.py [06-06]). 1 pre-existing skip is unrelated.

## Self-Check: PASSED

Verified all created files exist:
- `services/backend/alembic/versions/7702b94e6b6c_phase06_indexes_for_admin_rest_query_paths.py` — FOUND
- `services/backend/app/persistence/repos/__init__.py` — FOUND
- `services/backend/app/persistence/repos/conversation.py` — FOUND
- `services/backend/app/api/admin/conversations.py` — FOUND

Verified all commits exist (`git log --oneline --all | grep -q <hash>`):
- `b99950f` (Task 1: chore/migration) — FOUND
- `216ed87` (Task 2: feat/repo) — FOUND
- `b09ef08` (Task 3a: feat/handler+mount) — FOUND
- `c76f6af` (Task 3b: test/populate + Rule 1 fix) — FOUND

Verified key signature checks:
- ConversationRepo class has `get_by_id`, `list_with_filters`, `get_full_detail` (3 grep hits)
- `org_id == SINGLE_TENANT_ORG_ID` count in `app/persistence/repos/conversation.py`: 5 (acceptance >= 4)
- `last_activity_at.desc` count in repo: 1 (D-28 default sort)
- `ilike` count in repo: 1 (case-insensitive user_name match)
- `authenticated_router.include_router(conversations_router` count in `app/api/admin/__init__.py`: 1
- `from app.api.admin.conversations import router as conversations_router` count in __init__.py: 1
- `Query(ge=1)` count in handler: 1 (page bound)
- `Query(ge=1, le=200)` count in handler: 1 (page_size bound)
- `alias="from"` count in handler: 1 (Python keyword workaround)
- `pytest.skip` count in test_admin_conversations_list.py: 0 (Wave 0 stub removed)
- `pytest.skip` count in test_admin_conversation_detail.py: 0 (Wave 0 stub removed)
- Postgres `pg_indexes WHERE indexname IN ('ix_turns_conversation_id_started_at', 'ix_turns_completed_at')` count: 2
- `curl -i http://localhost:8000/api/admin/conversations` returns 401 (Phase 3 D-10 inheritance)
- Full backend suite: 213 passed + 5 skipped (was 196 + 7 pre-plan; +17 new tests, 2 Wave 0 stubs removed)

---
*Phase: 06-admin-rest-websocket-live-stream*
*Plan: 03 (Wave 2 — first of three plans extending /api/admin/* sub-routers)*
*Completed: 2026-05-04*
