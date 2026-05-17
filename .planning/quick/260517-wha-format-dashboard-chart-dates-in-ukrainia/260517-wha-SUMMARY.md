---
phase: quick-260517-wha
plan: 01
subsystem: ui
tags: [admin-frontend, recharts, date-fns, dashboard, vitest, jsdom]

# Dependency graph
requires:
  - phase: 07-admin-frontend
    provides: VolumeChart + LatencyChart components; Home.tsx dashboard layout; useDashboardRange granularity hook; existing formatDateTime / formatDuration helpers in lib/format.ts
provides:
  - formatBucketTick(iso, "hour" | "day") helper — compact HH:mm or dd.MM tick label
  - formatBucketTooltip — chart-consumer-facing alias of formatDateTime (HH:mm dd.MM.yyyy)
  - VolumeChart + LatencyChart now require a `granularity: "hour" | "day"` prop and wire it into XAxis.tickFormatter + Tooltip.labelFormatter
  - Home.tsx passes query.data.range.granularity to both chart call sites
  - Two new render tests proving formatted ticks (not raw ISO) reach the SVG
affects: [admin-frontend, dashboard, future-chart-components]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Mock ResponsiveContainer + stub ResizeObserver pattern for Recharts/jsdom tick-text assertions (mirrors ToolUsageChart.test.tsx)"
    - "Recharts Tooltip labelFormatter narrows label via typeof === 'string' before formatting — satisfies ReactNode-typed callback signature without losing type safety"

key-files:
  created:
    - services/admin-frontend/src/components/dashboard/__tests__/VolumeChart.test.tsx
    - services/admin-frontend/src/components/dashboard/__tests__/LatencyChart.test.tsx
  modified:
    - services/admin-frontend/src/lib/format.ts
    - services/admin-frontend/src/lib/__tests__/format.test.ts
    - services/admin-frontend/src/components/dashboard/VolumeChart.tsx
    - services/admin-frontend/src/components/dashboard/LatencyChart.tsx
    - services/admin-frontend/src/pages/Dashboard/Home.tsx

key-decisions:
  - "Added formatBucketTooltip as a thin alias of formatDateTime (rather than reusing formatDateTime directly in chart code) so the chart layer has its own swap point if the tooltip format ever diverges from the row format."
  - "labelFormatter callback parameter typed as Recharts' ReactNode (default) and narrowed at runtime via typeof === 'string'; the type-narrowed branch calls formatBucketTooltip, otherwise returns the label unchanged. This avoids a type-only `as string` cast while still matching Recharts' callback signature."
  - "Render tests use the same ResponsiveContainer mock + ResizeObserver stub pattern as ToolUsageChart.test.tsx (synchronous query, not async findByText). The plan-spec sketched async findByText with a real ResponsiveContainer + fixed-size wrapper — but the existing repo already had a working synchronous pattern that doesn't depend on layout-timing flakiness. Reusing it keeps the suite homogeneous."

patterns-established:
  - "Chart consumers that need granularity-aware X-axis labels accept a required `granularity: \"hour\" | \"day\"` prop and pass it into XAxis.tickFormatter via formatBucketTick. Future time-bucket charts in the admin dashboard should follow the same shape (and the existing `granularity` field on StatsRangeMeta gives them the value for free)."
  - "Vitest tests that depend on TZ for deterministic literal date matching must be run with `TZ=UTC`. The existing formatDateTime test already relied on this convention; new helper tests follow the same."

requirements-completed: [quick-260517-wha]

# Metrics
duration: 5min
completed: 2026-05-17
---

# quick-260517-wha: Format dashboard chart dates summary

**VolumeChart + LatencyChart now render compact HH:mm / dd.MM X-axis ticks (granularity-aware) and HH:mm dd.MM.yyyy tooltip labels via two new helpers in lib/format.ts — consistent with formatDateTime everywhere else in the admin UI.**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-05-17T20:30:21Z (first commit)
- **Completed:** 2026-05-17T20:35:07Z (last commit)
- **Tasks:** 2 (split across 3 atomic commits — TDD test → feat → feat)
- **Files modified:** 5 (2 created, 3 modified, 2 test files updated)

## Accomplishments

- Added `formatBucketTick(iso, "hour" | "day")` and `formatBucketTooltip` helpers in `services/admin-frontend/src/lib/format.ts`. Both are additive; `formatDateTime` and `formatDuration` are untouched (covered by existing tests).
- Made `granularity: "hour" | "day"` a required prop on `VolumeChart` and `LatencyChart`. `<XAxis>` now uses `tickFormatter` → compact `HH:mm` or `dd.MM`; `<Tooltip>` uses `labelFormatter` → `HH:mm dd.MM.yyyy` (same shape as `formatDateTime`).
- `Home.tsx` passes `query.data.range.granularity` to both chart call sites — required-prop discipline ensures missed call sites would be compile errors.
- Added render tests for both charts asserting the formatted tick text appears in the SVG and the raw ISO string does not.
- Added unit tests for the two new helpers covering hour, day, midnight, and non-May-month edges.

## Task Commits

Each task was committed atomically:

1. **Task 1 RED — failing tests for formatBucketTick + formatBucketTooltip** — `841ca8f` (test)
2. **Task 1 GREEN — formatBucketTick + formatBucketTooltip implementation** — `9981285` (feat)
3. **Task 2 — granularity prop + tickFormatter + labelFormatter + render tests + Home.tsx wiring** — `9da8e1d` (feat)

_Task 2 packs the chart-component edits, the new render tests, and the Home.tsx call-site updates into one atomic commit because the tests reference the new `granularity` prop the chart edits introduce; splitting them would leave the repo in a non-compiling state at the test-only commit._

## Files Created/Modified

- `services/admin-frontend/src/lib/format.ts` — Appended `formatBucketTick` and `formatBucketTooltip`. Existing `formatDateTime` and `formatDuration` untouched.
- `services/admin-frontend/src/lib/__tests__/format.test.ts` — Added two new `describe` blocks (4 + 2 cases). The two existing `describe` blocks for `formatDateTime` / `formatDuration` are unchanged.
- `services/admin-frontend/src/components/dashboard/VolumeChart.tsx` — Added required `granularity` prop, `tickFormatter` on `<XAxis>`, `labelFormatter` on `<Tooltip>`. One-line header-comment note added.
- `services/admin-frontend/src/components/dashboard/LatencyChart.tsx` — Same shape as VolumeChart.
- `services/admin-frontend/src/components/dashboard/__tests__/VolumeChart.test.tsx` — New. Two cases (hour, day) using the existing ResponsiveContainer-mock pattern.
- `services/admin-frontend/src/components/dashboard/__tests__/LatencyChart.test.tsx` — New. Same shape as VolumeChart.test.tsx.
- `services/admin-frontend/src/pages/Dashboard/Home.tsx` — Two call-site edits adding `granularity={query.data.range.granularity}` (and the non-null variant in the latency IIFE). No other Home.tsx changes.

## Decisions Made

- **Test pattern: synchronous Recharts mock vs. plan-spec's async findByText.** The plan sketched an async render-test using `findByText` inside a real `<ResponsiveContainer>` wrapped in a fixed-size `<div>`. The repo already has a working pattern in `ToolUsageChart.test.tsx`: mock `recharts.ResponsiveContainer` to render at fixed dimensions and assert synchronously via `querySelectorAll(".recharts-cartesian-axis-tick-value tspan")`. Adopted the synchronous form to keep the suite homogeneous and avoid layout-timing flakiness in jsdom. Plan acknowledges either form is acceptable (`<action>` step 4 fallback note).
- **Tooltip `labelFormatter` typing.** Recharts types the callback's first argument as `ReactNode` (because the label can be undefined for non-categorical axes). The straight `(label: string) =>` form fails `tsc --noEmit`. Resolved by accepting the default-typed `label` and narrowing via `typeof label === "string"` — passes type-check without `as` casts.
- **TDD split for Task 2.** Plan's Task 2 was marked `tdd="true"`. Wrote the chart render tests first to confirm they failed against the unchanged charts (RED — they did: raw ISO appears in tick labels). Implemented the chart edits + Home.tsx wiring to flip GREEN. Committed as one atomic commit rather than RED+GREEN because the test file references the new `granularity` prop, so a test-only commit would leave the repo in a non-compiling state.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 — Bug] `labelFormatter` callback parameter typing**

- **Found during:** Task 2 verification (`tsc --noEmit`)
- **Issue:** Plan-spec instructed `labelFormatter={(label: string) => formatBucketTooltip(label)}`. Recharts' `Tooltip.labelFormatter` signature pegs the parameter to `ReactNode`, not `string`, so the literal plan-spec form failed `tsc --noEmit` with a TS2322 type mismatch on both VolumeChart.tsx:45 and LatencyChart.tsx:48.
- **Fix:** Changed to `labelFormatter={(label) => typeof label === "string" ? formatBucketTooltip(label) : label}` — the runtime type-narrow lets the formatter run only when the label is actually the ISO string we expect, and falls back to the raw label otherwise. Same semantics as the plan-spec form for the production data path (categorical XAxis with `dataKey="t"` always passes a string), but type-safe.
- **Files modified:** services/admin-frontend/src/components/dashboard/VolumeChart.tsx, services/admin-frontend/src/components/dashboard/LatencyChart.tsx
- **Verification:** `tsc --noEmit` clean for both files; all 28 dashboard + format tests still pass.
- **Committed in:** 9da8e1d (Task 2 commit)

---

**Total deviations:** 1 auto-fixed (Rule 1 type-correctness bug)
**Impact on plan:** Required for the `tsc --noEmit` verify gate to pass. No scope creep — exact same runtime behavior as the plan-spec form for the production data path; only the type-level shape changed.

## Issues Encountered

- **TZ=UTC requirement for tests.** Vitest config doesn't set `TZ=UTC` programmatically; the existing `formatDateTime` test relies on the env being set externally (`TZ=UTC npm test ...`). The new helper tests follow the same convention. Documented in the SUMMARY's `patterns-established` so future planners don't re-discover this. Pre-existing project issue, not introduced by this task.
- **Pre-existing lint and tsc errors in unrelated files.** `npm run lint` reports 25 problems and `tsc --noEmit` reports 7 errors across `apiClient.ts`, `mockWebSocket.ts`, `Detail.tsx`, `DateRangePicker.tsx`, `useConversationStream.test.tsx`, `ConversationsListPage.test.tsx`. These pre-existed (verified by stashing my changes and re-running); none touch any of my modified files. Out of scope per executor's SCOPE BOUNDARY rule.
- **5 pre-existing test files fail to load** because `react-flatpickr` and `framer-motion` aren't installed in `node_modules` despite being listed in `package.json`. Out of scope; the 164 tests that CAN load all pass.

## User Setup Required

None.

## Next Phase Readiness

- The admin dashboard's two time-bucket charts now match the rest of the admin UI's `HH:mm dd.MM.yyyy` date convention on hover, with compact tick labels that won't overlap on narrow viewports.
- The `formatBucketTick` + `formatBucketTooltip` helpers are reusable for any future time-bucket chart in the admin (e.g. if Phase 8 adds new dashboard panels). Pattern: take a required `granularity: "hour" | "day"` prop, wire to `tickFormatter` + `labelFormatter`.
- Pre-existing project-level concerns (missing deps, lint/tsc errors in unrelated files) are not regressed by this task. Phase 8 dev-tooling hardening should consider addressing them.

---
*Phase: quick-260517-wha-format-dashboard-chart-dates-in-ukrainia*
*Completed: 2026-05-17*

## Self-Check: PASSED

All 8 expected files exist on disk (3 modified, 2 created in services/admin-frontend/, 2 test files extended, 1 SUMMARY.md). All 3 commits (841ca8f, 9981285, 9da8e1d) present in git log. No claimed file or commit missing.
