import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import PreChatNameScreen from "../PreChatNameScreen";

describe("PreChatNameScreen", () => {
  it("disables Continue when input is empty", () => {
    render(<PreChatNameScreen onSubmit={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Continue" })).toBeDisabled();
  });

  it("enables Continue when typing 'Alice'", async () => {
    const user = userEvent.setup();
    render(<PreChatNameScreen onSubmit={vi.fn()} />);
    const input = screen.getByRole("textbox");
    await user.type(input, "Alice");
    expect(screen.getByRole("button", { name: "Continue" })).toBeEnabled();
  });

  it("does NOT enable Continue when input is whitespace-only (D-21 trim)", async () => {
    const user = userEvent.setup();
    render(<PreChatNameScreen onSubmit={vi.fn()} />);
    const input = screen.getByRole("textbox");
    await user.type(input, "   ");
    expect(screen.getByRole("button", { name: "Continue" })).toBeDisabled();
  });

  it("input has maxLength=50 (D-21 + T-07-02-02)", () => {
    render(<PreChatNameScreen onSubmit={vi.fn()} />);
    const input = screen.getByRole("textbox") as HTMLInputElement;
    expect(input.maxLength).toBe(50);
  });

  it("Unicode input enables Continue (D-21 no ASCII restriction)", async () => {
    const user = userEvent.setup();
    render(<PreChatNameScreen onSubmit={vi.fn()} />);
    const input = screen.getByRole("textbox");
    await user.type(input, "Ümøräd");
    expect(screen.getByRole("button", { name: "Continue" })).toBeEnabled();
  });

  it("submit calls onSubmit with the trimmed name", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<PreChatNameScreen onSubmit={onSubmit} />);
    const input = screen.getByRole("textbox");
    await user.type(input, "  Alice  ");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(onSubmit).toHaveBeenCalledWith("Alice");
  });

  it("renders inline error when error prop is set with red-600 styling", () => {
    render(
      <PreChatNameScreen
        onSubmit={vi.fn()}
        error="Name must be 1–50 characters."
      />,
    );
    const errorEl = screen.getByRole("alert");
    expect(errorEl).toHaveTextContent("Name must be 1–50 characters.");
    expect(errorEl.className).toContain("text-red-600");
  });

  it("greeting copy matches UI-SPEC verbatim", () => {
    render(<PreChatNameScreen onSubmit={vi.fn()} />);
    expect(
      screen.getByText("Hi! What should I call you?"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        /Pop in your name and we'll route you to the right helper\./,
      ),
    ).toBeInTheDocument();
  });

  it("BrandMark wordmark renders (D-07)", () => {
    render(<PreChatNameScreen onSubmit={vi.fn()} />);
    expect(screen.getByText("AgentKit")).toBeInTheDocument();
  });
});
