// services/admin-frontend/src/components/conversations/__tests__/LiveToggle.test.tsx
//
// Behaviour tests for the LiveToggle (Phase 7 07-12 Task 2 / D-10).
// D-10: ON for active conversations / OFF & DISABLED for ended.
// Tooltip "Conversation ended — no live updates" verbatim from
// 07-PATTERNS §"LiveToggle.tsx" line 880.

import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import LiveToggle from "../LiveToggle";

describe("LiveToggle", () => {
  it("is disabled when status='ended' and shows the tooltip", () => {
    render(<LiveToggle status="ended" value={false} onChange={() => {}} />);
    const button = screen.getByRole("switch");
    expect(button).toBeDisabled();
    expect(button.getAttribute("title")).toBe(
      "Conversation ended — no live updates",
    );
  });

  it("is enabled when status='active' and toggles on click", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(<LiveToggle status="active" value={true} onChange={onChange} />);
    const button = screen.getByRole("switch");
    expect(button).not.toBeDisabled();
    await user.click(button);
    expect(onChange).toHaveBeenCalledWith(false);
  });

  it("aria-checked reflects the current value", () => {
    const { rerender } = render(
      <LiveToggle status="active" value={true} onChange={() => {}} />,
    );
    expect(screen.getByRole("switch").getAttribute("aria-checked")).toBe(
      "true",
    );
    rerender(
      <LiveToggle status="active" value={false} onChange={() => {}} />,
    );
    expect(screen.getByRole("switch").getAttribute("aria-checked")).toBe(
      "false",
    );
  });
});
