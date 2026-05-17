---
phase: quick-260517-wha
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - services/admin-frontend/src/lib/format.ts
  - services/admin-frontend/src/lib/__tests__/format.test.ts
  - services/admin-frontend/src/components/dashboard/VolumeChart.tsx
  - services/admin-frontend/src/components/dashboard/LatencyChart.tsx
  - services/admin-frontend/src/components/dashboard/__tests__/VolumeChart.test.tsx
  - services/admin-frontend/src/components/dashboard/__tests__/LatencyChart.test.tsx
  - services/admin-frontend/src/pages/Dashboard/Home.tsx
autonomous: true
requirements: [quick-260517-wha]
must_haves:
  truths:
    - "VolumeChart X-axis renders compact HH:mm ticks (e.g. \"14:00\") when granularity=\"hour\""
    - "VolumeChart X-axis renders compact dd.MM ticks (e.g. \"17.05\") when granularity=\"day\""
    - "LatencyChart X-axis renders the same compact tick formatting as VolumeChart for both granularities"
    - "Tooltip label on both charts shows full \"HH:mm dd.MM.yyyy\" — same as formatDateTime everywhere else in the admin UI"
    - "Dashboard Home.tsx passes the response's granularity (\"hour\" | \"day\") into both charts"
    - "Existing dashboard tests (KpiTile, RangeGranularityDropdown, ToolUsageChart) and format helper tests still pass"
    - "No backend or non-admin-frontend file is modified"
  artifacts:
    - path: "services/admin-frontend/src/lib/format.ts"
      provides: "formatBucketTick(iso, granularity) + formatBucketTooltip wrapper (additive — formatDateTime and formatDuration untouched)"
      contains: "formatBucketTick"
    - path: "services/admin-frontend/src/lib/__tests__/format.test.ts"
      provides: "Unit tests for formatBucketTick (hour + day) and formatBucketTooltip"
      contains: "formatBucketTick"
    - path: "services/admin-frontend/src/components/dashboard/VolumeChart.tsx"
      provides: "VolumeChart with required granularity prop, tickFormatter on XAxis, labelFormatter on Tooltip"
      contains: "tickFormatter"
    - path: "services/admin-frontend/src/components/dashboard/LatencyChart.tsx"
      provides: "LatencyChart with required granularity prop, tickFormatter on XAxis, labelFormatter on Tooltip"
      contains: "tickFormatter"
    - path: "services/admin-frontend/src/components/dashboard/__tests__/VolumeChart.test.tsx"
      provides: "Render test asserting the formatted tick string (not raw ISO) appears in the SVG output"
      contains: "VolumeChart"
    - path: "services/admin-frontend/src/components/dashboard/__tests__/LatencyChart.test.tsx"
      provides: "Render test asserting the formatted tick string (not raw ISO) appears in the SVG output"
      contains: "LatencyChart"
    - path: "services/admin-frontend/src/pages/Dashboard/Home.tsx"
      provides: "Dashboard page wiring granularity={query.data.range.granularity} into both chart call sites"
      contains: "granularity={"
  key_links:
    - from: "services/admin-frontend/src/pages/Dashboard/Home.tsx"
      to: "services/admin-frontend/src/components/dashboard/VolumeChart.tsx"
      via: "granularity prop"
      pattern: "<VolumeChart[^>]*granularity=\\{"
    - from: "services/admin-frontend/src/pages/Dashboard/Home.tsx"
      to: "services/admin-frontend/src/components/dashboard/LatencyChart.tsx"
      via: "granularity prop"
      pattern: "<LatencyChart[^>]*granularity=\\{"
    - from: "services/admin-frontend/src/components/dashboard/VolumeChart.tsx"
      to: "services/admin-frontend/src/lib/format.ts"
      via: "import + tickFormatter + labelFormatter"
      pattern: "formatBucketTick"
    - from: "services/admin-frontend/src/components/dashboard/LatencyChart.tsx"
      to: "services/admin-frontend/src/lib/format.ts"
      via: "import + tickFormatter + labelFormatter"
      pattern: "formatBucketTick"
---

<objective>
Format the dashboard time-bucket charts (`VolumeChart`, `LatencyChart`) using a
compact, granularity-aware X-axis tick format and the existing
`HH:mm dd.MM.yyyy` admin tooltip convention, instead of rendering raw ISO
timestamps from the backend's `date_trunc(:granularity, ...)` query.

Purpose: The X-axis currently shows unreadable strings like
`2026-05-17T14:00:00Z`. The admin UI everywhere else (TurnDetailCard,
ConversationInfoCard, MessageBubble, Agents list) uses `formatDateTime` —
`HH:mm dd.MM.yyyy`. This change makes the charts consistent with the rest of
the admin UI, while keeping ticks short enough not to overlap.

Output:
- Two new pure helpers in `lib/format.ts` (`formatBucketTick`,
  `formatBucketTooltip`) — additive, no edits to the existing helpers.
- `VolumeChart` and `LatencyChart` accept a required `granularity: "hour" | "day"`
  prop and wire it into `<XAxis tickFormatter>` and `<Tooltip labelFormatter>`.
- `Home.tsx` passes `granularity={query.data.range.granularity}` to both
  chart call sites.
- Unit tests for the two new helpers + a lightweight render test per chart
  asserting the formatted (not raw ISO) tick appears in the SVG.
</objective>

<execution_context>
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/get-shit-done/workflows/execute-plan.md
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.planning/STATE.md
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/CLAUDE.md
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/admin-frontend/src/lib/format.ts
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/admin-frontend/src/lib/__tests__/format.test.ts
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/admin-frontend/src/components/dashboard/VolumeChart.tsx
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/admin-frontend/src/components/dashboard/LatencyChart.tsx
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/admin-frontend/src/pages/Dashboard/Home.tsx
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/admin-frontend/src/types/api.ts

<interfaces>
<!-- Key types & contracts the executor needs — extracted from the codebase. -->
<!-- No further exploration required for this task. -->

From services/admin-frontend/src/types/api.ts (already imported by VolumeChart):
```typescript
export type VolumeBucket = { t: string; count: number };
export type SparklineBucket = { t: string; value: number | null };
export type StatsOverviewResponse = {
  range: { from: string; to: string; granularity: "hour" | "day" };
  // ...
};
```

From services/admin-frontend/src/lib/format.ts (extend, do NOT modify existing):
```typescript
export function formatDateTime(iso: string): string {
  return format(new Date(iso), "HH:mm dd.MM.yyyy");
}
export function formatDuration(ms: number): string { /* ... */ }
```

LatencyChart's internal Bucket type (declared locally in LatencyChart.tsx):
```typescript
type Bucket = { t: string; p50: number | null; p95: number | null };
```

Existing Home.tsx call sites (the two lines to edit, exactly):
```tsx
<VolumeChart buckets={query.data.volume.buckets} />
// and
<LatencyChart buckets={buckets} />
```

Vitest is configured at services/admin-frontend/vitest.config.ts with
`environment: "jsdom"` and `setupFiles: ["./src/test/setup.ts"]`. Vitest TZ
is already set to UTC for deterministic literal matches (see the existing
`formatDateTime` test that asserts `"11:00 05.05.2026"`).

Recharts/jsdom render gotcha: `<ResponsiveContainer>` needs a measurable
parent. In tests, wrap the chart in a fixed-size `<div style={{ width: 800,
height: 300 }}>` so Recharts actually renders tick `<text>` nodes. Without
this, `ResponsiveContainer` reports zero size and tick text never renders.
</interfaces>

<surveyed_files>
- `services/admin-frontend/src/components/dashboard/DurationHistogram.tsx` — `XAxis dataKey="bucket"` (duration ranges, e.g. `"<30s"`) — OUT OF SCOPE (D-7).
- `services/admin-frontend/src/components/dashboard/ToolUsageChart.tsx` — `XAxis type="number"` for counts — OUT OF SCOPE (D-7).
- `services/admin-frontend/src/components/dashboard/KpiTile.tsx` — Phase 7.2 removed sparklines — no date axis, OUT OF SCOPE (D-7).
- `services/admin-frontend/src/components/dashboard/__tests__/` — existing tests: `KpiTile.test.tsx`, `RangeGranularityDropdown.test.tsx`, `ToolUsageChart.test.tsx`. No existing `VolumeChart.test.tsx` or `LatencyChart.test.tsx` — we add them in this plan.
- `services/backend/app/api/admin/stats.py` — emits `granularity: Literal["hour", "day"]`. No backend change (D-10).
</surveyed_files>
</context>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Add formatBucketTick + formatBucketTooltip helpers (with tests)</name>
  <files>
    services/admin-frontend/src/lib/format.ts
    services/admin-frontend/src/lib/__tests__/format.test.ts
  </files>
  <behavior>
    Tests to add to `services/admin-frontend/src/lib/__tests__/format.test.ts`
    (extend the existing file — keep the two existing describe blocks
    untouched). All cases assume TZ=UTC (vitest is already configured that
    way; the existing `formatDateTime` test relies on it).

    describe("formatBucketTick"):
      - Test 1 — hour granularity: `formatBucketTick("2026-05-17T14:00:00Z", "hour")` returns `"14:00"`.
      - Test 2 — day granularity: `formatBucketTick("2026-05-17T00:00:00Z", "day")` returns `"17.05"`.
      - Test 3 — hour at midnight: `formatBucketTick("2026-05-17T00:00:00Z", "hour")` returns `"00:00"`.
      - Test 4 — day for a different month: `formatBucketTick("2026-12-01T00:00:00Z", "day")` returns `"01.12"`.

    describe("formatBucketTooltip"):
      - Test 1 — matches existing formatDateTime output (D-3 contract: thin
        wrapper / re-export semantics): `formatBucketTooltip("2026-05-05T11:00:00Z")` returns `"11:00 05.05.2026"`.
      - Test 2 — same instant, different time: `formatBucketTooltip("2026-05-17T14:00:00Z")` returns `"14:00 17.05.2026"`.
  </behavior>
  <action>
    1. Edit `services/admin-frontend/src/lib/format.ts` — APPEND the two
       helpers from D-3 (do NOT modify the existing `formatDateTime` or
       `formatDuration` — they are used elsewhere in the admin UI and are
       covered by existing tests):

       ```typescript
       /**
        * Compact tick label for time-bucket X axes
        * (quick-260517-wha — dashboard chart date formatting).
        *
        * granularity="hour" → "HH:mm" (e.g. "14:00")
        * granularity="day"  → "dd.MM" (e.g. "17.05")
        *
        * Pair with `formatBucketTooltip` for the full HH:mm dd.MM.yyyy form
        * on tooltip hover. Tick is short to avoid axis-label overlap; the
        * tooltip carries the year.
        */
       export function formatBucketTick(
         iso: string,
         granularity: "hour" | "day",
       ): string {
         return format(new Date(iso), granularity === "hour" ? "HH:mm" : "dd.MM");
       }

       /**
        * Full tooltip label for time-bucket charts. Currently a thin
        * re-export of `formatDateTime` (HH:mm dd.MM.yyyy) — kept under a
        * distinct name so chart consumers don't have to know which helper
        * to call. If the tooltip format ever diverges from the row format,
        * this is the swap point.
        */
       export const formatBucketTooltip = formatDateTime;
       ```

       Import sanity: `format` from `date-fns` is already imported at the
       top of the file — no new imports needed.

    2. Edit `services/admin-frontend/src/lib/__tests__/format.test.ts`:
       - Update the import line to: `import { formatBucketTick, formatBucketTooltip, formatDateTime, formatDuration } from "../format";`
       - Append two new `describe` blocks per the `<behavior>` cases above.
       - Do NOT touch the existing two describe blocks.
  </action>
  <verify>
    <automated>cd services/admin-frontend &amp;&amp; npm test -- --run src/lib/__tests__/format.test.ts</automated>
  </verify>
  <done>
    - `services/admin-frontend/src/lib/format.ts` exports `formatBucketTick`
      and `formatBucketTooltip` in addition to the (unchanged) `formatDateTime`
      and `formatDuration`.
    - `npm test -- --run src/lib/__tests__/format.test.ts` passes all
      describe blocks (4 cases for `formatBucketTick`, 2 cases for
      `formatBucketTooltip`, plus the 2 existing `formatDateTime` /
      `formatDuration` describes).
    - `grep -n "formatBucketTick" services/admin-frontend/src/lib/format.ts`
      returns at least one match.
  </done>
</task>

<task type="auto" tdd="true">
  <name>Task 2: Wire formatters into VolumeChart, LatencyChart, Home.tsx (with render tests)</name>
  <files>
    services/admin-frontend/src/components/dashboard/VolumeChart.tsx
    services/admin-frontend/src/components/dashboard/LatencyChart.tsx
    services/admin-frontend/src/components/dashboard/__tests__/VolumeChart.test.tsx
    services/admin-frontend/src/components/dashboard/__tests__/LatencyChart.test.tsx
    services/admin-frontend/src/pages/Dashboard/Home.tsx
  </files>
  <behavior>
    Render tests for both charts. Pattern: render the chart inside a fixed
    `<div style={{ width: 800, height: 300 }}>` so Recharts emits real tick
    `<text>` nodes in jsdom (see the Recharts/jsdom note in `<interfaces>`).
    Use a `findByText` (async) match — Recharts renders ticks after a layout
    pass.

    `VolumeChart.test.tsx`:
      - Test 1 — hour granularity tick: render with
        `buckets={[{ t: "2026-05-17T14:00:00Z", count: 3 }, { t: "2026-05-17T15:00:00Z", count: 5 }]}`
        and `granularity="hour"`. Assert the SVG contains the text `"14:00"`
        and `"15:00"`, and does NOT contain `"2026-05-17T14:00:00Z"`.
      - Test 2 — day granularity tick: render with
        `buckets={[{ t: "2026-05-17T00:00:00Z", count: 10 }]}` and
        `granularity="day"`. Assert the SVG contains `"17.05"` and does NOT
        contain `"2026-05-17T00:00:00Z"`.

    `LatencyChart.test.tsx`:
      - Test 1 — hour granularity tick: render with
        `buckets={[{ t: "2026-05-17T14:00:00Z", p50: 100, p95: 200 }]}` and
        `granularity="hour"`. Assert the SVG contains `"14:00"` and does NOT
        contain `"2026-05-17T14:00:00Z"`.
      - Test 2 — day granularity tick: render with
        `buckets={[{ t: "2026-05-17T00:00:00Z", p50: 100, p95: 200 }]}` and
        `granularity="day"`. Assert the SVG contains `"17.05"` and does NOT
        contain `"2026-05-17T00:00:00Z"`.
  </behavior>
  <action>
    Five edits — all use the helpers added in Task 1.

    1) Edit `services/admin-frontend/src/components/dashboard/VolumeChart.tsx`:
       - Add import at the top of the imports block:
         `import { formatBucketTick, formatBucketTooltip } from "../../lib/format";`
       - Change the Props type:
         ```typescript
         type Props = { buckets: VolumeBucket[]; granularity: "hour" | "day" };
         ```
       - Destructure `granularity` in the function signature:
         `export default function VolumeChart({ buckets, granularity }: Props) {`
       - Replace `<XAxis dataKey="t" />` with:
         `<XAxis dataKey="t" tickFormatter={(v: string) => formatBucketTick(v, granularity)} />`
       - Replace `<Tooltip />` with:
         `<Tooltip labelFormatter={(label: string) => formatBucketTooltip(label)} />`
       - Update or extend the existing header comment to mention the
         `quick-260517-wha` change (one-line addition is fine; do not rewrite
         the existing Phase 7 / Pitfall H notes — they still apply).

    2) Edit `services/admin-frontend/src/components/dashboard/LatencyChart.tsx`
       — same five sub-changes as VolumeChart:
       - Add import: `import { formatBucketTick, formatBucketTooltip } from "../../lib/format";`
       - `type Props = { buckets: Bucket[]; granularity: "hour" | "day" };`
       - Destructure `granularity` in the signature.
       - Replace `<XAxis dataKey="t" />` with the `tickFormatter` form above.
       - Replace `<Tooltip />` with the `labelFormatter` form above.
       - Optional one-line header comment update.

    3) Edit `services/admin-frontend/src/pages/Dashboard/Home.tsx` — two
       call-site edits, nothing else:
       - Volume section: change
         `<VolumeChart buckets={query.data.volume.buckets} />` to
         `<VolumeChart buckets={query.data.volume.buckets} granularity={query.data.range.granularity} />`.
       - Latency section: change
         `<LatencyChart buckets={buckets} />` to
         `<LatencyChart buckets={buckets} granularity={query.data!.range.granularity} />`.

         Note on the `!`: inside the latency section's IIFE we are already
         under a `{query.data && (() => { ... })()}` guard, so `query.data`
         is defined. Use whichever form (`query.data` or `query.data!`)
         matches the existing style; if TypeScript's narrowing already
         carries through the IIFE in the existing file, plain `query.data`
         is fine. Do not introduce new helpers / variables — minimal diff.

         Do NOT touch the `DurationHistogram` or `ToolUsageChart` call sites
         (D-7).

    4) CREATE `services/admin-frontend/src/components/dashboard/__tests__/VolumeChart.test.tsx`:
       ```tsx
       import { describe, it, expect } from "vitest";
       import { render, screen } from "@testing-library/react";
       import VolumeChart from "../VolumeChart";

       function renderInBox(node: React.ReactElement) {
         // Recharts/jsdom: ResponsiveContainer needs a measurable parent
         // before it emits tick <text> nodes.
         return render(
           <div style={{ width: 800, height: 300 }}>{node}</div>,
         );
       }

       describe("VolumeChart X-axis tick formatting", () => {
         it("renders HH:mm ticks for granularity='hour'", async () => {
           renderInBox(
             <VolumeChart
               buckets={[
                 { t: "2026-05-17T14:00:00Z", count: 3 },
                 { t: "2026-05-17T15:00:00Z", count: 5 },
               ]}
               granularity="hour"
             />,
           );
           expect(await screen.findByText("14:00")).toBeInTheDocument();
           expect(await screen.findByText("15:00")).toBeInTheDocument();
           expect(screen.queryByText(/2026-05-17T14:00:00Z/)).toBeNull();
         });

         it("renders dd.MM ticks for granularity='day'", async () => {
           renderInBox(
             <VolumeChart
               buckets={[{ t: "2026-05-17T00:00:00Z", count: 10 }]}
               granularity="day"
             />,
           );
           expect(await screen.findByText("17.05")).toBeInTheDocument();
           expect(screen.queryByText(/2026-05-17T00:00:00Z/)).toBeNull();
         });
       });
       ```

       If `findByText` times out in jsdom (Recharts sometimes needs a
       single animation frame), the fallback pattern is to assert against
       the rendered HTML directly:
       `expect(container.innerHTML).toContain("14:00");` — adapt only if
       needed.

    5) CREATE `services/admin-frontend/src/components/dashboard/__tests__/LatencyChart.test.tsx` — same shape as VolumeChart.test.tsx but with the latency buckets type:
       ```tsx
       import { describe, it, expect } from "vitest";
       import { render, screen } from "@testing-library/react";
       import LatencyChart from "../LatencyChart";

       function renderInBox(node: React.ReactElement) {
         return render(
           <div style={{ width: 800, height: 300 }}>{node}</div>,
         );
       }

       describe("LatencyChart X-axis tick formatting", () => {
         it("renders HH:mm ticks for granularity='hour'", async () => {
           renderInBox(
             <LatencyChart
               buckets={[{ t: "2026-05-17T14:00:00Z", p50: 100, p95: 200 }]}
               granularity="hour"
             />,
           );
           expect(await screen.findByText("14:00")).toBeInTheDocument();
           expect(screen.queryByText(/2026-05-17T14:00:00Z/)).toBeNull();
         });

         it("renders dd.MM ticks for granularity='day'", async () => {
           renderInBox(
             <LatencyChart
               buckets={[{ t: "2026-05-17T00:00:00Z", p50: 100, p95: 200 }]}
               granularity="day"
             />,
           );
           expect(await screen.findByText("17.05")).toBeInTheDocument();
           expect(screen.queryByText(/2026-05-17T00:00:00Z/)).toBeNull();
         });
       });
       ```

    Do NOT modify `DurationHistogram.tsx`, `ToolUsageChart.tsx`, or
    `KpiTile.tsx` (D-7). Do NOT modify anything under `services/backend/`,
    `services/crm/`, or `services/user-frontend/` (D-10 + scope).
  </action>
  <verify>
    <automated>cd services/admin-frontend &amp;&amp; npm test -- --run src/components/dashboard src/lib/__tests__/format.test.ts &amp;&amp; npm run lint &amp;&amp; npx tsc --noEmit -p tsconfig.json</automated>
  </verify>
  <done>
    - `VolumeChart` and `LatencyChart` both have a required `granularity:
      "hour" | "day"` prop, a `tickFormatter` on `<XAxis>`, and a
      `labelFormatter` on `<Tooltip>` — all wired to the helpers from Task 1.
    - `Home.tsx` passes `granularity={query.data.range.granularity}` (or the
      non-null variant in the latency IIFE) to both chart call sites.
    - `__tests__/VolumeChart.test.tsx` and `__tests__/LatencyChart.test.tsx`
      both pass — each chart's rendered output contains the formatted tick
      ("14:00" / "17.05") and does NOT contain the raw ISO string.
    - All existing dashboard tests (`KpiTile.test.tsx`,
      `RangeGranularityDropdown.test.tsx`, `ToolUsageChart.test.tsx`) and
      the format-helper tests still pass.
    - `npm run lint` is clean (zero warnings).
    - `npx tsc --noEmit` is clean — no type errors anywhere in
      `admin-frontend` (this catches both the new required prop at all call
      sites AND the type of the `tickFormatter`/`labelFormatter` callbacks).
    - `grep -n "granularity" services/admin-frontend/src/components/dashboard/VolumeChart.tsx` returns ≥ 2 matches (prop + tickFormatter).
    - `grep -n "granularity" services/admin-frontend/src/components/dashboard/LatencyChart.tsx` returns ≥ 2 matches.
    - `grep -nE "<(VolumeChart|LatencyChart)[^>]*granularity=" services/admin-frontend/src/pages/Dashboard/Home.tsx` returns exactly 2 matches.
    - `git diff --stat` shows changes ONLY under
      `services/admin-frontend/` — backend, CRM, and user-frontend show
      zero diff.
  </done>
</task>

</tasks>

<verification>
After both tasks complete, the executor should be able to run:

1. **Helper unit tests** —
   `cd services/admin-frontend && npm test -- --run src/lib/__tests__/format.test.ts`
   → green; covers `formatBucketTick` (hour + day, including midnight and
   non-May month edges) and `formatBucketTooltip` (matches existing
   `formatDateTime` output).

2. **Chart render tests** —
   `cd services/admin-frontend && npm test -- --run src/components/dashboard`
   → green; both new render tests prove the tick formatter is wired (the
   formatted string appears in the SVG; the raw ISO does not).

3. **Full admin-frontend test suite** —
   `cd services/admin-frontend && npm test`
   → green; no regressions in `KpiTile.test.tsx`,
   `RangeGranularityDropdown.test.tsx`, `ToolUsageChart.test.tsx`, or any
   page test.

4. **Type & lint gates** —
   `cd services/admin-frontend && npm run lint && npx tsc --noEmit -p tsconfig.json`
   → both clean. `tsc` is the strongest check that `Home.tsx` passes the
   required `granularity` prop at every call site (the new prop is
   required, so any missed call site is a compile error).

5. **Scope-fence grep** —
   `git diff --name-only main -- services/backend services/crm services/user-frontend`
   → empty (no diff outside admin-frontend, per D-10 and the scope guard).

6. **Manual spot-check (operator's eye)** — optional but quick:
   `cd services/admin-frontend && npm run dev` and visit the Dashboard with
   range/granularity dropdowns set to both "hour" and "day". X-axis ticks
   should read like `14:00` / `15:00` (hour) or `17.05` / `18.05` (day);
   tooltips on hover should read like `14:00 17.05.2026`.
</verification>

<success_criteria>
- `formatBucketTick("2026-05-17T14:00:00Z", "hour") === "14:00"` and
  `formatBucketTick("2026-05-17T00:00:00Z", "day") === "17.05"` and
  `formatBucketTooltip("2026-05-17T14:00:00Z") === "14:00 17.05.2026"`.
- `VolumeChart` and `LatencyChart` both require a `granularity: "hour" | "day"`
  prop and use it via `tickFormatter` on `<XAxis>` + `labelFormatter` on
  `<Tooltip>` — `formatDateTime` and `formatDuration` are untouched.
- `Home.tsx` passes `query.data.range.granularity` to both charts; no other
  Home.tsx changes.
- All admin-frontend Vitest suites pass, lint is clean, `tsc --noEmit` is
  clean.
- No file is modified outside `services/admin-frontend/`.
</success_criteria>

<output>
After completion, create `.planning/quick/260517-wha-format-dashboard-chart-dates-in-ukrainia/260517-wha-SUMMARY.md`
following the standard quick summary template.
</output>
</content>
</invoke>