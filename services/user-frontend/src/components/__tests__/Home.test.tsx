import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import Home from "../Home";

// Mock ChatKitPanel so Home tests do not depend on the real ChatKit SDK.
// The mock surfaces the onReady prop so the panel-init skeleton lifecycle
// can be exercised deterministically.
vi.mock("../ChatKitPanel", () => ({
  default: ({ onReady }: { onReady?: () => void }) => {
    // Simulate ChatKit signalling readiness after a tick.
    setTimeout(() => onReady?.(), 0);
    return <div data-testid="chatkit-panel-mock">panel</div>;
  },
}));

describe("Home — Phase 8 POL-03 panel-init skeleton", () => {
  it("renders the chatkit-panel-loading skeleton initially", () => {
    render(
      <Home
        scheme="light"
        onToggleTheme={vi.fn()}
        onSessionExpired={vi.fn()}
      />,
    );
    expect(screen.getByTestId("chatkit-panel-loading")).toBeInTheDocument();
  });

  it("hides skeleton + reveals panel-ready wrapper once ChatKit signals onReady", async () => {
    render(
      <Home
        scheme="light"
        onToggleTheme={vi.fn()}
        onSessionExpired={vi.fn()}
      />,
    );
    await waitFor(() =>
      expect(
        screen.queryByTestId("chatkit-panel-loading"),
      ).not.toBeInTheDocument(),
    );
    expect(screen.getByTestId("chatkit-panel-ready")).toBeInTheDocument();
  });
});
