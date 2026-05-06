// services/admin-frontend/src/components/conversations/__tests__/ConversationInfoCard.test.tsx
//
// Quick task 260506-waz Task 3: WS-driven integration tests for the
// right-card overview. Drives turn_started / turn_completed /
// tool_call_started / user_message_added frames via the existing
// installMockWebSocket harness and asserts InfoCard rows tick live.
//
// Mounts the real <ConversationDetailPage /> through a MemoryRouter so
// useConversationStream wires up; the snapshot frame replaces the cache
// (D-35) and subsequent live frames flow through mergeFrame and trigger
// a re-render. The InfoCard now derives its 5 scalar fields from the
// live arrays via deriveConversationTotals().

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";

import ConversationDetailPage from "../../../pages/Conversations/Detail";
import { formatDateTime } from "../../../lib/format";
import {
  getLastMockSocket,
  installMockWebSocket,
  uninstallMockWebSocket,
} from "../../../test/mockWebSocket";
import { renderWithQueryClient } from "../../../test/renderWithQueryClient";
import type { ConversationDetailResponse } from "../../../types/api";

function makeDetail(
  overrides: Partial<ConversationDetailResponse> = {},
): ConversationDetailResponse {
  return {
    conversation: {
      id: "c-1",
      user_name: "Alice",
      customer_id: "12345678-90ab-cdef-1234-567890abcdef",
      is_new_customer: false,
      created_at: "2026-05-04T10:00:00Z",
      last_activity_at: "2026-05-04T10:00:05Z",
      ended_at: null,
      title: null,
      status: "active",
      total_turns: 1,
      total_tool_calls: 0,
      total_input_tokens: 7,
      total_output_tokens: 3,
      total_tokens: 10,
      agents_involved: ["TriageAgent"],
    },
    turns: [
      {
        id: "t-1",
        agent_name: "TriageAgent",
        role: "assistant",
        content: "Hello",
        started_at: "2026-05-04T10:00:01Z",
        completed_at: "2026-05-04T10:00:05Z",
        duration_ms: 4000,
        input_tokens: 7,
        output_tokens: 3,
        total_tokens: 10,
        reasoning_tokens: null,
        model: "gpt-5.4",
        error: null,
        tool_calls: [],
      },
    ],
    chatkit_items: [
      {
        id: "i-1",
        role: "user",
        content: { text: "hi" },
        created_at: "2026-05-04T10:00:00Z",
      },
    ],
    ...overrides,
  };
}

function renderPage(detail: ConversationDetailResponse = makeDetail()) {
  (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => detail,
  });
  return renderWithQueryClient(
    <MemoryRouter initialEntries={["/conversations/c-1"]}>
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
  installMockWebSocket();
  // JSDOM gap: HTMLElement.prototype.scrollIntoView is undefined. The live
  // frames in this file grow ChatHistoryCard.messages.length, which triggers
  // ChatHistoryCard's auto-scroll effect at commit time. Without this stub
  // the unhandled TypeError tears down the React tree mid-test and the
  // assertions can no longer find the InfoCard rows. Scoped to this file
  // (vi.stubGlobal restored in afterEach via vi.unstubAllGlobals).
  if (!HTMLElement.prototype.scrollIntoView) {
    HTMLElement.prototype.scrollIntoView = function () {};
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
  uninstallMockWebSocket();
});

// Reads the <dd> sibling of the <dt> with the given label text. The
// InfoCard <Row /> structure is `<div><dt>{label}</dt><dd>{value}</dd></div>`.
function readRowValue(label: string): string {
  const dt = screen.getByText(label);
  const dd = dt.nextElementSibling;
  if (!(dd instanceof HTMLElement)) {
    throw new Error(`Row "${label}" has no <dd> sibling`);
  }
  return dd.textContent ?? "";
}

describe("ConversationInfoCard live updates", () => {
  it("renders snapshot values on initial REST resolve", async () => {
    renderPage();
    await waitFor(() => {
      expect(
        screen.getByText("Conversation overview"),
      ).toBeInTheDocument();
    });
    expect(readRowValue("Total messages")).toBe("1");
    expect(readRowValue("Total tool calls")).toBe("0");
    expect(readRowValue("Total tokens")).toBe("10");
    // TriageAgent appears in the chip list (agents_involved); could also
    // appear in the bubble's pill, so use a >=1 match.
    expect(screen.getAllByText("TriageAgent").length).toBeGreaterThanOrEqual(1);
  });

  it("turn_started adds new agent chip; user_message_added increments Total messages", async () => {
    // Bug C fix 260507-0hl: total_messages now sources from chatkit_items.length,
    // NOT turns.length. So a turn_started frame (which appends to turns[] but
    // not to chatkit_items[]) must NOT tick "Total messages" — only a frame
    // that adds a chatkit item (user_message_added) should. agents_involved
    // is unchanged: still derived from turns[] first-seen order.
    renderPage();
    await waitFor(() => {
      expect(
        screen.getByText("Conversation overview"),
      ).toBeInTheDocument();
    });

    act(() => getLastMockSocket().dispatchOpen());
    // Snapshot replaces the cache (D-35) so the merger has a known base.
    act(() =>
      getLastMockSocket().dispatchMessage({
        seq: 1,
        server_ts: "2026-05-04T10:00:06Z",
        type: "snapshot",
        data: makeDetail(),
      }),
    );

    // turn_started: appends to turns[] only. New agent chip shows up;
    // total_messages must NOT change (chatkit_items[] is unchanged).
    act(() =>
      getLastMockSocket().dispatchMessage({
        seq: 2,
        server_ts: "2026-05-04T10:00:07Z",
        type: "turn_started",
        data: {
          turn_id: "t-2",
          agent_name: "OrderAgent",
          started_at: "2026-05-04T10:00:07Z",
          model: "gpt-5.4",
          role: "assistant",
        },
      }),
    );

    await waitFor(() => {
      expect(screen.getByText("OrderAgent")).toBeInTheDocument();
    });
    expect(readRowValue("Total messages")).toBe("1"); // unchanged

    // user_message_added: appends to chatkit_items[] → total_messages ticks.
    act(() =>
      getLastMockSocket().dispatchMessage({
        seq: 3,
        server_ts: "2026-05-04T10:01:00Z",
        type: "user_message_added",
        data: {
          conversation_id: "c-1",
          chatkit_item_id: "i-2",
          created_at: "2026-05-04T10:01:00Z",
          data: { text: "follow-up" },
        },
      }),
    );

    await waitFor(() => {
      expect(readRowValue("Total messages")).toBe("2");
    });
  });

  it("turn_completed frame updates Total tokens to the new sum", async () => {
    renderPage();
    await waitFor(() => {
      expect(
        screen.getByText("Conversation overview"),
      ).toBeInTheDocument();
    });

    act(() => getLastMockSocket().dispatchOpen());
    act(() =>
      getLastMockSocket().dispatchMessage({
        seq: 1,
        server_ts: "2026-05-04T10:00:06Z",
        type: "snapshot",
        data: makeDetail(),
      }),
    );
    // New in-flight turn (no tokens yet).
    act(() =>
      getLastMockSocket().dispatchMessage({
        seq: 2,
        server_ts: "2026-05-04T10:00:07Z",
        type: "turn_started",
        data: {
          turn_id: "t-2",
          agent_name: "OrderAgent",
          started_at: "2026-05-04T10:00:07Z",
          model: "gpt-5.4",
          role: "assistant",
        },
      }),
    );

    // Turn completes: live tokens land on the cached turn row; helper
    // sums (10 + 25) = 35.
    act(() =>
      getLastMockSocket().dispatchMessage({
        seq: 3,
        server_ts: "2026-05-04T10:00:09Z",
        type: "turn_completed",
        data: {
          turn_id: "t-2",
          completed_at: "2026-05-04T10:00:09Z",
          duration_ms: 2000,
          input_tokens: 15,
          output_tokens: 10,
          total_tokens: 25,
          reasoning_tokens: null,
          content: "Sure",
          error: null,
        },
      }),
    );

    await waitFor(() => {
      expect(readRowValue("Total tokens")).toBe("35");
    });
  });

  it("tool_call_started frame increments Total tool calls", async () => {
    renderPage();
    await waitFor(() => {
      expect(
        screen.getByText("Conversation overview"),
      ).toBeInTheDocument();
    });

    act(() => getLastMockSocket().dispatchOpen());
    act(() =>
      getLastMockSocket().dispatchMessage({
        seq: 1,
        server_ts: "2026-05-04T10:00:06Z",
        type: "snapshot",
        data: makeDetail(),
      }),
    );
    // tool_call_started targets an existing turn (t-1 in the snapshot).
    act(() =>
      getLastMockSocket().dispatchMessage({
        seq: 2,
        server_ts: "2026-05-04T10:00:07Z",
        type: "tool_call_started",
        data: {
          turn_id: "t-1",
          tool_call_id: "tc-1",
          tool_name: "lookup_order",
          args: { order_id: "ord-7" },
          started_at: "2026-05-04T10:00:07Z",
        },
      }),
    );

    await waitFor(() => {
      expect(readRowValue("Total tool calls")).toBe("1");
    });
  });

  it("user_message_added frame updates Last activity to the new timestamp", async () => {
    renderPage();
    await waitFor(() => {
      expect(
        screen.getByText("Conversation overview"),
      ).toBeInTheDocument();
    });

    act(() => getLastMockSocket().dispatchOpen());
    act(() =>
      getLastMockSocket().dispatchMessage({
        seq: 1,
        server_ts: "2026-05-04T10:00:06Z",
        type: "snapshot",
        data: makeDetail(),
      }),
    );

    const newCreatedAt = "2026-05-04T10:42:00Z";
    act(() =>
      getLastMockSocket().dispatchMessage({
        seq: 2,
        server_ts: newCreatedAt,
        type: "user_message_added",
        data: {
          conversation_id: "c-1",
          chatkit_item_id: "i-2",
          created_at: newCreatedAt,
          data: { text: "follow-up" },
        },
      }),
    );

    const expectedFormatted = formatDateTime(newCreatedAt);
    await waitFor(() => {
      expect(readRowValue("Last activity")).toBe(expectedFormatted);
    });
  });
});
