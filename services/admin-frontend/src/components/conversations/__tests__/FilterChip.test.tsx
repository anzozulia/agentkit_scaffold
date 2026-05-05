// services/admin-frontend/src/components/conversations/__tests__/FilterChip.test.tsx
//
// Behaviour tests for the FilterChip component (07-10 Task 1).
// Verifies label rendering, dismiss callback, and the verbatim
// `aria-label="Remove filter: {name}"` per UI-SPEC line 190.

import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import FilterChip from "../FilterChip";

describe("FilterChip", () => {
  it("renders label and X button", () => {
    render(<FilterChip label="Status: active" onDismiss={() => {}} />);
    expect(screen.getByText("Status: active")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Remove filter/ }),
    ).toBeInTheDocument();
  });

  it("calls onDismiss when X is clicked", async () => {
    const onDismiss = vi.fn();
    const user = userEvent.setup();
    render(<FilterChip label="Status: active" onDismiss={onDismiss} />);
    await user.click(screen.getByRole("button", { name: /Remove filter/ }));
    expect(onDismiss).toHaveBeenCalledTimes(1);
  });

  it("aria-label on X is 'Remove filter: <label>'", () => {
    render(<FilterChip label="Agent: TriageAgent" onDismiss={() => {}} />);
    const button = screen.getByRole("button");
    expect(button.getAttribute("aria-label")).toBe(
      "Remove filter: Agent: TriageAgent",
    );
  });
});
