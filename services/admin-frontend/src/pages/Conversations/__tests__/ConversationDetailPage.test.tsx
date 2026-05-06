// services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx
//
// Behaviour tests for the static (snapshot-only) Conversation Detail
// page (Phase 7 07-11 Task 2). Covers the D-09 right-pane swap +
// D-14 agent-name pill + D-31 user-right / AI-left bubble alignment
// + D-12 ToolCallCard inside TurnDetailCard + empty-state copy.
//
// 07-12 layers Live mode + WS hook on top; this file MUST remain
// untouched after that plan ships (these tests prove the static
// snapshot path is intact).

import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { renderWithQueryClient } from "../../../test/renderWithQueryClient";
import ConversationDetailPage from "../Detail";
import type { ConversationDetailResponse } from "../../../types/api";

function makeDetail(
  overrides: Partial<ConversationDetailResponse> = {},
): ConversationDetailResponse {
  return {
    conversation: {
      id: "c-1",
      user_name: "Alice",
      customer_id: "12345678-90ab-cdef-1234-567890abcdef",   // Phase 7.3 D-17
      is_new_customer: false,                                 // Phase 7.3 D-18
      created_at: "2026-05-04T10:00:00Z",
      last_activity_at: "2026-05-04T10:05:00Z",
      ended_at: null,
      title: null,
      status: "active",
      total_turns: 1,
      total_tool_calls: 1,
      total_input_tokens: 10,
      total_output_tokens: 5,
      total_tokens: 15,
      agents_involved: ["TriageAgent"],
    },
    turns: [
      {
        id: "t-1",
        agent_name: "TriageAgent",
        role: "assistant",
        content: "How can I help?",
        started_at: "2026-05-04T10:00:01Z",
        completed_at: "2026-05-04T10:00:02Z",
        duration_ms: 100,
        input_tokens: 10,
        output_tokens: 5,
        total_tokens: 15,
        reasoning_tokens: null,
        model: "gpt-5.4",
        error: null,
        tool_calls: [
          {
            id: "tc-1",
            tool_name: "lookup_order",
            args: { order_id: "ord-7" },
            result: { status: "shipped" },
            started_at: "2026-05-04T10:00:01.100Z",
            completed_at: "2026-05-04T10:00:01.150Z",
            duration_ms: 50,
            error: null,
          },
        ],
      },
    ],
    chatkit_items: [
      {
        id: "i-1",
        role: "user",
        content: { text: "Hello" },
        created_at: "2026-05-04T10:00:00Z",
      },
    ],
    ...overrides,
  };
}

function renderPage(
  initialEntry = "/conversations/c-1",
  detailOverrides: Partial<ConversationDetailResponse> = {},
) {
  (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => makeDetail(detailOverrides),
  });
  return renderWithQueryClient(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route
          path="/conversations/:id"
          element={<ConversationDetailPage />}
        />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
  vi.stubEnv("VITE_BACKEND_URL", "http://localhost:8000");
  // jsdom does not implement scrollIntoView. The 260506-wub hotfix
  // follow-up adds a mount-time scrollIntoView in ChatHistoryCard;
  // without this stub every test in this file errors at first paint.
  HTMLElement.prototype.scrollIntoView = vi.fn();
  try {
    localStorage.setItem("jwt", "x");
  } catch {
    /* ignore */
  }
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  try {
    localStorage.clear();
  } catch {
    /* ignore */
  }
});

describe("ConversationDetailPage", () => {
  it("renders ConversationInfoCard initially with summary fields", async () => {
    renderPage();
    // Wait for the GET to resolve and the right card to render.
    await waitFor(() => {
      expect(
        screen.getByText("Conversation overview"),
      ).toBeInTheDocument();
    });
    // user_name + total messages + agents_involved chips render
    expect(screen.getByText("Alice")).toBeInTheDocument();
    // total_turns is 1 — labelled "Total messages" in the info card
    expect(screen.getByText("Total messages")).toBeInTheDocument();
    // agents_involved chip renders inside info card (in addition to pill)
    const triageMatches = screen.getAllByText("TriageAgent");
    expect(triageMatches.length).toBeGreaterThanOrEqual(1);
  });

  it("clicking AI bubble swaps right pane to TurnDetailCard", async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("How can I help?")).toBeInTheDocument();
    });
    // Click the AI message bubble (role=button is set on AI bubbles only)
    await user.click(screen.getByText("How can I help?"));
    // TurnDetailCard renders "Turn details" heading + the back button
    await waitFor(() => {
      expect(screen.getByText("Turn details")).toBeInTheDocument();
    });
    expect(
      screen.getByRole("button", { name: /close turn details/i }),
    ).toBeInTheDocument();
  });

  it("close cross returns to ConversationInfoCard overview", async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("How can I help?")).toBeInTheDocument();
    });
    await user.click(screen.getByText("How can I help?"));
    await waitFor(() => {
      expect(screen.getByText("Turn details")).toBeInTheDocument();
    });
    await user.click(
      screen.getByRole("button", { name: /close turn details/i }),
    );
    await waitFor(() => {
      expect(
        screen.getByText("Conversation overview"),
      ).toBeInTheDocument();
    });
    // Turn details should be gone
    expect(screen.queryByText("Turn details")).toBeNull();
  });

  it("renders agent_name pill above each AI message", async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("How can I help?")).toBeInTheDocument();
    });
    // TriageAgent text appears at minimum twice: pill above the AI bubble +
    // chip inside the right info card. Both come from agent_name.
    const matches = screen.getAllByText("TriageAgent");
    expect(matches.length).toBeGreaterThanOrEqual(2);
  });

  it("user message bubble parent has 'items-end' (right-aligned)", async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Hello")).toBeInTheDocument();
    });
    // The MessageBubble wrapper for user messages uses items-end; walk up
    // from the bubble text to find the wrapper div.
    const userText = screen.getByText("Hello");
    // Go up 2 nodes: textNode parent (the bubble div) -> wrapper div
    const bubble = userText;
    const wrapper = bubble.parentElement;
    expect(wrapper?.className).toContain("items-end");
  });

  it("AI message bubble parent has 'items-start' (left-aligned)", async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("How can I help?")).toBeInTheDocument();
    });
    const aiText = screen.getByText("How can I help?");
    const wrapper = aiText.parentElement;
    expect(wrapper?.className).toContain("items-start");
  });

  it("renders empty-state copy when no turns AND no chatkit_items", async () => {
    renderPage("/conversations/c-1", { turns: [], chatkit_items: [] });
    await waitFor(() => {
      expect(
        screen.getByText("Conversation hasn't started."),
      ).toBeInTheDocument();
    });
    expect(
      screen.getByText("Waiting for the first message."),
    ).toBeInTheDocument();
  });

  it("renders ToolCallCard tool_name inside TurnDetailCard after AI click", async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("How can I help?")).toBeInTheDocument();
    });
    await user.click(screen.getByText("How can I help?"));
    await waitFor(() => {
      expect(screen.getByText("Turn details")).toBeInTheDocument();
    });
    // ToolCallCard renders the tool_name in its header
    expect(screen.getByText("lookup_order")).toBeInTheDocument();
  });

  // ========================================================================
  // Phase 7.3 Plan 05 — Customer-ID row (D-17 / D-21) + 'New customer' pill
  // (D-18) on ConversationInfoCard.
  // ========================================================================

  it("renders customer ID label, 8-char prefix, and lucide Copy button", async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Conversation overview")).toBeInTheDocument();
    });
    // Customer ID label renders.
    expect(screen.getByText("Customer ID")).toBeInTheDocument();
    // 8-char prefix + ellipsis ("12345678…").
    expect(screen.getByText("12345678…")).toBeInTheDocument();
    // Locked aria-label per D-17 / D-21 (lucide Copy button, NOT Unicode glyph).
    expect(screen.getByLabelText("Copy customer ID")).toBeInTheDocument();
  });

  it("Customer ID prefix span has full UUID as title attribute (tooltip)", async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Conversation overview")).toBeInTheDocument();
    });
    // The prefix span has title=full UUID per D-17 (hover-tooltip = full UUID).
    const prefix = screen.getByText("12345678…");
    expect(prefix).toHaveAttribute(
      "title",
      "12345678-90ab-cdef-1234-567890abcdef",
    );
  });

  it("clicking Copy button writes full UUID to clipboard and shows Copied toast", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    // userEvent v14 by default replaces navigator.clipboard with its own
    // simulation. Disable that via writeToClipboard:false on setup AND
    // override the clipboard mock AFTER setup so our spy survives.
    const user = userEvent.setup({ writeToClipboard: false });
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
      writable: true,
    });

    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Conversation overview")).toBeInTheDocument();
    });

    const button = screen.getByLabelText("Copy customer ID");
    await user.click(button);

    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith(
        "12345678-90ab-cdef-1234-567890abcdef",
      );
    });
    // D-17 — transient "Copied" toast appears (role=status).
    await waitFor(() => {
      expect(screen.getByText("Copied")).toBeInTheDocument();
    });
  });

  it("'New customer' pill is absent when is_new_customer is false (default)", async () => {
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Conversation overview")).toBeInTheDocument();
    });
    // Default fixture has is_new_customer=false → pill ABSENT (D-18).
    expect(screen.queryByText("New customer")).not.toBeInTheDocument();
  });

  it("'New customer' pill is present when is_new_customer is true (D-18)", async () => {
    renderPage("/conversations/c-1", {
      conversation: {
        id: "c-1",
        user_name: "Alice",
        customer_id: "12345678-90ab-cdef-1234-567890abcdef",
        is_new_customer: true,                                  // D-18 trigger
        created_at: "2026-05-04T10:00:00Z",
        last_activity_at: "2026-05-04T10:05:00Z",
        ended_at: null,
        title: null,
        status: "active",
        total_turns: 1,
        total_tool_calls: 1,
        total_input_tokens: 10,
        total_output_tokens: 5,
        total_tokens: 15,
        agents_involved: ["TriageAgent"],
      },
    });
    await waitFor(() => {
      expect(screen.getByText("Conversation overview")).toBeInTheDocument();
    });
    // D-18 — pill present when is_new_customer === true.
    expect(screen.getByText("New customer")).toBeInTheDocument();
  });

  // ========================================================================
  // Quick task 260506-wub — TurnDetailCard chrome redesign:
  //   (a) close cross + "Close turn details" aria-label (already covered above)
  //   (b) Started at / Completed at via formatDateTime
  //   (c) flex-column structure (sticky header + scrollable body)
  // ========================================================================

  it("TurnDetailCard 'Started at' row renders the formatted date", async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("How can I help?")).toBeInTheDocument();
    });
    await user.click(screen.getByText("How can I help?"));
    await waitFor(() => {
      expect(screen.getByText("Turn details")).toBeInTheDocument();
    });
    // Locate the "Started at" row's <dd> sibling and assert formatDateTime shape.
    const startedLabel = screen.getByText("Started at");
    const row = startedLabel.parentElement;
    const valueCell = row?.querySelector("dd");
    expect(valueCell).not.toBeNull();
    // formatDateTime → "HH:mm dd.MM.yyyy" (TZ-safe regex; no hardcoded TZ-specific string).
    expect(valueCell?.textContent ?? "").toMatch(
      /^\d{2}:\d{2} \d{2}\.\d{2}\.\d{4}$/,
    );
  });

  it("TurnDetailCard 'Completed at' row renders the formatted date when present", async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("How can I help?")).toBeInTheDocument();
    });
    await user.click(screen.getByText("How can I help?"));
    await waitFor(() => {
      expect(screen.getByText("Turn details")).toBeInTheDocument();
    });
    const completedLabel = screen.getByText("Completed at");
    const row = completedLabel.parentElement;
    const valueCell = row?.querySelector("dd");
    expect(valueCell).not.toBeNull();
    expect(valueCell?.textContent ?? "").toMatch(
      /^\d{2}:\d{2} \d{2}\.\d{2}\.\d{4}$/,
    );
  });

  it("TurnDetailCard header is structurally sticky/pinned (flex-column layout)", async () => {
    const user = userEvent.setup();
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("How can I help?")).toBeInTheDocument();
    });
    await user.click(screen.getByText("How can I help?"));
    await waitFor(() => {
      expect(screen.getByText("Turn details")).toBeInTheDocument();
    });
    // The close button's nearest ancestor with `flex-shrink-0` is the
    // pinned header chrome; its NEXT sibling element must be the
    // `flex-1 overflow-y-auto` body. This is a structural assertion —
    // verifies the architectural fix without coupling to specific
    // Tailwind class values beyond the three load-bearing tokens.
    const closeBtn = screen.getByRole("button", {
      name: /close turn details/i,
    });
    const header = closeBtn.closest("[class*='flex-shrink-0']");
    expect(header).not.toBeNull();
    const body = header?.nextElementSibling as HTMLElement | null;
    expect(body).not.toBeNull();
    expect(body?.className ?? "").toMatch(/overflow-y-auto/);
    expect(body?.className ?? "").toMatch(/flex-1/);
  });
});
