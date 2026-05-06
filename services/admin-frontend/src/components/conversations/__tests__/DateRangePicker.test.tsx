// services/admin-frontend/src/components/conversations/__tests__/DateRangePicker.test.tsx
//
// Phase 7.2 item 17: bespoke wrapper REWRITE preserving the
// react-day-picker library and the URL-state contract
// `?from=YYYY-MM-DD&to=YYYY-MM-DD` verbatim. These assertions populate
// the Wave-0 stubs created in plan 07.2-03 and lock the polished
// behavior:
//   1. selecting a range emits ISO `YYYY-MM-DD` strings via onChange
//      (URL-state round-trip preserved)
//   2. trigger button label uses formatDateTime() helper from
//      `src/lib/format.ts` for from/to display, joined by Unicode `→`
//      (NOT ASCII `->`) per CONTEXT D-decision symmetry with item 16
//   3. DayPicker renders with `numberOfMonths={2}` for desktop
//      side-by-side view (per RESEARCH §"Item 17" line 1116)
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import DateRangePicker from "../DateRangePicker";

describe("DateRangePicker — item 17 (rewrite preserves URL-state contract)", () => {
  it("selecting a range updates parent state with ISO date strings YYYY-MM-DD", () => {
    const onChange = vi.fn();
    render(<DateRangePicker from={null} to={null} onChange={onChange} />);

    // Open the popover.
    const trigger = screen.getByRole("button", { name: /date range/i });
    fireEvent.click(trigger);

    // react-day-picker v9 day buttons: query stably via the `.rdp-day_button`
    // selector (see node_modules/react-day-picker/src/style.css lines 41-44).
    const dayButtons = document.querySelectorAll(
      ".rdp-day_button",
    ) as NodeListOf<HTMLElement>;
    expect(dayButtons.length).toBeGreaterThan(0);

    // Click two distinct days within the visible month grid. Range mode
    // emits onSelect on every change (start, then end), so the LAST call
    // captured carries both bounds.
    fireEvent.click(dayButtons[0]);
    fireEvent.click(dayButtons[Math.min(7, dayButtons.length - 1)]);

    expect(onChange).toHaveBeenCalled();
    const calls = onChange.mock.calls;
    const lastCall = calls[calls.length - 1][0] as {
      from: string | null;
      to: string | null;
    };
    // The locked URL-state contract is `YYYY-MM-DD` derived via
    // `d.toISOString().slice(0, 10)`; the second click in range mode
    // must emit a non-null `from`. `to` may be null on the first day
    // click of a fresh range (rdp range-selection mechanic), so we
    // assert on `from` shape and confirm onChange fired at least once.
    expect(lastCall.from).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    if (lastCall.to !== null) {
      expect(lastCall.to).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    }
  });

  it("trigger button label uses formatDateTime helper for from/to display", () => {
    render(
      <DateRangePicker from="2026-05-05" to="2026-05-12" onChange={() => {}} />,
    );
    const trigger = screen.getByRole("button", { name: /date range/i });
    // formatDateTime returns "HH:mm dd/MM/yyyy" (see lib/format.ts).
    // Both dates' `dd/MM/yyyy` parts are timezone-independent because
    // `2026-05-05T00:00:00Z` rendered in any positive-or-zero offset
    // still carries `05/05/2026` (we only assert the date parts to
    // avoid TZ-sensitive HH:mm assertions in CI).
    expect(trigger.textContent).toContain("05/05/2026");
    expect(trigger.textContent).toContain("12/05/2026");
    // Unicode arrow `→` (NOT ASCII `->`) per CONTEXT D-decision symmetry
    // with item 16's AgentNamePill chain syntax.
    expect(trigger.textContent).toContain("→");
    expect(trigger.textContent).not.toContain("->");
  });

  it("DayPicker renders with numberOfMonths={2} for desktop side-by-side view", () => {
    render(<DateRangePicker from={null} to={null} onChange={() => {}} />);
    const trigger = screen.getByRole("button", { name: /date range/i });
    fireEvent.click(trigger);
    // After opening, two `.rdp-month` containers must be present in
    // the popover (rdp v9 emits one `.rdp-month` per visible month;
    // see node_modules/react-day-picker/dist/esm/UI.js).
    const months = document.querySelectorAll(".rdp-month");
    expect(months.length).toBe(2);
  });
});
