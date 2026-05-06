// FILE PURPOSE: Wave-0 stub for item 8 (KPI grid xl:grid-cols-3, was 4+2),
// item 10 (KPI sparkline + prev-period comparison removed from FE; backend
// kpi_sparklines field stays), item 11 (Custom range preset removed from
// RangeGranularityDropdown). Item 8 populated by plan 07.2-08; items 10 + 11
// populated by plan 07.2-09.
import { describe, it } from "vitest";

describe("Dashboard Home — item 8 (KPI grid 3+3)", () => {
  it.skip(
    "KPI grid container has class 'xl:grid-cols-3' (Wave 0 stub - populated in plan 07.2-08)",
    () => {
      // getByTestId('kpi-grid') (or a stable selector); expect className to contain 'xl:grid-cols-3'
      // and NOT 'xl:grid-cols-4'.
    },
  );
});

describe("Dashboard Home — item 10 (KPI sparkline + prev-period removal)", () => {
  it.skip(
    "no KpiTile renders a sparkline element (Wave 0 stub - populated in plan 07.2-09)",
    () => {
      // queryAllByTestId('kpi-sparkline') returns [].
    },
  );

  it.skip(
    "no KpiTile renders a 'vs prev' delta percentage (Wave 0 stub - populated in plan 07.2-09)",
    () => {
      // queryByText(/vs prev/i) returns null; the prev-period delta arrow + number is removed.
    },
  );

  it.skip(
    "no FE consumer queries the kpi_sparklines field (grep verify, not RTL): grep -r 'kpi_sparklines' services/admin-frontend/src/ matches only types/api.ts (interface mirror) (Wave 0 stub - populated in plan 07.2-09)",
    () => {
      // This stub is a placeholder; the actual verify is a grep gate in the plan.
      // Vitest cannot grep the source tree from inside a test; the assertion lives in plan 07.2-09's acceptance_criteria.
    },
  );
});

describe("Dashboard Home — item 11 (Custom range preset removal)", () => {
  it.skip(
    "RangeGranularityDropdown does NOT include a 'Custom range…' preset option (Wave 0 stub - populated in plan 07.2-09)",
    () => {
      // Render Home; open the dropdown; queryByText(/custom range/i) returns null.
    },
  );
});
