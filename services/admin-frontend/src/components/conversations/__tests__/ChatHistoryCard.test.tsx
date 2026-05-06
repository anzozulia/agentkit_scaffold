// services/admin-frontend/src/components/conversations/__tests__/ChatHistoryCard.test.tsx
//
// Behaviour test for the IntersectionObserver-enabled ChatHistoryCard
// (Phase 7 07-12 Task 2). 07-11 shipped the static version; 07-12 layers
// auto-scroll-when-at-bottom + the JumpToLatestPill (D-15).
//
// jsdom does not ship IntersectionObserver — we stub it on globalThis
// per test so the observe() call is a no-op and the initial isAtBottom
// state (true) is preserved. The pill should NOT render when at bottom.

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import ChatHistoryCard from "../ChatHistoryCard";
import type { Message } from "../MessageBubble";

class StubIntersectionObserver {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars, @typescript-eslint/no-explicit-any
  constructor(_cb: any, _opts?: any) {}
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
  takeRecords(): unknown[] {
    return [];
  }
}

beforeEach(() => {
  vi.stubGlobal("IntersectionObserver", StubIntersectionObserver);
  // jsdom does not implement scrollIntoView. Default to a no-op so the
  // 260506-wub hotfix's mount-time bottom-scroll doesn't throw in tests
  // that don't explicitly assert against it. Tests that need a spy
  // overwrite this in-place via `HTMLElement.prototype.scrollIntoView`.
  HTMLElement.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const sampleMessages: Message[] = [
  {
    id: "i-1",
    role: "user",
    content: "Hello",
    timestamp: "2026-05-04T10:00:00Z",
  },
  {
    id: "t-1",
    role: "assistant",
    content: "Hi there",
    agent_name: "TriageAgent",
    timestamp: "2026-05-04T10:00:01Z",
  },
];

describe("ChatHistoryCard (with IntersectionObserver auto-scroll)", () => {
  it("renders empty-state copy when messages is empty", () => {
    render(<ChatHistoryCard messages={[]} />);
    expect(screen.getByText("Conversation hasn't started.")).toBeInTheDocument();
    expect(screen.getByText("Waiting for the first message.")).toBeInTheDocument();
  });

  it("renders messages and does NOT show the pill when initially at bottom", () => {
    render(<ChatHistoryCard messages={sampleMessages} />);
    expect(screen.getByText("Hello")).toBeInTheDocument();
    expect(screen.getByText("Hi there")).toBeInTheDocument();
    // Initial isAtBottom=true → pill should not render
    expect(screen.queryByText("↓ Jump to latest")).toBeNull();
  });

  // 260506-wub hotfix follow-up: opening an existing conversation should
  // land at the latest message, not at the top. The fix adds a one-shot
  // mount-time scrollIntoView that fires when messages first become
  // non-empty.
  it("scrolls the bottom anchor into view on initial render with messages", () => {
    const scrollSpy = vi.fn();
    // jsdom doesn't implement scrollIntoView; install a tracking spy.
    HTMLElement.prototype.scrollIntoView = scrollSpy;
    render(<ChatHistoryCard messages={sampleMessages} />);
    expect(scrollSpy).toHaveBeenCalled();
    // First call must use behavior: "instant" so initial-load doesn't
    // animate a long scroll-down.
    expect(scrollSpy.mock.calls[0][0]).toEqual({ behavior: "instant" });
  });

  it("does NOT scroll on initial render when messages is empty", () => {
    const scrollSpy = vi.fn();
    HTMLElement.prototype.scrollIntoView = scrollSpy;
    render(<ChatHistoryCard messages={[]} />);
    expect(scrollSpy).not.toHaveBeenCalled();
  });

  it("creates an IntersectionObserver to track the bottom anchor", () => {
    let constructed = false;
    class TrackingObserver {
      // eslint-disable-next-line @typescript-eslint/no-unused-vars, @typescript-eslint/no-explicit-any
      constructor(_cb: any, _opts?: any) {
        constructed = true;
      }
      observe(): void {}
      unobserve(): void {}
      disconnect(): void {}
      takeRecords(): unknown[] {
        return [];
      }
    }
    vi.stubGlobal("IntersectionObserver", TrackingObserver);
    render(<ChatHistoryCard messages={sampleMessages} />);
    expect(constructed).toBe(true);
  });
});
