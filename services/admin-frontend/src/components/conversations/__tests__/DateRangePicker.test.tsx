// FILE PURPOSE: Wave-0 stub for item 17 (DateRangePicker bespoke wrapper
// REWRITE — same react-day-picker library, polish: two-month side-by-side
// view, project palette via classNames or --rdp-* CSS vars, formatDateTime
// trigger label). URL-state contract `?from=YYYY-MM-DD&to=YYYY-MM-DD` MUST
// be preserved verbatim. Populated by plan 07.2-12.
import { describe, it } from "vitest";

describe("DateRangePicker — item 17 (rewrite preserves URL-state contract)", () => {
  it.skip(
    "selecting a range updates parent state with ISO date strings YYYY-MM-DD (Wave 0 stub - populated in plan 07.2-12)",
    () => {
      // Render with onChange={mock}; click open; click a from-day; click a to-day;
      // expect mock to have been called with { from: 'YYYY-MM-DD', to: 'YYYY-MM-DD' }.
      // The 'YYYY-MM-DD' shape is the locked contract — d.toISOString().slice(0,10).
    },
  );

  it.skip(
    "trigger button label uses formatDateTime helper for from/to display (Wave 0 stub - populated in plan 07.2-12)",
    () => {
      // Render with from='2026-05-05' to='2026-05-12'; expect trigger text to contain
      // '00:00 05/05/2026' and '00:00 12/05/2026' (formatDateTime applied to from+'T00:00:00Z').
    },
  );

  it.skip(
    "DayPicker renders with numberOfMonths={2} for desktop side-by-side view (Wave 0 stub - populated in plan 07.2-12)",
    () => {
      // Open the picker; assert two .rdp-month containers are present in the popover.
    },
  );
});
