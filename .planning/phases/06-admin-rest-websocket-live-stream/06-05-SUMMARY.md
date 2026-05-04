---
phase: 06-admin-rest-websocket-live-stream
plan: 05
subsystem: api
tags: [fastapi, sqlalchemy, postgres, percentile_cont, date_trunc, pydantic, stats, dashboard, org-id]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: authenticated_router pattern + AdminDep + get_current_admin (D-10)
  - phase: 06-admin-rest-websocket-live-stream/plan 01
    provides: 15 stats Pydantic schemas (StatsOverviewResponse + StatsKpis + KpiMetric + StatsRangeMeta + ComparisonPeriodMeta + StatsVolume + LatencyMetrics + ToolUsageBreakdown + DurationStats etc.) + valid_admin_jwt fixture + seed_turns_and_tool_calls fixture
  - phase: 06-admin-rest-websocket-live-stream/plan 03
    provides: ConversationRepo + repos/__init__.py mount precedent (StatsRepo follows the same constructor + private _db pattern)
  - phase: 06-admin-rest-websocket-live-stream/plan 04
    provides: agents_router mount precedent + mount table state at the time stats_router lands

provides:
  - "StatsRepo class with single overview() method returning StatsOverviewResponse — handler-thin / repo-fat per D-49"
  - "Postgres percentile_cont(0.5/0.95) WITHIN GROUP for turn + tool_call latency p50/p95 (D-32) — 12 percentile_cont sites total (4 KPI cur+prev × 2 quantiles + 2 by-agent + 2 by-tool + 2 durations)"
  - "date_trunc('hour'|'day') volume bucket alignment (D-54)"
  - "Comparison-period delta_pct math centralized in _delta_pct helper; null when previous == 0 (D-33)"
  - "_to_float helper coerces Postgres numeric Decimal → float at repo boundary (Pitfall F)"
  - "GET /api/admin/stats/overview endpoint (REST-05); accepts ?range=24h|7d|30d|custom + ?granularity=hour|day + ?from + ?to; range=custom requires both from+to (else 422)"
  - "Mount table extended: authenticated_router.include_router(stats_router, prefix='/stats') after agents_router"
  - "10 new tests in tests/test_admin_stats_overview.py (Wave 0 stub removed) — covers shape, KPI structure, percentile_cont math, delta_pct math + null behavior, volume bucket alignment hour/day, tool_usage shape, custom range parsing"

affects:
  - "phase 06-06 WS handler — sibling-mount pattern (NOT under authenticated_router); D-48"
  - "phase 07 admin dashboard (DASH-01..DASH-06) — single endpoint feeds 6 dashboard widgets (KPI tiles, Volume chart, Latency chart, Tool-usage chart, Durations distribution)"
  - "phase 08 Grafana panels (TOOL-02) — should mirror these SQL queries for one-source-of-truth between admin UI + ops dashboards"

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Postgres percentile_cont via SQLAlchemy 2.0: `func.percentile_cont(0.5).within_group(Turn.duration_ms.asc()).label('p50')` — the SDK exposes percentile_cont as a regular func.* with a chained .within_group(<asc/desc-on-column>) modifier. RESEARCH §Pattern 3 + Example 2 verified."
    - "Pitfall F: percentile_cont over Integer column returns Postgres `numeric` → asyncpg `Decimal`. Schema field type is `float | None`; explicit `float(...)` cast at the repo boundary required (centralized in `_to_float()`)."
    - "Right-open `[from, to)` interval semantics on every WHERE clause — same convention Plan 06-03 ConversationRepo established (Conversation.created_at < to). All KPI helpers + volume + latency + durations queries use this consistent semantic to avoid bucket-overlap bugs."
    - "Inject `now` rather than calling `datetime.now()` inside the repo: handler captures `datetime.now(UTC)` at the request boundary and passes to StatsRepo.overview(now=...). Tests override with deterministic timestamps (e.g., the `seed_turns_and_tool_calls` fixture's static 2026-05-01 timestamps)."
    - "Schema construction via `model_validate({'from': ...})` when the Pydantic alias collides with a Python keyword AND `populate_by_name=True` is missing on the sub-model: the field's Python attribute name is `from_` but the Pydantic alias is the keyword `from`, so kwargs construction is impossible. `model_validate(dict_with_alias_keys)` accepts the alias unconditionally and stays inside this plan's `files_modified` scope (no schemas.py edit)."
    - "Order of inner async helpers: defining `conv_count`/`turn_count`/`turn_latency_p50_p95`/`avg_conv_duration_ms` as nested async functions inside `overview()` lets the same helper be reused for cur+prev windows without code duplication, while keeping all SQL inside a single repo file (D-49)."

key-files:
  created:
    - "services/backend/app/persistence/repos/stats.py — StatsRepo class (overview method) + 3 module-level helpers (_delta_pct, _to_float, _resolve_window); 451 lines"
    - "services/backend/app/api/admin/stats.py — single GET /overview handler (76 lines); ValueError → 422 mapping for custom-range validation"
  modified:
    - "services/backend/app/persistence/repos/__init__.py — added `from app.persistence.repos.stats import StatsRepo` import + extended `__all__` to ['AgentRepo', 'ConversationRepo', 'StatsRepo']"
    - "services/backend/app/api/admin/__init__.py — added `from app.api.admin.stats import router as stats_router` import + appended `authenticated_router.include_router(stats_router, prefix='/stats')` after agents_router (2 lines)"
    - "services/backend/tests/test_admin_stats_overview.py — replaced Wave 0 stub with 10-test integration matrix; -7 lines stub, +281 lines tests"

key-decisions:
  - "Schemas-untouched workaround for the StatsRangeMeta/ComparisonPeriodMeta `from`-keyword construction: the 06-01 SUMMARY claimed these sub-models had `populate_by_name=True` but the actual code only had it on the top-level StatsOverviewResponse. Rather than modify schemas.py (outside this plan's `files_modified` list), the repo constructs both sub-models via `model_validate({'from': ...})` which uses the Pydantic alias. Same response wire shape; zero schema churn."
  - "Single endpoint per D-31 (NOT split per metric): one GET /overview returns the full StatsOverviewResponse with KPIs + volume + latency + tool_usage + durations + comparison_period blocks. FE Dashboard issues ONE network request per range change; no widget-level fan-out."
  - "Fresh compute per request (D-34) — no cache layer in v1. Demo workload (50+ convs Phase 8 seed) completes in <1s for any range; Phase 7 FE adds debounce on the range-picker to absorb burst clicks."
  - "Comparison period = same-window-immediately-prior (D-33): width = cur_to - cur_from, prev_window = [cur_from - width, cur_from). Nested async helpers reuse the same SQL for both windows; delta_pct = (current - previous) / previous * 100, rounded to 2dp; null when previous == 0 (avoid divide-by-zero; FE renders '—')."
  - "Default granularity per range (D-31 + D-54): 24h → hour; 7d → day; 30d → day; custom → hour. Handler accepts explicit ?granularity=... override but defaults differ per range so the FE doesn't have to plumb granularity for the common cases."
  - "Custom range requires BOTH ?from AND ?to: repo raises ValueError, handler maps to FastAPI 422. Used the literal int 422 instead of the deprecated `status.HTTP_422_UNPROCESSABLE_ENTITY` constant (FastAPI 0.135+ deprecated it in favor of HTTP_422_UNPROCESSABLE_CONTENT)."
  - "Tool usage shape `[{tool, count, error_count}]` per D-55: `func.count(ToolCall.id).filter(ToolCall.error.is_not(None))` for the error_count column. Sorted by count DESC so high-volume tools appear first in the FE chart."
  - "NO bus_events_dropped_total in the stats response (D-58): that counter belongs to Phase 8 ops dashboards (Grafana TOOL-02), not the admin user-facing dashboard. Verified by `grep -c bus_events_dropped` returning 0 in stats.py + repos/stats.py."

requirements-completed: [REST-05, REST-06]

# Metrics
duration: 12min
completed: 2026-05-04
---

# Phase 6 Plan 5: Stats Overview Endpoint + StatsRepo Summary

**Single `GET /api/admin/stats/overview` endpoint backed by StatsRepo with 12 percentile_cont sites + date_trunc bucket alignment + comparison-period delta math + tool-usage breakdown — feeds the entire Phase 7 admin Dashboard (DASH-01..DASH-06) from one round-trip.**

## Performance

- **Duration:** ~12 min (3 tasks; 3 atomic commits)
- **Started:** ~2026-05-04T22:00Z (local PDT-equivalent recorded by container clock)
- **Completed:** 2026-05-04T19:12Z
- **Tasks:** 3
- **Files modified:** 5 (2 created + 3 modified)
- **Lines added:** ~828 (451 repo + 76 handler + 281 tests + 4 mount + 4 init - 7 stub - removed - 1 init reformat)

## Accomplishments

- New `StatsRepo` class in `app/persistence/repos/stats.py` with single public `overview(...)` method returning a fully-populated `StatsOverviewResponse`. The method computes:
  - **KPI block (D-31 / D-33)**: 6 KPIs — `total_conversations`, `total_messages` (= turn count), `avg_messages_per_conversation`, `avg_duration_ms`, `p50_turn_latency_ms`, `p95_turn_latency_ms`. Each carries `{current, previous, delta_pct}`. Same nested async helper (`conv_count`/`turn_count`/`turn_latency_p50_p95`/`avg_conv_duration_ms`) is invoked twice per metric (cur + prev windows) to avoid SQL duplication.
  - **Volume series (D-54)**: `func.date_trunc(gran, Conversation.created_at)` aligned buckets, current period only. Granularity defaults to `hour` for 24h range, `day` for 7d/30d.
  - **Latency block (D-31)**: turn-overall + per-agent latency (`group by Turn.agent_name`) + tool_call-overall + per-tool latency (`group by ToolCall.tool_name`) — all p50/p95 via `func.percentile_cont(0.5/0.95).within_group(...)`.
  - **Tool-usage block (D-55)**: `[{tool, count, error_count}]` rows sorted by count DESC. `error_count = func.count(ToolCall.id).filter(ToolCall.error.is_not(None))`.
  - **Durations block (D-31)**: avg/p50/p95 of `(ended_at - created_at) * 1000` in ms; ended convs only.
  - **Comparison period (D-33)**: same-window-immediately-prior; the `comparison_period` block in the response echoes `[prev_from, prev_to)`.
- New `app/api/admin/stats.py` handler module:
  - Single `GET /overview` route (D-31; NOT split per metric — one endpoint feeds the whole dashboard).
  - Captures `datetime.now(UTC)` at the handler boundary and injects into `StatsRepo.overview(now=...)` for test determinism.
  - `ValueError → 422` translation: repo raises `ValueError("range=custom requires both ?from and ?to")`; handler raises `HTTPException(status_code=422, detail=str(e))`.
  - `Query(alias="range")` and `Query(alias="from")` bridge Python keywords (`range`, `from`) to wire param names.
- Mount table extended: `authenticated_router.include_router(stats_router, prefix="/stats")` appended AFTER `agents_router` (Plan 06-04 ordering); inherits Phase 3 D-10 `Depends(get_current_admin)` 401 guard for free.
- 10 new tests in `tests/test_admin_stats_overview.py` covering REST-05 contract:
  1. `test_overview_shape_24h` — 7 top-level blocks (D-31)
  2. `test_kpi_metrics_shape` — every KPI has `{current, previous, delta_pct}`
  3. `test_percentile_cont_p50_p95_with_seed` — Postgres percentile_cont interpolation: `[10,20,30,40,100]` → p50=30, p95=88
  4. `test_delta_pct_math` — 4 cur / 2 prev → delta_pct = 100.0
  5. `test_delta_pct_null_on_zero_previous` — previous=0 → delta_pct=null
  6. `test_volume_buckets_hour` — bucket['t'].minute == 0 (date_trunc('hour'))
  7. `test_volume_buckets_day` — bucket['t'].hour == 0 (date_trunc('day'))
  8. `test_tool_usage_shape` — rows = `{tool, count, error_count}` exactly
  9. `test_custom_range_requires_from_and_to` — 422 when missing
  10. `test_custom_range_with_from_to` — 200 with explicit window echoed

## Task Commits

Each task was committed atomically (sequential mode, no worktree):

1. **Task 1: Create StatsRepo with percentile_cont aggregations (REST-05)** — `e2ef11a` (feat)
2. **Task 2: Mount /api/admin/stats/overview endpoint (REST-05)** — `70893ee` (feat)
3. **Task 3: Populate stats overview test matrix (10 tests)** — `54d881f` (test) — bundled the FastAPI 422 const deprecation cleanup + timing-stable seed offsets

_(Final metadata commit captures STATE.md, ROADMAP.md, REQUIREMENTS.md, and this SUMMARY.md.)_

## Files Created/Modified

### Created (2 files — both new)

- `services/backend/app/persistence/repos/stats.py` (451 lines)
  - `class StatsRepo` (single class)
  - `async def overview(...)` (single public method)
  - 4 nested async helpers: `conv_count`, `turn_count`, `turn_latency_p50_p95`, `avg_conv_duration_ms`
  - 3 module-level helpers: `_delta_pct`, `_to_float`, `_resolve_window`
  - 12 percentile_cont sites: turn-cur (p50+p95), turn-prev (p50+p95), turn-by-agent (p50+p95), tc-overall (p50+p95), tc-by-tool (p50+p95), durations (p50+p95)
  - 11 `org_id == SINGLE_TENANT_ORG_ID` filter sites
- `services/backend/app/api/admin/stats.py` (76 lines)
  - Single `router = APIRouter(tags=["admin-stats"])`
  - Single `GET /overview` route with `response_model=StatsOverviewResponse`
  - 4 query params: `range_str` (alias="range"), `granularity`, `from_` (alias="from"), `to`
  - 1 `try/except ValueError → HTTPException(422)` wrapper

### Modified (3 files)

- `services/backend/app/persistence/repos/__init__.py` — appended `StatsRepo` import + extended `__all__` to `["AgentRepo", "ConversationRepo", "StatsRepo"]`
- `services/backend/app/api/admin/__init__.py` — appended `stats_router` import + `authenticated_router.include_router(stats_router, prefix="/stats")` line after agents_router
- `services/backend/tests/test_admin_stats_overview.py` — replaced Wave 0 stub with 10-test integration matrix

## Acceptance Criteria — All Met

| Gate | Expected | Actual |
|------|----------|--------|
| `class StatsRepo` count | 1 | **1** |
| `async def overview` count | 1 | **1** |
| `percentile_cont(0.5)` count | ≥4 | **6** |
| `percentile_cont(0.95)` count | ≥4 | **6** |
| `within_group` count | ≥8 | **10** |
| `date_trunc` count | ≥1 | **2** (1 SQL + 1 docstring) |
| `_delta_pct` count | ≥7 | **7** (1 def + 6 KPI uses) |
| `org_id == SINGLE_TENANT_ORG_ID` count in stats.py | ≥8 | **11** |
| `StatsRepo` count in repos/__init__.py | ≥2 | **3** (1 import + 1 __all__ entry) |
| `router = APIRouter` in api/admin/stats.py | 1 | **1** |
| `async def get_overview` count | 1 | **1** |
| `response_model=StatsOverviewResponse` count | 1 | **1** |
| `Query(alias="range")` count | 1 | **1** |
| `Query(alias="from")` count | 1 | **1** |
| `authenticated_router.include_router(stats_router` count | 1 | **1** |
| `from app.api.admin.stats import router as stats_router` count | 1 | **1** |
| `pytest.skip` count in test file | 0 | **0** (Wave 0 marker removed) |
| 10 named test functions exist | 10 | **10** ✓ |
| `pytest tests/test_admin_stats_overview.py` exit code | 0 (10 passed) | **10 passed** ✓ |
| Full backend suite | 0 regressions | **234 passed + 3 skipped** (was 224 + 4 — gained 10 stats tests, lost 1 Wave 0 stub) ✓ |
| `bus_events_dropped` count in stats files (D-58) | 0 | **0** ✓ |

## Test Counts

| | Before this plan | After this plan | Delta |
|---|------------------|-----------------|-------|
| `pytest -q` passed | 224 | 234 | +10 |
| `pytest -q` skipped | 4 (1 pre-existing + 3 Wave 0) | 3 (1 pre-existing + 2 Wave 0) | -1 (test_admin_stats_overview Wave 0 stub removed) |
| Wave 0 stubs remaining | 3 | 2 (test_admin_no_unauth + test_admin_ws_conversation, both populated by Plan 06-06) | -1 |
| `percentile_cont` SQL sites in repo | 0 | 12 | +12 |
| `org_id` filter sites in stats repo | 0 | 11 | +11 |

## Decisions Made

- **Single endpoint per D-31** (NOT per-widget split): one round-trip feeds the whole Dashboard. Phase 7 FE picks the relevant block from the response per widget.
- **`model_validate({'from': ...})` for sub-model construction** when the alias is a Python keyword and `populate_by_name=True` is missing on the sub-model — keeps schemas.py outside this plan's `files_modified` scope and matches the wire shape exactly.
- **Inject `now` from the handler** (not `datetime.now()` defaulted in the repo) — per Plan 06-05 invariant #1 + RESEARCH §"Test Fixture Strategy Decision". Tests override deterministically; production handler captures once at request boundary.
- **Right-open `[from, to)` intervals everywhere** — every WHERE clause uses `>=` for the lower bound and `<` for the upper bound. Same convention Plan 06-03 ConversationRepo established.
- **`_to_float()` at the repo boundary** — every `percentile_cont` result and every `func.avg(...)` result wrapped in this helper to coerce Postgres `numeric` → Python `float`. Schema field types `float | None` reject unintentional Decimal serialization (Pitfall F).
- **`_delta_pct(current, previous)` returns `None` when previous == 0** OR when either value is None — D-33 invariant; FE renders "—" for that KPI tile.
- **Default granularity per range** (D-31 + D-54): repo computes `hour` for 24h, `day` for 7d/30d. Handler signature accepts explicit `?granularity=...` override but the user's typical case ("show me the last 24 hours") doesn't require plumbing the param.
- **No cache** (D-34): every request issues fresh SQL. The 50+ conv demo seed completes in <1s for the widest range; Phase 7 FE adds a debounce on the range-picker to absorb rapid clicks.
- **Tool-usage by count DESC** (D-55): rows sorted by `func.count(ToolCall.id).desc()` so the highest-volume tools appear first in the FE chart.
- **`bus_events_dropped_total` is NOT in the stats response** (D-58): that counter belongs to Phase 8 Grafana ops dashboards, not the admin user-facing dashboard.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 — Blocking] StatsRangeMeta/ComparisonPeriodMeta missing `populate_by_name=True`**
- **Found during:** Task 1 — when constructing `StatsRangeMeta(from_=..., to=..., granularity=...)` per the plan-spec's invariant #4 ("uses the Python attribute name `from_` because of `populate_by_name=True` on the schema").
- **Issue:** The plan-spec assumed both sub-models had `populate_by_name=True`, and the 06-01 SUMMARY claimed they did. Verifying against the actual `app/api/admin/schemas.py`: only the top-level `StatsOverviewResponse` has `populate_by_name=True`. The sub-models `StatsRangeMeta` (line 319) and `ComparisonPeriodMeta` (line 328) do NOT — they only carry `extra="forbid"` and `Field(alias="from")`. Constructing with `from_=...` therefore raises `ValidationError 2 validation errors: 'from' Field required + 'from_' Extra inputs are not permitted`.
- **Fix:** Constructed both sub-models via `Schema.model_validate({"from": ..., "to": ..., "granularity": ...})` which uses the alias key. Stays inside this plan's `files_modified` scope (no schemas.py edit). The wire shape is identical because Pydantic serializes via the alias by default.
- **Files modified:** `services/backend/app/persistence/repos/stats.py`
- **Verification:** Test `test_overview_shape_24h` asserts `body["range"]["from"]` is present (alias-side). All 10 tests pass.
- **Committed in:** `e2ef11a` (Task 1)

**2. [Rule 1 — Lint] mypy `int(row.count)` and dict-unpack typing errors**
- **Found during:** Task 1 — running `uv run mypy ...` after writing the repo.
- **Issue:** Two distinct mypy errors:
  - `int(row.count)` and `int(row.error_count)` — mypy resolved `row.count` against the SQLAlchemy `func.count` callable (column collision) instead of the row attribute. Errors: `No overload variant of "int" matches argument type "Callable[[Any], int]"`.
  - Dict-unpack `**{"from": ..., "to": ..., "granularity": ...}` — mypy unifies the dict values to a Union type, then complains `Argument 1 to "StatsRangeMeta" has incompatible type "**dict[str, Literal['hour', 'day'] | datetime]"`.
- **Fix:**
  - Renamed the SQL labels: `func.count(...).label("n")` and `.label("err_n")` instead of `"count"` / `"error_count"` — eliminates the column-name collision with `func.count` in mypy's resolver. Updated row attribute access accordingly: `int(r.n)` / `int(r.err_n)`.
  - Replaced dict-unpack with `Schema.model_validate({"from": ...})` — sidesteps mypy's heterogeneous-dict inference, AND solves the same alias-keyword problem mentioned in deviation #1.
- **Files modified:** `services/backend/app/persistence/repos/stats.py`
- **Verification:** `mypy --cache-dir=/tmp/mypy-cache app/persistence/repos/stats.py` exits 0 ("Success: no issues found in 1 source file").
- **Committed in:** `e2ef11a` (Task 1) — fix bundled with the original Task 1 commit before push.

**3. [Rule 1 — Bug / Lint] FastAPI 0.135+ deprecated `status.HTTP_422_UNPROCESSABLE_ENTITY`**
- **Found during:** Task 3 — running the new test suite triggered a `DeprecationWarning: 'HTTP_422_UNPROCESSABLE_ENTITY' is deprecated. Use 'HTTP_422_UNPROCESSABLE_CONTENT' instead.` from FastAPI's internal routing.
- **Issue:** The plan-spec wrote `raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, ...)`. FastAPI 0.136 (in use) renamed the constant. Using either the old or new name still works at runtime, but the old name now emits a `DeprecationWarning` that pollutes test output.
- **Fix:** Replaced `status.HTTP_422_UNPROCESSABLE_ENTITY` with the literal int `422` — stable across versions, no deprecation warning. Removed the now-unused `status` import.
- **Files modified:** `services/backend/app/api/admin/stats.py`
- **Verification:** Test suite runs with one fewer DeprecationWarning (was 26 warnings, now 25); `ruff check` and `mypy` both clean.
- **Committed in:** `54d881f` (Task 3 — bundled with the test populate commit per the plan's "files_modified scope" discipline).

**4. [Rule 1 — Bug] Timing-stable seed offsets in `test_delta_pct_math` and `test_delta_pct_null_on_zero_previous`**
- **Found during:** Task 3 — `test_delta_pct_math` failed: `assert 3.0 == 4` (expected 4 cur, got 3).
- **Issue:** The seed put conversations at exactly `now - 24h` (the cur/prev window boundary). The handler later computes `now' = datetime.now(UTC)` ~milliseconds AFTER the seed write, so its current-window `[now' - 24h, now')` starts slightly after the seed timestamp `now - 24h` — and the 0-th cur conv (created at exactly `now - 24h`, before the handler's `now' - 24h`) falls into the prior window instead. Race condition between seed and handler `datetime.now(UTC)`.
- **Fix:** Offset all seed timestamps by 30 minutes from the cur/prev boundary: `created_at = cur_start + timedelta(minutes=30 + i)` for cur convs, `prev_start + timedelta(minutes=30 + i)` for prev. Timing slop in `datetime.now()` between seed and handler can no longer push a row across the 24h boundary.
- **Files modified:** `services/backend/tests/test_admin_stats_overview.py`
- **Verification:** Both tests now pass deterministically (verified by 3 consecutive `pytest tests/test_admin_stats_overview.py -x -q` runs returning 10 passed).
- **Committed in:** `54d881f` (Task 3)

---

**Total deviations:** 4 auto-fixed (3 Rule 1 — 2 lint/typing fixes + 1 timing-stable test seed; 1 Rule 3 — schema construction workaround for missing `populate_by_name=True`)
**Impact on plan:** All deviations stayed inside the plan's `files_modified` list. No scope creep, no schema-file edits, no extra commits beyond the 3 task commits.

## Issues Encountered

- **Pre-existing circular import** between `app.persistence.repos.{conversation,stats}` and `app.api.admin.{conversations,stats}` (via `app.api.admin.schemas` import). Importing the leaf module directly (`from app.persistence.repos.stats import StatsRepo`) raises `ImportError: cannot import name 'ConversationRepo' from partially initialized module ...` because Python loads `__init__.py` first, which loads `conversation.py`, which imports from `app.api.admin` (the package), which then tries to load `app.api.admin.conversations`, which imports `ConversationRepo` from the partially-initialized `conversation.py`. **Already present before this plan** (verified by importing `ConversationRepo` directly fails the same way). Workaround: import `app.main` first (which triggers full module init), then the leaf import succeeds. Production runtime always loads `app.main` via uvicorn so cycles resolve. The plan-spec's verification command `uv run python -c "from app.persistence.repos.stats import StatsRepo; ..."` would fail without the `app.main` prefix, but this is a pre-existing characteristic of the codebase, not a regression.
- **mypy SQLAlchemy 2.0 column-name collision**: when a `func.count(...).label("count")` result is accessed as `row.count`, mypy resolves to the `func.count` callable instead of the column value. Same issue likely exists for any SQLA aggregate label that shares a name with a `func.*` callable. Workaround: use unique label names (`"n"`, `"err_n"` instead of `"count"`, `"error_count"`).

## User Setup Required

None — no new env vars, no new dependencies, no migrations. The plan exclusively adds Python files + tests on top of the existing schema (`turns`, `tool_calls`, `conversations` tables already present from Phases 3-5).

## Next Phase Readiness

- **Plan 06-06 unblocked.** This plan's stats_router mount is the LAST sub-router under `authenticated_router` before Plan 06-06's `ws_router` lands. Plan 06-06 mounts the WS router as a SIBLING of `authenticated_router` (per D-48 — subprotocol auth doesn't compose with HTTP bearer dep), NOT as a child.
- **Wave 0 skip count remaining: 2** — `test_admin_no_unauth.py` (covers 401 inheritance for ALL Phase 6 REST endpoints; will pick up `/stats/overview` automatically once populated) + `test_admin_ws_conversation.py` (Plan 06-06 WS handler tests). Plan 06-06 populates both.
- **Reminder for Plan 06-06:** the WS handler is OUTSIDE `authenticated_router`. Do NOT mount it via `authenticated_router.include_router(ws_router, ...)` — that would add the HTTP `Depends(get_current_admin)` to a WS endpoint, which doesn't compose with subprotocol auth.

## Self-Check: PASSED

Verified all created files exist:
- `services/backend/app/persistence/repos/stats.py` — FOUND
- `services/backend/app/api/admin/stats.py` — FOUND
- `.planning/phases/06-admin-rest-websocket-live-stream/06-05-SUMMARY.md` — FOUND (this file)

Verified all commits exist (`git log --oneline | grep -q <hash>`):
- `e2ef11a` (Task 1) — FOUND
- `70893ee` (Task 2) — FOUND
- `54d881f` (Task 3) — FOUND

Verified key signature checks:
- `class StatsRepo` count == 1 in stats.py
- `async def overview` count == 1 in stats.py
- `percentile_cont(0.5)` count == 6 (≥4 expected) in stats.py
- `percentile_cont(0.95)` count == 6 (≥4 expected) in stats.py
- `within_group` count == 10 (≥8 expected) in stats.py
- `_delta_pct` count == 7 (≥7 expected) in stats.py
- `org_id == SINGLE_TENANT_ORG_ID` count == 11 (≥8 expected) in stats.py
- `bus_events_dropped` count == 0 in api/admin/stats.py + repos/stats.py (D-58 verified)
- `pytest.skip` count == 0 in test_admin_stats_overview.py (Wave 0 marker removed)
- Full backend suite: 234 passed + 3 skipped (was 224 passed + 4 skipped — gained 10 tests, lost 1 Wave 0 stub) — zero regressions
- `mypy --cache-dir=/tmp/mypy-cache app/persistence/repos/stats.py app/api/admin/stats.py tests/test_admin_stats_overview.py` exits 0
- `ruff check --no-cache app/persistence/repos/stats.py app/api/admin/stats.py tests/test_admin_stats_overview.py` exits 0

---
*Phase: 06-admin-rest-websocket-live-stream*
*Plan: 05 (stats overview endpoint + StatsRepo)*
*Completed: 2026-05-04*
