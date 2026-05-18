import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import ChatKitErrorFallback from "../ChatKitErrorFallback";

describe("ChatKitErrorFallback", () => {
  it("renders the UI-SPEC error copy verbatim", () => {
    render(<ChatKitErrorFallback />);
    expect(screen.getByText("Something went wrong.")).toBeInTheDocument();
    expect(
      screen.getByText("Please try again or refresh the page."),
    ).toBeInTheDocument();
  });

  it("uses role='alert' for assistive tech", () => {
    render(<ChatKitErrorFallback />);
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("calls onRetry when Try again is clicked", async () => {
    const onRetry = vi.fn();
    const user = userEvent.setup();
    render(<ChatKitErrorFallback onRetry={onRetry} />);
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledOnce();
  });
});

describe("ChatKitErrorFallback — POL-04 (Phase 8)", () => {
  it("renders fallback UI with retry button", () => {
    render(<ChatKitErrorFallback onRetry={vi.fn()} />);
    // Retry button must be present (POL-03 contract: every error has a
    // recovery action). Match retry/try again case-insensitively.
    expect(
      screen.getByRole("button", { name: /retry|try again/i }),
    ).toBeInTheDocument();
  });

  it("fires onRetry when the retry button is clicked", async () => {
    const onRetry = vi.fn();
    const user = userEvent.setup();
    render(<ChatKitErrorFallback onRetry={onRetry} />);
    await user.click(screen.getByRole("button", { name: /retry|try again/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});
