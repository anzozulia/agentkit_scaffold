import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import RangeGranularityDropdown from "../RangeGranularityDropdown";

describe("RangeGranularityDropdown", () => {
  it("renders the three preset options (Phase 7.2 item 11)", () => {
    render(
      <RangeGranularityDropdown
        value={{ range: "24h", granularity: "hour", from: null, to: null }}
        onChange={vi.fn()}
      />,
    );
    expect(
      screen.getByRole("option", { name: "Last 24h — hourly" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("option", { name: "Last 7d — daily" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("option", { name: "Last 30d — daily" }),
    ).toBeInTheDocument();
    // Item 11: arbitrary-date preset removed.
    expect(
      screen.queryByRole("option", { name: /custom/i }),
    ).not.toBeInTheDocument();
  });

  it("invokes onChange with the preset value on selection", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(
      <RangeGranularityDropdown
        value={{ range: "24h", granularity: "hour", from: null, to: null }}
        onChange={onChange}
      />,
    );
    await user.selectOptions(
      screen.getByRole("combobox"),
      "Last 7d — daily",
    );
    expect(onChange).toHaveBeenCalledWith({
      range: "7d",
      granularity: "day",
      from: null,
      to: null,
    });
  });
});
