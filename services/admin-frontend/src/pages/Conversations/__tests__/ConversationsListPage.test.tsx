// services/admin-frontend/src/pages/Conversations/__tests__/ConversationsListPage.test.tsx
//
// Behaviour tests for the production ConversationsListPage (Phase 7
// 07-10 Task 2). Eight tests cover skeleton loading, success rendering,
// empty/error states, chip dismiss → URL update, debounced user-name
// search, click-row → /conversations/:id navigation, and filter-change
// page reset.
//
// jsdom matchMedia stub: jsdom does not implement matchMedia; the page
// uses useMediaQuery("(min-width: 768px)") to swap between table and
// card-list views. The default stub returns desktop-true; individual
// tests can override before render if they need the card-list path.

import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";
import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { renderWithQueryClient } from "../../../test/renderWithQueryClient";
import ConversationsListPage from "../List";
import type {
  ConversationListItem,
  ConversationListResponse,
} from "../../../types/api";

function makeItem(overrides: Partial<ConversationListItem> = {}): ConversationListItem {
  return {
    id: "c-1",
    user_name: "Alice",
    created_at: "2026-05-04T12:00:00Z",
    last_activity_at: "2026-05-04T12:30:00Z",
    ended_at: null,
    status: "active",
    total_turns: 4,
    total_tool_calls: 2,
    agents: ["TriageAgent"],
    ...overrides,
  };
}

function makeResponse(
  items: ConversationListItem[],
  overrides: Partial<ConversationListResponse> = {},
): ConversationListResponse {
  return {
    items,
    page: 1,
    page_size: 50,
    total: items.length,
    has_next: false,
    ...overrides,
  };
}

function renderPage(initialEntry: string = "/conversations") {
  return renderWithQueryClient(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/conversations" element={<ConversationsListPage />} />
        <Route
          path="/conversations/:id"
          element={<div data-testid="route-detail">detail</div>}
        />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
  vi.stubEnv("VITE_BACKEND_URL", "http://localhost:8000");
  // jsdom matchMedia stub: simulate desktop unless a test overrides.
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    configurable: true,
    value: (query: string) => ({
      matches: query.includes("768px"),
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
      addListener: () => {},
      removeListener: () => {},
      dispatchEvent: () => false,
      onchange: null,
    }),
  });
  try {
    localStorage.setItem("jwt", "x");
  } catch {
    /* ignore */
  }
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.useRealTimers();
  try {
    localStorage.clear();
  } catch {
    /* ignore */
  }
});

describe("ConversationsListPage", () => {
  it("renders skeleton rows while loading", async () => {
    // Never-resolving promise keeps the query in 'loading' state.
    (fetch as ReturnType<typeof vi.fn>).mockReturnValue(new Promise(() => {}));
    const { container } = renderPage();
    // The SkeletonRow component renders a `tr` containing 6 cells with
    // the `animate-pulse` class — count those to assert >=3 skeleton rows.
    await waitFor(() => {
      const pulses = container.querySelectorAll(".animate-pulse");
      expect(pulses.length).toBeGreaterThanOrEqual(3);
    });
  });

  it("renders rows when query resolves with items", async () => {
    const items = [
      makeItem({ id: "c-a", user_name: "Alice" }),
      makeItem({ id: "c-b", user_name: "Bob" }),
    ];
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeResponse(items),
    });
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Alice")).toBeInTheDocument();
    });
    expect(screen.getByText("Bob")).toBeInTheDocument();
  });

  it("renders EmptyState when filters return no rows", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeResponse([]),
    });
    renderPage("/conversations?status=active");
    await waitFor(() => {
      expect(
        screen.getByText("No conversations match these filters."),
      ).toBeInTheDocument();
    });
  });

  it("renders ErrorPanel on 500", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 500,
    });
    renderPage();
    await waitFor(() => {
      expect(
        screen.getByText("Failed to load conversations."),
      ).toBeInTheDocument();
    });
  });

  it("status filter chip dismiss removes the param from the URL", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeResponse([makeItem()]),
    });
    const user = userEvent.setup();
    renderPage("/conversations?status=active");
    // Wait for the chip to render
    await waitFor(() => {
      expect(screen.getByText("Status: active")).toBeInTheDocument();
    });
    // Click the chip's X button (verbatim aria-label per UI-SPEC line 190)
    await user.click(
      screen.getByRole("button", { name: "Remove filter: Status: active" }),
    );
    // The next fetch URL should not carry status=
    await waitFor(() => {
      const calls = (fetch as ReturnType<typeof vi.fn>).mock.calls.map(
        (c) => c[0] as string,
      );
      const last = calls[calls.length - 1] ?? "";
      expect(last).not.toContain("status=active");
    });
  });

  it("debounces user-name search 300ms before pushing to URL", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeResponse([makeItem()]),
    });
    renderPage();
    // Wait for initial fetch (TanStack Query mounts + fires queryFn)
    await waitFor(() => {
      expect(
        (fetch as ReturnType<typeof vi.fn>).mock.calls.length,
      ).toBeGreaterThan(0);
    });
    // Use fireEvent.change to populate the input synchronously (avoids
    // userEvent's internal scheduled timers fighting fake timers).
    await act(async () => {
      fireEvent.change(screen.getByLabelText("User name search"), {
        target: { value: "alice" },
      });
    });
    // Immediately after typing, no new fetch with user_name=alice yet
    // (the debounce setTimeout has been queued but not fired).
    const callsRightAfterTyping = (
      fetch as ReturnType<typeof vi.fn>
    ).mock.calls.map((c) => c[0] as string);
    expect(
      callsRightAfterTyping.some((u) => u.includes("user_name=alice")),
    ).toBe(false);
    // Advance 310ms to trigger the debounced setFilter.
    await act(async () => {
      vi.advanceTimersByTime(310);
    });
    await waitFor(() => {
      const calls = (fetch as ReturnType<typeof vi.fn>).mock.calls.map(
        (c) => c[0] as string,
      );
      expect(calls.some((u) => u.includes("user_name=alice"))).toBe(true);
    });
  });

  it("clicking a row navigates to /conversations/:id", async () => {
    const items = [makeItem({ id: "c-1", user_name: "Alice" })];
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeResponse(items),
    });
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Alice")).toBeInTheDocument();
    });
    await user.click(screen.getByText("Alice"));
    await waitFor(() => {
      expect(screen.getByTestId("route-detail")).toBeInTheDocument();
    });
  });

  it("filter change resets page to 1", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeResponse([makeItem()]),
    });
    const user = userEvent.setup();
    renderPage("/conversations?page=3&status=active");
    await waitFor(() => {
      expect(screen.getByText("Alice")).toBeInTheDocument();
    });
    // Change status from active to ended via the filter select
    await user.selectOptions(
      screen.getByLabelText("Status filter"),
      "Ended",
    );
    await waitFor(() => {
      const calls = (fetch as ReturnType<typeof vi.fn>).mock.calls.map(
        (c) => c[0] as string,
      );
      expect(
        calls.some(
          (u) => u.includes("status=ended") && u.includes("page=1"),
        ),
      ).toBe(true);
    });
  });
});
