---
phase: 06-admin-rest-websocket-live-stream
plan: 01
subsystem: testing-foundation
tags: [pydantic, pytest-asyncio, httpx-ws, freezegun, jwt, fixtures, schemas, wave-0]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: AdminUser model + JWT helpers + AdminMeResponse schema (LoginRequest/LoginResponse retained verbatim)
  - phase: 04-chatkit-integration
    provides: ChatKitItem + ChatKitThread models with FK chain (chatkit_items.thread_id → chatkit_threads.id)
  - phase: 05-multi-agent-ai-core
    provides: Turn (with error column) + ToolCall (arguments_json/result_json columns) + ConversationBus
provides:
  - httpx-ws==0.9.0 + freezegun==1.5.5 dev deps + freezegun mypy override (no py.typed)
  - 6 conftest fixtures (seed_conversation, seed_turns_and_tool_calls, seed_chatkit_items, valid_admin_jwt, expired_admin_jwt, unknown_admin_jwt)
  - 7 Wave 0 test stub files (each with module docstring + populating-plan reference + pytest.skip)
  - 25 new Pydantic schemas appended to app/api/admin/schemas.py (28 total = 3 Phase 3 + 25 Phase 6)
affects: [phase 06-02 ConversationBusProtocol, phase 06-03 conversations REST, phase 06-04 agents REST, phase 06-05 stats overview, phase 06-06 WS conversation stream + 401 inheritance]

# Tech tracking
tech-stack:
  added: [httpx-ws==0.9.0, freezegun==1.5.5, wsproto>=1.3.2 (transitive), python-dateutil (transitive), six (transitive)]
  patterns:
    - "Wave-0 stub format mirrors Phase 4 plan 04-01: module docstring naming requirement + populating-plan reference + single function with pytest.skip(...)"
    - "@pytest_asyncio.fixture for ALL async fixtures (NOT @pytest.fixture per asyncio_mode='auto' silent-skip pitfall)"
    - "no session.refresh() in seed fixtures — asyncpg pool teardown vs FastAPI dep stack RuntimeError race"
    - "Pydantic Field(alias=...) bridges DB column names (arguments_json, result_json, from) to wire shape (args, result, from_)"
    - "populate_by_name=True on schemas with aliases lets ORM construction work via from_attributes while JSON serializer uses the alias"

key-files:
  created:
    - "services/backend/tests/test_admin_conversations_list.py — Wave 0 stub (populated 06-03)"
    - "services/backend/tests/test_admin_conversation_detail.py — Wave 0 stub (populated 06-03)"
    - "services/backend/tests/test_admin_agents.py — Wave 0 stub (populated 06-04)"
    - "services/backend/tests/test_admin_stats_overview.py — Wave 0 stub (populated 06-05)"
    - "services/backend/tests/test_admin_ws_conversation.py — Wave 0 stub (populated 06-06)"
    - "services/backend/tests/test_pubsub_bus_protocol.py — Wave 0 stub (populated 06-02)"
    - "services/backend/tests/test_admin_no_unauth.py — Wave 0 stub (populated 06-06)"
  modified:
    - "services/backend/pyproject.toml — added 2 dev deps + freezegun mypy override"
    - "services/backend/uv.lock — regenerated (5 new packages, +64 lines)"
    - "services/backend/tests/conftest.py — appended 10 new imports + 6 fixtures (lines 30-72 imports; lines ~225-393 fixtures)"
    - "services/backend/app/api/admin/schemas.py — appended 25 new BaseModel classes (28 total in file)"

key-decisions:
  - "Wave 0 stub format extended to Phase 6: same template as Phase 4 plan 04-01 — module docstring + populating-plan reference + single test_wave_0_stub function with pytest.skip"
  - "seed_chatkit_items fixture seeds a ChatKitThread row first to satisfy FK constraint chatkit_items.thread_id → chatkit_threads.id (plan-spec missed this; matches PgChatKitStore.save_thread-before-save_item ordering)"
  - "All 28 Pydantic models use ConfigDict(extra='forbid') for mass-assignment defense (CLAUDE.md hard requirement); response models that load from ORM rows additionally set from_attributes=True"
  - "Stats schema uses float | None for percentile metrics (Postgres percentile_cont returns Decimal via asyncpg per RESEARCH Pitfall F)"
  - "StatsRangeMeta + ComparisonPeriodMeta use Field(alias='from') because `from` is a Python reserved keyword; populate_by_name=True so handler can use either"

patterns-established:
  - "Phase 6 fixture seed pattern: direct ORM insert + session.add + session.flush (for FK ordering when needed) + session.commit; NO session.refresh() — established by Phase 3 test_auth_login.py and inherited by Phase 6 fixtures"
  - "Pydantic schema Field(alias=...) pattern for the column-name vs wire-name mismatch in ToolCallDetail (args/result aliased to arguments_json/result_json) — applies to any Phase 6+ schema with a similar mismatch"

requirements-completed: []  # Plan 06-01 is Wave 0 plumbing — no REST/WS/AUTH requirements complete here. Plans 06-02..06-06 will mark REST-01..REST-06, WS-01..WS-04, AUTH-05.

# Metrics
duration: 7min
completed: 2026-05-04
---

# Phase 6 Plan 1: Wave 0 Foundation Summary

**Phase 6 admin REST/WS test scaffolding: httpx-ws + freezegun dev deps, 6 fixtures (seed_conversation, seed_turns_and_tool_calls, seed_chatkit_items, valid_admin_jwt, expired_admin_jwt, unknown_admin_jwt), 7 Wave 0 test stubs, and 25 Pydantic schemas (28 total in admin/schemas.py) for the conversations / agents / stats / WS surfaces.**

## Performance

- **Duration:** ~7 min (3 commits across 7-min window)
- **Started:** 2026-05-04T17:35:41Z
- **Completed:** 2026-05-04T17:47:01Z
- **Tasks:** 3
- **Files modified:** 11 (4 modified, 7 created)

## Accomplishments

- httpx-ws==0.9.0 + freezegun==1.5.5 installed inside the backend container (Phase 6 D-50 / D-38), with freezegun.* mypy override mirroring the filetype.* / asyncpg.* override precedent
- 6 reusable conftest fixtures seed the 5 backend tables Phase 6 endpoints read (conversations, turns, tool_calls, chatkit_items, admin_users), so Plans 06-03..06-06 drop in REST tests with zero fixture boilerplate
- 7 Wave 0 stub files (test_admin_conversations_list, test_admin_conversation_detail, test_admin_agents, test_admin_stats_overview, test_admin_ws_conversation, test_pubsub_bus_protocol, test_admin_no_unauth) — each pytest.skips cleanly so the suite stays green while Wave 1+ replaces them in-place
- 25 Pydantic models cover the entire Phase 6 wire shape: conversation list (D-30 pagination), conversation detail (D-40 with embedded turns/tool_calls/chatkit_items), agents PATCH/GET surface (D-42..D-44), and the stats overview block (D-31..D-34, D-54..D-55) with comparison-period deltas
- Full backend suite remains green (194 passed + 8 skipped — 1 pre-existing skip + 7 new Wave 0 stub skips); zero regressions

## Task Commits

Each task was committed atomically (sequential mode, no worktree):

1. **Task 1: Add httpx-ws + freezegun dev deps and regen uv.lock** — `119c837` (chore)
2. **Task 2: Append 6 fixtures to conftest.py + create 7 Wave 0 stub files** — `a877ea7` (test)
3. **Task 3: Append 25 Pydantic schemas to app/api/admin/schemas.py** — `b5dedd2` (feat)

_(Final metadata commit captures STATE.md, ROADMAP.md, REQUIREMENTS.md, and this SUMMARY.md.)_

## Files Created/Modified

### Created (7 Wave 0 stubs — all tests/test_admin_*.py + tests/test_pubsub_bus_protocol.py)

- `services/backend/tests/test_admin_conversations_list.py` — Plan 06-03 contract for GET /api/admin/conversations
- `services/backend/tests/test_admin_conversation_detail.py` — Plan 06-03 contract for GET /api/admin/conversations/{id}
- `services/backend/tests/test_admin_agents.py` — Plan 06-04 contract for /api/admin/agents/* surface
- `services/backend/tests/test_admin_stats_overview.py` — Plan 06-05 contract for GET /api/admin/stats/overview
- `services/backend/tests/test_admin_ws_conversation.py` — Plan 06-06 contract for WS /api/admin/ws/conversations/{id}
- `services/backend/tests/test_pubsub_bus_protocol.py` — Plan 06-02 contract for ConversationBusProtocol surface (D-39)
- `services/backend/tests/test_admin_no_unauth.py` — Plan 06-06 contract for 401 inheritance on every Phase 6 REST endpoint

### Modified (4 files)

- `services/backend/pyproject.toml` — added `httpx-ws==0.9.0` + `freezegun==1.5.5` to `[project.optional-dependencies] dev`; appended `freezegun.*` mypy override block (no py.typed marker)
- `services/backend/uv.lock` — regenerated by `uv sync --extra dev`; +64 lines (5 new packages: freezegun, httpx-ws, python-dateutil, six, wsproto)
- `services/backend/tests/conftest.py` — added 10 new imports (sorted with existing per Ruff I001) + appended 6 fixtures
- `services/backend/app/api/admin/schemas.py` — added imports `Any`, `Literal`, `Field`; appended 25 new BaseModel classes (28 total in file)

## 6 New Fixtures (full signatures + brief docstring)

```python
@pytest_asyncio.fixture
async def seed_conversation(session: AsyncSession) -> Conversation:
    """Seed: 1 Conversation row. Returns the conv with .id populated.
    Direct ORM insert per RESEARCH §"Test Fixture Strategy Decision" — does NOT
    invoke PersistRunHooks (avoids Phase 5 surface coupling). NO session.refresh()
    per test_auth_login.py asyncpg-pool-teardown discipline."""

@pytest_asyncio.fixture
async def seed_turns_and_tool_calls(
    session: AsyncSession, seed_conversation: Conversation
) -> tuple[Conversation, list[Turn], list[ToolCall]]:
    """Seed: 1 conversation + 2 Turns + 1 ToolCall.
    Turn timings deterministic for stats percentile_cont assertions:
        turn1: duration_ms=12   (TriageAgent — short routing turn)
        turn2: duration_ms=3350 (OrderLookupAgent — long tool-using turn)
    p50 (median of [12, 3350]) ~= 1681; p95 ~= 3350. Plan 06-05 stats tests rely
    on these."""

@pytest_asyncio.fixture
async def seed_chatkit_items(
    session: AsyncSession, seed_conversation: Conversation
) -> list[ChatKitItem]:
    """Seed 2 ChatKit items (1 user + 1 assistant) for the same conversation.
    chatkit_items.thread_id is FK → chatkit_threads.id (NOT conversations.id),
    so the fixture seeds a ChatKitThread row first using the conversation id
    as the string PK (ARCHITECTURE §3.5: thread_id == str(conversation.id))."""

@pytest_asyncio.fixture
async def valid_admin_jwt(session: AsyncSession) -> str:
    """Mint a JWT for a freshly-seeded admin row.
    Returns the raw JWT string (NO 'Bearer ' prefix). Tests prepend:
        - 'Bearer ' for HTTP Authorization header
        - 'Bearer.' for WS Sec-WebSocket-Protocol subprotocol"""

@pytest_asyncio.fixture
async def expired_admin_jwt(session: AsyncSession) -> str:
    """JWT with exp 1 hour in the past. For WS auth-rejection test (close 1008)."""

@pytest_asyncio.fixture
async def unknown_admin_jwt() -> str:
    """JWT minted for a UUID with NO admin_users row.
    Tests the 'unknown admin' path of authenticate_ws (close 1008 'unknown admin').
    No DB row written; UUID never resolves on lookup."""
```

## 25 New Pydantic Schemas + Alias Map

### Conversation detail (5 models — REST-02 / D-40)

- `ToolCallDetail` — `args` ← alias `arguments_json`; `result` ← alias `result_json`; `populate_by_name=True` so ORM construction via from_attributes works while JSON serializer emits `args`/`result`
- `TurnDetail` — has `tool_calls: list[ToolCallDetail]` embedded
- `ChatKitItemSummary`
- `ConversationSummary` — `status: Literal["active", "ended"]` derived from `ended_at IS NULL`
- `ConversationDetailResponse` — same shape reused by WS snapshot frame's `data` field (D-37)

### Conversation list (2 models — REST-01 / D-30)

- `ConversationListItem`
- `ConversationListResponse` — `items + page + page_size + total + has_next` pagination

### Agents (3 models — REST-03/04 / D-42..D-44)

- `AgentConfigResponse`
- `AgentConfigUpdateRequest` — both fields optional; handler enforces "at least one"
- `AvailableModelsResponse`

### Stats (15 models — REST-05 / D-31..D-34, D-54..D-55)

- `KpiMetric`, `VolumeBucket`
- `LatencyByAgent`, `LatencyByTool`
- `TurnLatencyMetrics`, `ToolCallLatencyMetrics`, `LatencyMetrics`
- `ToolUsageRow`, `ToolUsageBreakdown`
- `DurationStats`
- `StatsRangeMeta` — `from_` ← alias `from`
- `ComparisonPeriodMeta` — `from_` ← alias `from`
- `StatsKpis`, `StatsVolume`, `StatsOverviewResponse` — top-level (`populate_by_name=True`)

### Alias mapping summary

| Schema | Field (Python) | Alias (wire) | Reason |
|--------|----------------|--------------|--------|
| `ToolCallDetail` | `args` | `arguments_json` | ToolCall column is named `arguments_json` |
| `ToolCallDetail` | `result` | `result_json` | ToolCall column is named `result_json` |
| `StatsRangeMeta` | `from_` | `from` | `from` is a Python reserved keyword |
| `ComparisonPeriodMeta` | `from_` | `from` | same |

## Test Counts

| | Before | After | Delta |
|---|---|---|---|
| `pytest --collect-only` | 195 | 202 | +7 |
| `pytest -q` passed | 194 | 194 | 0 |
| `pytest -q` skipped | 1 | 8 | +7 |

(The 1 pre-existing skip is unrelated to this plan; the +7 are all Wave 0 stubs that the downstream plans 06-02..06-06 will populate in-place.)

## Decisions Made

- **Wave 0 stub format:** continued the precedent established by Phase 4 plan 04-01 — module docstring states the populating plan in the FIRST line, single function `test_wave_0_stub` body is `pytest.skip("Wave 0 stub - populated in plan 06-XX")`. Wave 1+ replaces the skip line in place rather than rewriting the file.
- **Fixture decoupling from PersistRunHooks:** seed fixtures use direct ORM inserts (NOT `Runner.run_streamed` + hooks) per RESEARCH §"Test Fixture Strategy Decision" — this avoids Phase 5 surface coupling and gives Plan 06-05's stats tests deterministic input timings for percentile_cont assertions.
- **Schema field types — `float | None` for percentiles:** `LatencyByAgent`, `LatencyByTool`, `KpiMetric.{current,previous,delta_pct}`, `DurationStats.*` all use `float | None` per RESEARCH §"Pitfall F: percentile_cont Returns Decimal" — Postgres `percentile_cont(...)` over an `Integer` column returns Postgres `numeric` → asyncpg `Decimal`. Repos cast to `float` Python-side; schema accepts the cast.
- **`extra='forbid'` everywhere:** every new Pydantic model has `model_config = ConfigDict(extra="forbid")` (CLAUDE.md hard requirement + Phase 3 D-10 precedent). PATCH bodies with stray fields will return 422; mass-assignment defense lives at the schema layer.
- **Final commit holds all metadata:** STATE.md and ROADMAP.md updates batched into a single docs(06-01) commit, NOT touched mid-plan (sequential-mode invariant).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Settings module path wrong in plan-spec**
- **Found during:** Task 2 (conftest.py imports)
- **Issue:** Plan-spec said `from app.config import settings`, but the actual settings module is `app/settings.py` (verified by existing `tests/test_auth_me.py:24` and `app/auth/jwt.py:25` which both use `from app.settings import settings`).
- **Fix:** Used `from app.settings import settings` in conftest.py.
- **Files modified:** `services/backend/tests/conftest.py`
- **Verification:** `expired_admin_jwt` fixture uses `settings.jwt_secret.get_secret_value()` and pytest discovery succeeds (`pytest --fixtures` shows the fixture).
- **Committed in:** `a877ea7` (Task 2 commit)

**2. [Rule 3 - Blocking] `seed_chatkit_items` needed a `ChatKitThread` row to satisfy FK constraint**
- **Found during:** Task 2 (fixture creation)
- **Issue:** Plan-spec fixture body inserts ChatKitItem rows directly with `thread_id=str(seed_conversation.id)`, but `chatkit_items.thread_id` is a ForeignKey to `chatkit_threads.id` (NOT `conversations.id`). Inserting an item without first inserting the matching thread row would raise a FK violation. Production-side `PgChatKitStore.save_thread()` always runs before `save_item()` (Plan 04-05 contract).
- **Fix:** Added a `ChatKitThread(id=str(seed_conversation.id), user_id="user_test", data={"id": ..., "title": None})` insert before the items inside the `seed_chatkit_items` fixture. Mirrors the production save_thread→save_item ordering invariant. Also imported `ChatKitThread` at the top of conftest.py.
- **Files modified:** `services/backend/tests/conftest.py`
- **Verification:** Fixture is discoverable via `pytest --fixtures`; downstream tests can request `seed_chatkit_items` without FK errors.
- **Committed in:** `a877ea7` (Task 2 commit)

**3. [Rule 1 - Bug / Lint] F811 `tool_call` variable shadowing module import**
- **Found during:** Task 2 (Ruff lint after fixture write)
- **Issue:** Ruff F811 fired because `seed_turns_and_tool_calls` declared a local variable `tool_call = ToolCall(...)` while the file's top-of-file `from app.persistence.models import ... tool_call ...` import (registered with Base.metadata) shadowed.
- **Fix:** Renamed local variable to `tc`. Added a comment explaining the F811-avoidance rationale so future plans don't re-introduce the shadow.
- **Files modified:** `services/backend/tests/conftest.py`
- **Verification:** `uv run ruff check --no-cache tests/conftest.py` passes; pytest still discovers the fixture and the returned tuple shape stays `(Conversation, list[Turn], list[ToolCall])`.
- **Committed in:** `a877ea7` (Task 2 commit)

**4. [Rule 1 - Lint] E501 long lines in `seed_chatkit_items` data literal + `test_admin_no_unauth.py` docstring**
- **Found during:** Task 2 (Ruff lint)
- **Issue:** Two `data={...}` dict literals in `seed_chatkit_items` exceeded the project's 100-char line length, and `test_admin_no_unauth.py`'s module docstring (Phase 6 description) similarly went past 100 chars on line 1.
- **Fix:** Wrapped both data literals across multiple lines with the dict opening on its own line; rewrote `test_admin_no_unauth.py` first docstring line to "401-inheritance tests for every Phase 6 REST endpoint — Phase 6 Plan 06-06 contract." (under 100 chars).
- **Files modified:** `services/backend/tests/conftest.py`, `services/backend/tests/test_admin_no_unauth.py`
- **Verification:** Ruff lint clean (`uv run ruff check --no-cache` exits 0).
- **Committed in:** `a877ea7` (Task 2 commit)

**5. [Rule 1 - Documentation Correction] Plan-spec count off-by-one (24 stated, 25 enumerated)**
- **Found during:** Task 3 (verification of acceptance criterion `grep ... returns 27`)
- **Issue:** Plan-spec text says "24 new" Phase 6 BaseModel classes / "27 total in file" but the plan's own enumerated code block lists 25 names (5 conversation detail + 2 list + 3 agents + 15 stats = 25). Implementing the plan's code block exactly produces 28 total BaseModel classes (3 Phase 3 + 25 Phase 6), not 27.
- **Fix:** Implemented the plan's explicit code block exactly (the source of truth) — 25 new Phase 6 models / 28 total. The plan's "24 / 27 total" was a counting error in the plan's prose, not in the code block.
- **Files modified:** `services/backend/app/api/admin/schemas.py`
- **Verification:** `grep -v '^#' services/backend/app/api/admin/schemas.py | grep -cE '^class [A-Z][A-Za-z]+\(BaseModel\):'` returns `28`. Plan-text-derived gate would have returned `27`; reality returns `28` because Phase 6 schemas as enumerated in the plan code block total 25 (not 24). Acceptance criterion `extra="forbid"` count returns `27` because `ToolCallDetail` uses a multi-line `ConfigDict` whose `extra="forbid"` falls on a separate line (regex matches single-line definitions only) — every model still has the flag set. mypy + ruff + pytest all green.
- **Committed in:** `b5dedd2` (Task 3 commit). Documented in commit body.

---

**Total deviations:** 5 auto-fixed (3 Rule 1 — 1 lint shadow + 1 lint long-line + 1 doc count correction; 2 Rule 3 — settings path + chatkit_items FK ordering)
**Impact on plan:** All deviations were necessary for correctness (FK constraint), portability (correct settings module path), or lint compliance (ruff E501/F811 block pre-commit). No scope creep — every deviation stayed inside the same files the plan listed in `files_modified`.

## Issues Encountered

- **Container-side TOML parse error after pyproject.toml edit:** `uv sync` initially failed with `TOML parse error at line 78, column 2` because macOS Docker Desktop overlay-fs hadn't refreshed the container's view of `pyproject.toml`. Resolved per the documented Phase 4 plan 04-06 fix: `docker compose restart backend` to re-bind the inode. After restart, `uv sync --extra dev` succeeded and installed both new deps + 3 transitive deps.
- **`make` automation friction (ruff/mypy cache):** running `uv run ruff check ...` or `uv run mypy ...` inside the container directly hit `/app/.ruff_cache` or `/app/.mypy_cache` permission errors (non-root container user can't write to /app). Workaround: `--no-cache` for ruff and `--cache-dir=/tmp/mypy-cache` for mypy. Pre-existing infra issue; flagged for Phase 8 docker-hardening.

## User Setup Required

None — no external service configuration required. Both new deps are pure-Python wheels installed via `uv sync` from PyPI inside the backend container.

## Next Phase Readiness

- **Plans 06-02..06-06 unblocked.** All Wave 0 contracts (deps, fixtures, schemas, stub files) are in place; downstream plans drop in their handler/repo/test code without re-doing fixture or schema work.
- **No blockers** for the next plan in this phase. Plan 06-02 (the `ConversationBusProtocol` Protocol class + bus tests) can begin immediately — its stub file `tests/test_pubsub_bus_protocol.py` is already in place and skips cleanly.
- **STATE.md / ROADMAP.md** updated by the final metadata commit (sequential-mode discipline; mid-plan tracking files were never touched).

## Self-Check: PASSED

Verified all created files exist:
- `services/backend/tests/test_admin_conversations_list.py` — FOUND
- `services/backend/tests/test_admin_conversation_detail.py` — FOUND
- `services/backend/tests/test_admin_agents.py` — FOUND
- `services/backend/tests/test_admin_stats_overview.py` — FOUND
- `services/backend/tests/test_admin_ws_conversation.py` — FOUND
- `services/backend/tests/test_pubsub_bus_protocol.py` — FOUND
- `services/backend/tests/test_admin_no_unauth.py` — FOUND

Verified all commits exist (`git log --oneline --all | grep -q <hash>`):
- `119c837` (Task 1) — FOUND
- `a877ea7` (Task 2) — FOUND
- `b5dedd2` (Task 3) — FOUND

Verified key signature checks:
- `httpx-ws==0.9.0` and `freezegun==1.5.5` in `services/backend/pyproject.toml` (each appears exactly once)
- `freezegun.*` mypy override in `services/backend/pyproject.toml` (one new override block appended)
- 6 fixtures discoverable via `pytest --fixtures` (seed_conversation, seed_turns_and_tool_calls, seed_chatkit_items, valid_admin_jwt, expired_admin_jwt, unknown_admin_jwt)
- 7 stub files all contain `pytest.skip("Wave 0 stub - populated in plan 06-XX")`
- 28 BaseModel classes in `services/backend/app/api/admin/schemas.py` (3 Phase 3 + 25 Phase 6); every model uses `extra="forbid"`
- ToolCallDetail.model_fields['args'].alias == 'arguments_json' (verified at runtime)
- Field(alias="from") count == 2 (StatsRangeMeta + ComparisonPeriodMeta)
- Full backend suite: 194 passed + 8 skipped (1 pre-existing + 7 new Wave 0 stubs); zero regressions

---
*Phase: 06-admin-rest-websocket-live-stream*
*Plan: 01 (Wave 0 foundation)*
*Completed: 2026-05-04*
