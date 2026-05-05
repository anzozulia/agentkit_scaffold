// services/admin-frontend/src/components/form/__tests__/CustomDropdown.test.tsx
//
// Behaviour tests for CustomDropdown (D-18 reconciliation, approach a).
// 10 tests cover: trigger render, open-on-click, click-to-select, Escape,
// arrow-key nav (aria-activedescendant), Enter-to-select, click-outside
// close, aria-haspopup="listbox", aria-expanded toggle, error border.
//
// Pattern: WAI-ARIA Authoring Practices 1.2 listbox pattern.

import { describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CustomDropdown, { type CustomDropdownOption } from "../CustomDropdown";

const OPTIONS: CustomDropdownOption[] = [
  { value: "gpt-5.4", label: "gpt-5.4" },
  { value: "gpt-5.4-mini", label: "gpt-5.4-mini" },
  { value: "gpt-5.5", label: "gpt-5.5" },
];

describe("CustomDropdown", () => {
  it("renders trigger button with current selection", () => {
    render(
      <CustomDropdown value="gpt-5.4" options={OPTIONS} onChange={vi.fn()} />,
    );
    expect(
      screen.getByRole("button", { name: /gpt-5\.4/ }),
    ).toBeInTheDocument();
  });

  it("clicking button opens listbox with role='listbox' and 3 options", async () => {
    const user = userEvent.setup();
    render(
      <CustomDropdown value="gpt-5.4" options={OPTIONS} onChange={vi.fn()} />,
    );
    await user.click(screen.getByRole("button"));
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    expect(screen.getAllByRole("option")).toHaveLength(3);
  });

  it("clicking an option selects it, calls onChange, closes the listbox", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(
      <CustomDropdown value="gpt-5.4" options={OPTIONS} onChange={onChange} />,
    );
    await user.click(screen.getByRole("button"));
    await user.click(screen.getByRole("option", { name: "gpt-5.4-mini" }));
    expect(onChange).toHaveBeenCalledWith("gpt-5.4-mini");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("Escape closes the listbox and returns focus to trigger", async () => {
    const user = userEvent.setup();
    render(
      <CustomDropdown value="gpt-5.4" options={OPTIONS} onChange={vi.fn()} />,
    );
    const trigger = screen.getByRole("button");
    await user.click(trigger);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  it("ArrowDown moves focus to next option (aria-activedescendant)", async () => {
    const user = userEvent.setup();
    render(
      <CustomDropdown value="gpt-5.4" options={OPTIONS} onChange={vi.fn()} />,
    );
    await user.click(screen.getByRole("button"));
    await user.keyboard("{ArrowDown}");
    // Initial focusedIndex was 0 (gpt-5.4); after one ArrowDown it should be 1.
    const listbox = screen.getByRole("listbox");
    expect(listbox.getAttribute("aria-activedescendant")).toMatch(/-option-1$/);
  });

  it("Enter selects the focused option", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(
      <CustomDropdown value="gpt-5.4" options={OPTIONS} onChange={onChange} />,
    );
    await user.click(screen.getByRole("button"));
    await user.keyboard("{ArrowDown}{Enter}");
    expect(onChange).toHaveBeenCalledWith("gpt-5.4-mini");
  });

  it("clicking outside closes the listbox", async () => {
    const user = userEvent.setup();
    render(
      <div>
        <CustomDropdown
          value="gpt-5.4"
          options={OPTIONS}
          onChange={vi.fn()}
        />
        <button data-testid="outside">outside</button>
      </div>,
    );
    await user.click(screen.getByRole("button", { name: /gpt-5\.4/ }));
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    // mousedown on outside (RTL fireEvent — user.click delegates differently)
    fireEvent.mouseDown(screen.getByTestId("outside"));
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("trigger has aria-haspopup='listbox'", () => {
    render(
      <CustomDropdown value="gpt-5.4" options={OPTIONS} onChange={vi.fn()} />,
    );
    expect(screen.getByRole("button")).toHaveAttribute(
      "aria-haspopup",
      "listbox",
    );
  });

  it("aria-expanded toggles with open state", async () => {
    const user = userEvent.setup();
    render(
      <CustomDropdown value="gpt-5.4" options={OPTIONS} onChange={vi.fn()} />,
    );
    const trigger = screen.getByRole("button");
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "true");
  });

  it("error prop applies border-error-500 class", () => {
    render(
      <CustomDropdown
        value="gpt-5.4"
        options={OPTIONS}
        onChange={vi.fn()}
        error="bad model"
      />,
    );
    expect(screen.getByRole("button").className).toContain("border-error-500");
  });
});
