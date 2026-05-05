---
phase: 07-frontends-user-chat-admin-panel
plan: 08
subsystem: api
tags: [stats, dashboard, sparklines, postgres, percentile_cont, pydantic-v2, sqlalchemy-2.0, typescript-types, d-24, pitfall-f]

requires:
  - phase: 07-frontends-user-chat-admin-panel
    provides: 07-06 declared `kpi_sparklines?` optional in admin types/api.ts (forward-declared for this plan)
  - phase: 06-admin-rest-websocket-live-stream
    provides: D-31 single /stats/overview contract + D-32 percentile_cont pattern + D-54 date_trunc bucket alignment

provides:
  - "GET /api/admin/stats/overview now returns `kpi_sparklines` with 6 keyed bucket arrays (D-24 reconciliation option (a))"
  - "SparklineBucket Pydantic model — distinct from VolumeBucket because percentile_cont + AVG return float, not int"
  - "KpiSparklines model with 6 series: total_conversations, total_messages, avg_messages_per_conversation, avg_duration_ms, p50_turn_latency_ms, p95_turn_latency_ms"
  - "StatsRepo._kpi_sparklines() helper — 6 SQL queries sharing date_trunc(:gran, ts) bucket alignment with volume.buckets, all org_id filtered (ADR 0001)"
  - "FE types/api.ts SparklineBucket + KpiSparklines exported types; kpi_sparklines on StatsOverviewResponse flipped from optional `?` to required"
  - "Pitfall F (Decimal-not-JSON-serializable) regression guard — 4 sparkline series carrying percentile_cont/AVG values pass through `_to_float` at the repo boundary"

affects: [07-09, 07-10, 07-11, 07-12, 07-13, 07-14, 07-15, 07-16, 07-17]

tech-stack:
  added: []
  patterns:
    - "Sparkline-vs-Volume bucket model split — VolumeBucket(t, count: int) for the existing volume series, SparklineBucket(t, value: float | None) for percentile_cont + AVG aggregations. Future bucket-shaped additions follow the same split when value type differs"
    - "_kpi_sparklines() helper composition — single private method runs all 6 queries (vs inline in overview()). Mirrors the latency/tool-usage block organization pattern from plan 06-05"
    - "ended_at IS NOT NULL filter inline in the avg_duration_ms sparkline SQL — empty buckets naturally drop from the GROUP BY result. Test asserts either omission OR value=None (both shapes acceptable)"
    - "LEFT OUTER JOIN turn_count subquery for avg_messages_per_conversation — conversations with zero turns contribute turn_count=0 to the AVG (vs being excluded), matching the KPI tile's 'avg over all convs in window' semantics"

key-files:
  created:
    - .planning/phases/07-frontends-user-chat-admin-panel/07-08-SUMMARY.md
  modified:
    - services/backend/app/api/admin/schemas.py
    - services/backend/app/persistence/repos/stats.py
    - services/backend/tests/test_admin_stats_overview.py
    - services/admin-frontend/src/types/api.ts

key-decisions:
  - "Test file path uses tests/test_admin_stats_overview.py (Phase 6 disk reality), NOT tests/api/admin/test_stats.py (plan-spec path that doesn't exist) — Rule 3 deviation; documented below"
  - "SparklineBucket is a NEW model sibling to VolumeBucket rather than extending VolumeBucket — preserves Phase 6 D-31 contract byte-for-byte (volume.buckets[].count stays int, no schema-level value-vs-count ambiguity)"
  - "Single private helper _kpi_sparklines() with 6 inline SQL queries (no shared CTE) — researcher's discretion per plan-spec; 6 queries under ~5ms each beat the cross-query CTE complexity"
  - "avg_messages_per_conversation uses LEFT OUTER JOIN through turn_count subquery so zero-turn conversations contribute turn_count=0 to the AVG (matches KPI tile semantics)"

patterns-established:
  - "When a Phase 6/7 stats series carries float values (percentile_cont, AVG), use SparklineBucket — NOT VolumeBucket"
  - "Backend test path discovery: tests/test_<feature>.py is the actual flat layout; plan-spec path strings referencing tests/api/admin/<file>.py are obsolete from a previous file-tree organization that never landed"

requirements-completed: [DASH-01]

duration: ~70min
completed: 2026-05-05
---

# Phase 07 Plan 08: KPI Sparklines Backend Extension Summary

**6 bucketed KPI series shipped via GET /api/admin/stats/overview per D-24 — sparkline data sourcing reconciliation option (a) implemented with one SparklineBucket model + one KpiSparklines model + one StatsRepo._kpi_sparklines() helper. Backend suite 257 passed (+4 new tests, zero regressions); FE types/api.ts kpi_sparklines field flipped from optional `?` to required so 07-09 Dashboard plan can rely on the data without optional-chain noise.**

## Performance

- **Duration:** ~70 min (Task 1 RED + Task 1 GREEN + Task 2 + verification)
- **Started:** 2026-05-05T08:13:00Z (worktree setup + read-first)
- **Completed:** 2026-05-05T08:21:48Z (final FE test run)
- **Tasks:** 2/2 (Task 1 TDD RED→GREEN, Task 2 type tightening)
- **Files modified:** 4 (3 backend, 1 FE)
- **Commits:** 3 task commits + 1 metadata commit (this SUMMARY)

## Accomplishments

- 6 KPI sparkline series live in `GET /api/admin/stats/overview`. Each series is a `list[SparklineBucket]` keyed by `date_trunc(:gran, <ts column>)` so bucket times align byte-for-byte with the existing `volume.buckets` for the same window.
- New `SparklineBucket` Pydantic model preserves the Phase 6 `VolumeBucket` contract byte-for-byte (`count: int` stays int) while introducing a parallel `value: float | None` shape for percentile_cont and AVG aggregations.
- New `KpiSparklines` Pydantic model bundles all 6 series under one wire field; `extra="forbid"` keeps the FE-side hand-written types in lockstep.
- `StatsRepo._kpi_sparklines()` helper added to keep `overview()` readable — 6 SQL queries (one per series), all org_id-filtered (ADR 0001), Pitfall F float-cast applied to all percentile_cont and AVG rows.
- FE `services/admin-frontend/src/types/api.ts` now exports `SparklineBucket` + `KpiSparklines` types; `StatsOverviewResponse.kpi_sparklines` field flipped from optional `?` to required so 07-09's Dashboard can consume without `?.` noise.
- 4 new backend tests (extending the existing `test_admin_stats_overview.py` file): `test_overview_kpi_sparklines_total_conversations_matches_volume`, `..._total_messages_bucketed_correctly`, `..._p50_returns_float_not_decimal` (Pitfall F regression guard), `..._avg_duration_null_for_active_only_window`. The existing `test_overview_shape_24h` was extended in lockstep to assert the new top-level key + 6-series shape.

## Task Commits

Each task was committed atomically:

1. **Task 1 RED: Add failing kpi_sparklines tests for D-24 reconciliation** — `42506f2` (test)
2. **Task 1 GREEN: Implement kpi_sparklines for /api/admin/stats/overview (D-24)** — `d0e8579` (feat)
3. **Task 2: Flip kpi_sparklines from optional to required in admin types** — `f607d48` (feat)

**Plan metadata:** this SUMMARY commit (next, in worktree).

## Files Created/Modified

### Created

- `.planning/phases/07-frontends-user-chat-admin-panel/07-08-SUMMARY.md` — this file.

### Modified

- `services/backend/app/api/admin/schemas.py` — added `SparklineBucket` and `KpiSparklines` BaseModel classes (after `VolumeBucket`, before `LatencyByAgent`); added `kpi_sparklines: KpiSparklines` field to `StatsOverviewResponse` as the trailing field. `extra="forbid"` count: 28 → 30 (+2 for the two new BaseModels).
- `services/backend/app/persistence/repos/stats.py` — added `KpiSparklines, SparklineBucket` to the imports; extended the module docstring with the plan 07-08 mention; added the `StatsRepo._kpi_sparklines(cur_from, cur_to, gran) -> KpiSparklines` helper method (6 SQL queries inside, all org_id-filtered + Pitfall F float-cast applied to percentile_cont and AVG); wired the helper invocation `sparklines = await self._kpi_sparklines(cur_from, cur_to, gran)` into `overview()` after the durations block; passed `kpi_sparklines=sparklines` as the trailing constructor argument to `StatsOverviewResponse(...)`.
- `services/backend/tests/test_admin_stats_overview.py` — extended the module docstring with the kpi_sparklines coverage notes; extended `test_overview_shape_24h` to assert the `kpi_sparklines` top-level key + 6-series structure + per-bucket `{t, value}` shape; added 4 new tests covering the behaviour-spec items in the plan (matches-volume, bucketed-correctly, returns-float-not-decimal, null-for-active-only).
- `services/admin-frontend/src/types/api.ts` — added two new exported types `SparklineBucket = { t: string; value: number | null }` and `KpiSparklines = { ... }` (mirrors the 6 backend keys); replaced the optional `kpi_sparklines?: { ... }` block on `StatsOverviewResponse` with the required `kpi_sparklines: KpiSparklines` field; updated the JSDoc comment from "Added by Phase 7 plan 07-08" to "Required after Phase 7 plan 07-08 (D-24)".

## Decisions Made

- **Test file path used `tests/test_admin_stats_overview.py` (the disk reality) instead of the plan-spec's `tests/api/admin/test_stats.py` (which does not exist on disk).** The Phase 6 plan 06-05 SUMMARY committed the stats tests at the flat-layout path; the plan-spec text appears to be a remnant of an alternate test-tree shape that never landed. Tracked as Rule 3 deviation below.
- **`SparklineBucket` is a NEW model sibling to `VolumeBucket` rather than extending `VolumeBucket`.** Plan-spec interfaces block discussed both options; the researcher's note already preferred the NEW-model approach (preserves Phase 6 D-31 contract byte-for-byte; `volume.buckets[].count` stays `int`; no schema-level value-vs-count ambiguity for downstream consumers). Followed.
- **Single private helper `_kpi_sparklines()` with 6 inline SQL queries (no shared CTE).** Researcher's discretion per the plan-spec ("6 SQL queries OR one batched method computing all 6 — whichever is cleaner"). 6 separate `select(...)` statements stay individually readable + each query is a self-contained ADR 0001 audit unit. CTE batching was considered but rejected: the 4 different ts-column sources (`Conversation.created_at` for series 1+3+4 vs `Turn.started_at` for series 2+5+6) would force a UNION-ALL pattern that obscures the per-series WHERE clauses (especially the `ended_at IS NOT NULL` for series 4).
- **`avg_messages_per_conversation` uses `LEFT OUTER JOIN` through a `turn_count` subquery so conversations with zero turns contribute `turn_count=0` to the AVG.** Matches the KPI tile's "avg over all convs in window" semantics — a conv with no turns is still a conv, and "avg messages" should drop accordingly. The alternative (INNER JOIN) would silently drop zero-turn convs from the average, which would inflate the per-bucket value during demo runs where the user just lands and hasn't sent a message yet.
- **Used the existing flat `tests/test_admin_stats_overview.py` file (extending it inline) rather than introducing `tests/api/admin/test_stats.py`.** Plan-spec phrasing "extending the Phase 6 test cases" maps cleanly to inline extension; introducing the nested directory + test path would have caused dual-location test discovery for stats coverage, which is exactly the kind of dead-test-files trap to avoid.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 — Blocking / Wrong Path] Test file path mismatch with disk reality**

- **Found during:** Task 1 RED (read-first phase, locating `tests/api/admin/test_stats.py`).
- **Issue:** The plan's `<files>` block and `<read_first>` block reference `services/backend/tests/api/admin/test_stats.py`, but that path does NOT exist on disk. The actual stats-test file shipped in Phase 6 plan 06-05 is `services/backend/tests/test_admin_stats_overview.py` (flat layout per Phase 3+ conftest). The `tests/api/admin/` directory itself does not exist. Following the plan literally would have created a brand-new test file in a brand-new directory, leaving the existing 10 stats tests un-extended and hiding the new sparkline tests under a path no one looks at.
- **Fix:** Edited the existing `tests/test_admin_stats_overview.py` file in place — extended the module docstring, extended `test_overview_shape_24h`, appended 4 new sparkline tests at the bottom under a "Phase 7 Plan 07-08" comment block. Same effective coverage shape the plan-spec intended (existing tests still pass + 4 new tests added), without orphaning the existing tests.
- **Files modified:** `services/backend/tests/test_admin_stats_overview.py`.
- **Verification:** `docker compose exec -T backend uv run pytest tests/test_admin_stats_overview.py -v` reports 14 passed (10 baseline + 4 new). Full backend suite reports 257 passed + 1 skipped (was 253 + 1 baseline; +4 new, zero regressions).
- **Committed in:** `42506f2` (RED) + `d0e8579` (GREEN) — folded into the TDD task commits, no separate Rule 3 commit needed because the path correction is part of the test edits themselves.

---

**Total deviations:** 1 auto-fixed (1 blocking path mismatch).

**Impact on plan:** Single Rule 3 fix is a path-vs-disk-reality reconciliation, not a behaviour change. All plan acceptance criteria still hold under the disk-reality path. Future plans editing stats tests should reference `tests/test_admin_stats_overview.py` directly (logged in `patterns-established`).

## Issues Encountered

- **Backend container ruff cache permission denied (out of scope, not a 07-08 regression).** `docker compose exec -T backend uv run ruff check ...` fails with `Failed to initialize cache at /app/.ruff_cache: Permission denied (os error 13)`. Worked around with `--no-cache`; ruff reports clean. Same class of cache-permission issue affects mypy (`/app/.mypy_cache`); worked around with `--cache-dir /tmp/mypy_cache` and mypy reports `Success: no issues found in 2 source files`. Pre-existing infra issue documented for Phase 8 docker-hardening (DEPL-04); does NOT block this plan's verification because both tools' actual checks pass once the cache path is redirected.
- **No new test seeds collide with existing fixtures.** Each new sparkline test uses its own conversation/turn seeds in distinct hour-buckets; the existing seeded `seed_turns_and_tool_calls` fixture (used only by `test_tool_usage_shape`) was not touched. The `_truncate_all` per-test isolation in `tests/conftest.py` keeps the new tests independent.
- **No dual-write coordination race in worktree mirroring.** The worktree-edit-then-mirror-to-main-repo pattern was used for all 4 modified files; tests ran against the main repo's container with the latest content; commits landed in the worktree's git history. Self-check below verifies both the worktree commits and the main-repo file states.

## User Setup Required

None — this plan is a pure backend additive change + a FE type tightening. No `.env` edits, no migrations, no external service config. The new `kpi_sparklines` field appears automatically once the `services/backend` container is restarted (FastAPI hot-reload via `--reload-dir /app/app` should pick up the schemas.py + stats.py edits without a manual restart, but a `docker compose restart backend` is a safe one-liner if a sanity check is wanted).

## Next Phase Readiness

- **DASH-01 advanced.** KPI tile data source is now complete (volumes per Phase 6 + sparklines per this plan).
- **07-09 (Dashboard) drops in clean.** `StatsOverviewResponse.kpi_sparklines` is required (no `?` chain), `KpiSparklines` and `SparklineBucket` types are exported from `types/api.ts`. Recharts `<Sparkline>`-equivalent (probably `<LineChart>` with hidden axes per RESEARCH §"Sparkline rendering") can map directly over `series.map(b => ({ x: b.t, y: b.value }))`.
- **D-24 reconciliation locked.** Backend option (a) shipped; option (c) parallel endpoint never materialised; option (b) scope-down explicitly avoided.
- **Pitfall F regression guard in place.** `test_overview_kpi_sparklines_p50_returns_float_not_decimal` will catch any future contributor who adds a percentile_cont (or AVG) series without applying `_to_float`.
- **No blockers** for any subsequent admin-FE plan. The deferred-items.md from 07-06 (DEF-07-06-01 lint config gap) is unaffected.

## Self-Check: PASSED

Created files exist:

- `.planning/phases/07-frontends-user-chat-admin-panel/07-08-SUMMARY.md` — FOUND (this file, in worktree).

Modified files have intended content (worktree + main repo mirror):

- `services/backend/app/api/admin/schemas.py` — `class SparklineBucket` (FOUND), `class KpiSparklines` (FOUND), `kpi_sparklines: KpiSparklines` (FOUND, required, no `Optional`/no default).
- `services/backend/app/persistence/repos/stats.py` — `_kpi_sparklines` helper (FOUND), `kpi_sparklines=sparklines` in `StatsOverviewResponse(...)` constructor (FOUND).
- `services/backend/tests/test_admin_stats_overview.py` — 4 new test functions (FOUND), extended `test_overview_shape_24h` asserting `kpi_sparklines` key (FOUND).
- `services/admin-frontend/src/types/api.ts` — `type SparklineBucket` (FOUND), `type KpiSparklines` (FOUND), no `kpi_sparklines?` (verified via grep: 0 matches; required field present).

Commits exist (worktree git log):

- `42506f2` (Task 1 RED) — FOUND.
- `d0e8579` (Task 1 GREEN) — FOUND.
- `f607d48` (Task 2 type flip) — FOUND.

Verification gates (from plan §<verify>):

- `grep -c "class KpiSparklines" services/backend/app/api/admin/schemas.py` = 1 — PASS.
- `grep -c "class SparklineBucket" services/backend/app/api/admin/schemas.py` = 1 — PASS.
- `grep -c "kpi_sparklines: KpiSparklines" services/backend/app/api/admin/schemas.py` = 1 — PASS.
- `grep -c "_kpi_sparklines\|kpi_sparklines" services/backend/app/persistence/repos/stats.py` = 6 — PASS.
- `grep -c "type SparklineBucket" services/admin-frontend/src/types/api.ts` = 1 — PASS.
- `grep -c "type KpiSparklines" services/admin-frontend/src/types/api.ts` = 1 — PASS.
- `! grep -E "kpi_sparklines\?" services/admin-frontend/src/types/api.ts` — PASS (no optional `?` left).
- `extra="forbid"` count in schemas.py = 30 (was 28; +2 for `SparklineBucket` + `KpiSparklines`) — PASS.
- `docker compose exec -T backend uv run pytest tests/test_admin_stats_overview.py -v` = 14 passed — PASS.
- `docker compose exec -T backend uv run pytest` = 257 passed + 1 skipped (was 253 + 1; +4 new) — PASS.
- `docker compose exec -T admin-frontend npm run build` = exits 0, 364KB JS / 59KB CSS gzipped — PASS.
- `docker compose exec -T admin-frontend npm run test` = 20 passed (matches 07-06 baseline; this plan is additive, no test changes) — PASS.

---
*Phase: 07-frontends-user-chat-admin-panel*
*Plan: 08*
*Completed: 2026-05-05*
