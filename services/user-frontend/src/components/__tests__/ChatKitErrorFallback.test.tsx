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
