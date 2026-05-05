import { act, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const mockUseChatKit = vi.fn(() => ({ control: { __mock__: true } }));
vi.mock("@openai/chatkit-react", () => ({
  useChatKit: (opts: unknown) => mockUseChatKit(opts),
  ChatKit: ({
    control,
    className,
  }: {
    control: unknown;
    className?: string;
  }) => (
    <div
      data-testid="mock-chatkit"
      data-control={JSON.stringify(control)}
      className={className}
    />
  ),
}));

import ChatKitPanel from "../ChatKitPanel";

describe("ChatKitPanel", () => {
  it("calls useChatKit with self-hosted api + two_phase upload + empty prompts (D-13)", () => {
    render(<ChatKitPanel scheme="light" onSessionExpired={vi.fn()} />);
    expect(mockUseChatKit).toHaveBeenCalled();
    const opts = mockUseChatKit.mock.calls[0][0] as Record<string, unknown>;
    const api = opts.api as Record<string, unknown>;
    expect(api.url).toMatch(/\/api\/chatkit$/);
    expect(api.domainKey).toBeTruthy();
    expect(api.uploadStrategy).toEqual({ type: "two_phase" });
    const startScreen = opts.startScreen as Record<string, unknown>;
    expect(startScreen.prompts).toEqual([]);
    const composer = opts.composer as {
      attachments: { maxSize: number; accept: Record<string, string[]> };
    };
    expect(composer.attachments.maxSize).toBe(25 * 1024 * 1024);
    expect(Object.keys(composer.attachments.accept)).toContain("application/pdf");
  });

  it("relays 401 from onError to onSessionExpired", () => {
    const onSessionExpired = vi.fn();
    render(<ChatKitPanel scheme="light" onSessionExpired={onSessionExpired} />);
    const opts = mockUseChatKit.mock.calls.at(-1)![0] as Record<string, unknown>;
    const onError = opts.onError as (e: { error: unknown }) => void;
    onError({ error: { status: 401 } });
    expect(onSessionExpired).toHaveBeenCalled();
  });

  it("composer.attachments.accept includes image/* with png/jpg/jpeg/webp + application/pdf (UFE-06 allowlist)", () => {
    render(<ChatKitPanel scheme="light" onSessionExpired={vi.fn()} />);
    const opts = mockUseChatKit.mock.calls.at(-1)![0] as Record<string, unknown>;
    const composer = opts.composer as {
      attachments: { accept: Record<string, string[]> };
    };
    expect(composer.attachments.accept["image/*"]).toEqual([
      ".png",
      ".jpg",
      ".jpeg",
      ".webp",
    ]);
    expect(composer.attachments.accept["application/pdf"]).toEqual([".pdf"]);
  });

  it("non-401 onError renders ChatKitErrorFallback (no session expire)", () => {
    const onSessionExpired = vi.fn();
    render(<ChatKitPanel scheme="light" onSessionExpired={onSessionExpired} />);
    const opts = mockUseChatKit.mock.calls.at(-1)![0] as Record<string, unknown>;
    const onError = opts.onError as (e: { error: unknown }) => void;
    // Suppress the panel's console.error in this test.
    const errSpy = vi.spyOn(console, "error").mockImplementation(() => {});
    act(() => {
      onError({ error: { status: 500 } });
    });
    expect(screen.getByText("Something went wrong.")).toBeInTheDocument();
    expect(onSessionExpired).not.toHaveBeenCalled();
    errSpy.mockRestore();
  });
});
