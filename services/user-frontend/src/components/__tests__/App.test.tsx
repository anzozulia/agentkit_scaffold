import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// Mock ChatKit panel so we don't need the real SDK in JSDOM.
vi.mock("@openai/chatkit-react", () => ({
  useChatKit: () => ({ control: { __mock__: true } }),
  ChatKit: ({ className }: { className?: string }) => (
    <div data-testid="mock-chatkit" className={className} />
  ),
}));

import App from "../../App";

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.documentElement.classList.remove("dark");
  try {
    window.localStorage.clear();
  } catch {
    /* ignore */
  }
});

describe("App", () => {
  it("renders pre-chat on initial mount", () => {
    render(<App />);
    expect(
      screen.getByText("Hi! What should I call you?"),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("mock-chatkit")).not.toBeInTheDocument();
  });

  it("transitions to ChatKit panel after a successful session POST", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ conversation_id: "c-1" }),
    });
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByPlaceholderText("Your name"), "Alice");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByTestId("mock-chatkit")).toBeInTheDocument();
  });

  it("renders inline error on a non-2xx session POST", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 500,
    });
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByPlaceholderText("Your name"), "Alice");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(
      await screen.findByText(/We couldn't start the chat/),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("mock-chatkit")).not.toBeInTheDocument();
  });
});
