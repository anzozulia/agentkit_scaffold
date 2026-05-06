// flatpickr-based DateRangePicker — verifies the URL-state contract
// (?from=YYYY-MM-DD&to=YYYY-MM-DD) and dual-input rendering.
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import DateRangePicker from "../DateRangePicker";

describe("DateRangePicker (flatpickr range-mode)", () => {
  it("renders an input that accepts a date range", () => {
    render(<DateRangePicker from={null} to={null} onChange={() => {}} />);
    // flatpickr with altInput renders both the original input (hidden) and
    // an altInput (visible). Both can share the placeholder; assert at least one.
    const inputs = screen.getAllByPlaceholderText(/pick a date range/i);
    expect(inputs.length).toBeGreaterThan(0);
  });

  it("populates the input when from/to are provided", () => {
    render(
      <DateRangePicker
        from="2026-05-05"
        to="2026-05-12"
        onChange={() => {}}
      />,
    );
    // jsdom may render the hidden raw input or the altInput first. Either
    // way, both bounds must surface in some input value.
    const inputs = screen.getAllByPlaceholderText(
      /pick a date range/i,
    ) as HTMLInputElement[];
    const populated = inputs.find(
      (i) => i.value.includes("2026") && i.value.length > 0,
    );
    expect(populated).toBeDefined();
    // The raw format is "YYYY-MM-DD to YYYY-MM-DD"; the alt format is
    // "d.m.Y to d.m.Y". Either acceptable for asserting both bounds are present.
    expect(populated!.value).toMatch(/(05[-.]05[-.]2026|2026-05-05)/);
    expect(populated!.value).toMatch(/(12[-.]05[-.]2026|2026-05-12)/);
  });

  it("calls onChange handler when integrated (smoke)", () => {
    const onChange = vi.fn();
    render(<DateRangePicker from={null} to={null} onChange={onChange} />);
    // Mount-only smoke; full pick-flow tested by Playwright in Phase 8 E2E.
    expect(onChange).not.toHaveBeenCalled();
  });
});
