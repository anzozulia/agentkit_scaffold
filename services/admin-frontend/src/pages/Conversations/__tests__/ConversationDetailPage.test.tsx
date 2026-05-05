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
      screen.getByRole("button", { name: "Back to conversation overview" }),
    ).toBeInTheDocument();
  });

  it("back arrow returns to ConversationInfoCard overview", async () => {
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
      screen.getByRole("button", { name: "Back to conversation overview" }),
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
});
