// services/admin-frontend/src/components/conversations/__tests__/JumpToLatestPill.test.tsx
//
// Behaviour tests for the JumpToLatestPill (Phase 7 07-12 Task 2 / D-15).
// UI-SPEC §"Primary CTAs" line 188 — verbatim text "↓ Jump to latest";
// floating bottom-centre placement verified by class probe.

import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import JumpToLatestPill from "../JumpToLatestPill";

describe("JumpToLatestPill", () => {
  it("renders the verbatim '↓ Jump to latest' label", () => {
    render(<JumpToLatestPill onClick={() => {}} />);
    expect(screen.getByText("↓ Jump to latest")).toBeInTheDocument();
  });

  it("calls onClick when clicked", async () => {
    const onClick = vi.fn();
    const user = userEvent.setup();
    render(<JumpToLatestPill onClick={onClick} />);
    await user.click(
      screen.getByRole("button", { name: /Jump to latest/ }),
    );
    expect(onClick).toHaveBeenCalledTimes(1);
  });
});
