// services/admin-frontend/src/hooks/__tests__/useConversationStream.test.ts
//
// Behaviour tests for the load-bearing useConversationStream hook
// (Phase 7 07-12 Task 1) + the pure mergeFrame function. Encodes the
// 5 invariants from RESEARCH §3 lines 805-812:
//
//   1. ONLY writer to ['conversation', id] cache: queryClient.setQueryData.
//   2. WS instance lives in useRef (not state) — Strict-Mode safe.
//   3. Snapshot frame REPLACES cache (D-35).
//   4. Live frames DEEP-MERGE by id matching.
//   5. Reconnect is silent (D-11) — hook returns void.
//
// Pitfall #15 mitigation: the WS handler is the ONE seam between live
// frames and the cache. The pure mergeFrame function exists so each
// frame-shape transition can be unit-tested without spinning up a
// WebSocket harness.

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import { act, renderHook } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  installMockWebSocket,
  uninstallMockWebSocket,
  getLastMockSocket,
  MockWebSocket,
} from "../../test/mockWebSocket";
import { mergeFrame, useConversationStream } from "../useConversationStream";
import type {
  ConversationDetailResponse,
  ToolCallDetail,
  TurnDetail,
} from "../../types/api";

function makeWrapper() {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0, staleTime: 0 },
      mutations: { retry: false },
    },
  });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return { client, wrapper };
}

function makeTurn(over: Partial<TurnDetail> = {}): TurnDetail {
  return {
    id: "t-1",
    agent_name: "TriageAgent",
    role: "assistant",
    content: "",
    started_at: "2026-05-04T10:00:00Z",
    completed_at: null,
    duration_ms: null,
    input_tokens: null,
    output_tokens: null,
    total_tokens: null,
    reasoning_tokens: null,
    model: "gpt-5.4",
    error: null,
    tool_calls: [],
    ...over,
  };
}

function makeToolCall(over: Partial<ToolCallDetail> = {}): ToolCallDetail {
  return {
    id: "tc-1",
    tool_name: "lookup_order",
    args: {},
    result: null,
    started_at: "2026-05-04T10:00:00Z",
    completed_at: "2026-05-04T10:00:01Z",
    duration_ms: 50,
    error: null,
    ...over,
  };
}

function makeDetail(
  over: Partial<ConversationDetailResponse> = {},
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
      total_turns: 0,
      total_tool_calls: 0,
      total_input_tokens: null,
      total_output_tokens: null,
      total_tokens: null,
      agents_involved: [],
    },
    turns: [],
    chatkit_items: [],
    ...over,
  };
}

beforeEach(() => {
  installMockWebSocket();
  vi.stubEnv("VITE_BACKEND_URL", "http://localhost:8000");
  try {
    localStorage.setItem("jwt", "abc");
  } catch {
    /* ignore */
  }
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
});

afterEach(() => {
  uninstallMockWebSocket();
  vi.unstubAllEnvs();
  try {
    localStorage.clear();
  } catch {
    /* ignore */
  }
  vi.useRealTimers();
});

describe("useConversationStream", () => {
  it("opens WebSocket with Bearer.<jwt> subprotocol", () => {
    const { wrapper } = makeWrapper();
    renderHook(() => useConversationStream("c-1", true), { wrapper });
    const ws = getLastMockSocket();
    expect(ws.url).toMatch(/\/api\/admin\/ws\/conversations\/c-1$/);
    expect(ws.url.startsWith("ws://")).toBe(true);
    expect(ws.protocols).toEqual(["Bearer.abc"]);
  });

  it("does not open WebSocket when enabled=false", () => {
    const { wrapper } = makeWrapper();
    renderHook(() => useConversationStream("c-1", false), { wrapper });
    expect(MockWebSocket.instances.length).toBe(0);
  });

  it("does not open WebSocket when no JWT", () => {
    try {
      localStorage.clear();
    } catch {
      /* ignore */
    }
    const { wrapper } = makeWrapper();
    renderHook(() => useConversationStream("c-1", true), { wrapper });
    expect(MockWebSocket.instances.length).toBe(0);
  });

  it("snapshot frame REPLACES cache", () => {
    const { wrapper, client } = makeWrapper();
    renderHook(() => useConversationStream("c-1", true), { wrapper });
    const ws = getLastMockSocket();
    const snapshotData = makeDetail({
      turns: [makeTurn({ id: "t-snap" })],
    });
    act(() => {
      ws.dispatchMessage({
        seq: 1,
        server_ts: "2026-05-04T10:00:00Z",
        type: "snapshot",
        data: snapshotData,
      });
    });
    expect(client.getQueryData(["conversation", "c-1"])).toEqual(snapshotData);
  });

  it("ping frame is a no-op (cache unchanged)", () => {
    const { wrapper, client } = makeWrapper();
    renderHook(() => useConversationStream("c-1", true), { wrapper });
    const ws = getLastMockSocket();
    const seeded = makeDetail({ turns: [makeTurn({ id: "t-1" })] });
    client.setQueryData(["conversation", "c-1"], seeded);
    act(() => {
      ws.dispatchMessage({
        seq: 99,
        server_ts: "2026-05-04T10:00:00Z",
        type: "ping",
        data: {},
      });
    });
    expect(client.getQueryData(["conversation", "c-1"])).toEqual(seeded);
  });

  it("turn_started appends a new turn to the cache", () => {
    const { wrapper, client } = makeWrapper();
    renderHook(() => useConversationStream("c-1", true), { wrapper });
    const ws = getLastMockSocket();
    client.setQueryData(
      ["conversation", "c-1"],
      makeDetail({ turns: [makeTurn({ id: "t-1" })] }),
    );
    act(() => {
      ws.dispatchMessage({
        seq: 2,
        server_ts: "2026-05-04T10:00:01Z",
        type: "turn_started",
        data: {
          turn_id: "t-2",
          agent_name: "OrderLookupAgent",
          started_at: "2026-05-04T10:00:01Z",
          model: "gpt-5.4",
          role: "assistant",
        },
      });
    });
    const cached = client.getQueryData<ConversationDetailResponse>([
      "conversation",
      "c-1",
    ]);
    expect(cached?.turns).toHaveLength(2);
    expect(cached?.turns[1].id).toBe("t-2");
    expect(cached?.turns[1].agent_name).toBe("OrderLookupAgent");
  });

  it("turn_completed updates an existing turn by id", () => {
    const { wrapper, client } = makeWrapper();
    renderHook(() => useConversationStream("c-1", true), { wrapper });
    const ws = getLastMockSocket();
    client.setQueryData(
      ["conversation", "c-1"],
      makeDetail({
        turns: [makeTurn({ id: "t-1", completed_at: null, content: "" })],
      }),
    );
    act(() => {
      ws.dispatchMessage({
        seq: 3,
        server_ts: "2026-05-04T10:00:02Z",
        type: "turn_completed",
        data: {
          turn_id: "t-1",
          completed_at: "2026-05-04T10:00:02Z",
          duration_ms: 150,
          input_tokens: 12,
          output_tokens: 8,
          total_tokens: 20,
          reasoning_tokens: null,
          content: "Hello there",
          error: null,
        },
      });
    });
    const cached = client.getQueryData<ConversationDetailResponse>([
      "conversation",
      "c-1",
    ]);
    expect(cached?.turns).toHaveLength(1);
    expect(cached?.turns[0].completed_at).toBe("2026-05-04T10:00:02Z");
    expect(cached?.turns[0].content).toBe("Hello there");
    expect(cached?.turns[0].total_tokens).toBe(20);
  });

  it("tool_call_started appends to the parent turn's tool_calls", () => {
    const { wrapper, client } = makeWrapper();
    renderHook(() => useConversationStream("c-1", true), { wrapper });
    const ws = getLastMockSocket();
    client.setQueryData(
      ["conversation", "c-1"],
      makeDetail({ turns: [makeTurn({ id: "t-1", tool_calls: [] })] }),
    );
    act(() => {
      ws.dispatchMessage({
        seq: 4,
        server_ts: "2026-05-04T10:00:01.500Z",
        type: "tool_call_started",
        data: {
          turn_id: "t-1",
          tool_call_id: "tc-1",
          tool_name: "lookup_order",
          args: { order_id: "ord-7" },
          started_at: "2026-05-04T10:00:01.500Z",
        },
      });
    });
    const cached = client.getQueryData<ConversationDetailResponse>([
      "conversation",
      "c-1",
    ]);
    expect(cached?.turns[0].tool_calls).toHaveLength(1);
    expect(cached?.turns[0].tool_calls[0].id).toBe("tc-1");
    expect(cached?.turns[0].tool_calls[0].tool_name).toBe("lookup_order");
  });

  it("cleanup closes WS on unmount", () => {
    const { wrapper } = makeWrapper();
    const { unmount } = renderHook(
      () => useConversationStream("c-1", true),
      { wrapper },
    );
    const ws = getLastMockSocket();
    expect(ws.closed).toBe(false);
    unmount();
    expect(ws.closed).toBe(true);
  });

  it("reconnects with exponential backoff on close", () => {
    const { wrapper } = makeWrapper();
    renderHook(() => useConversationStream("c-1", true), { wrapper });
    expect(MockWebSocket.instances.length).toBe(1);
    // First close → schedule reconnect for 1000ms (attempt 0).
    act(() => {
      getLastMockSocket().dispatchClose();
    });
    expect(MockWebSocket.instances.length).toBe(1);
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(MockWebSocket.instances.length).toBe(2);
    // Second close → schedule reconnect for 2000ms (attempt 1).
    act(() => {
      getLastMockSocket().dispatchClose();
    });
    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(MockWebSocket.instances.length).toBe(3);
  });

  it("turn_started de-dups when the turn id already exists", () => {
    const { wrapper, client } = makeWrapper();
    renderHook(() => useConversationStream("c-1", true), { wrapper });
    const ws = getLastMockSocket();
    client.setQueryData(
      ["conversation", "c-1"],
      makeDetail({ turns: [makeTurn({ id: "t-1" })] }),
    );
    act(() => {
      ws.dispatchMessage({
        seq: 5,
        server_ts: "2026-05-04T10:00:00Z",
        type: "turn_started",
        data: {
          turn_id: "t-1",
          agent_name: "TriageAgent",
          started_at: "2026-05-04T10:00:00Z",
          model: null,
          role: "assistant",
        },
      });
    });
    const cached = client.getQueryData<ConversationDetailResponse>([
      "conversation",
      "c-1",
    ]);
    expect(cached?.turns).toHaveLength(1);
  });

  it("hook returns void (no UI state per D-11)", () => {
    const { wrapper } = makeWrapper();
    const { result } = renderHook(
      () => useConversationStream("c-1", true),
      { wrapper },
    );
    expect(result.current).toBeUndefined();
  });
});

describe("mergeFrame (pure)", () => {
  const baseCache = (): ConversationDetailResponse => makeDetail();

  it("turn_completed updates timings + tokens by id", () => {
    const cache = makeDetail({
      turns: [makeTurn({ id: "t-1", completed_at: null, content: "" })],
    });
    const result = mergeFrame(cache, {
      seq: 1,
      server_ts: "2026-05-04T10:00:02Z",
      type: "turn_completed",
      data: {
        turn_id: "t-1",
        completed_at: "2026-05-04T10:00:02Z",
        duration_ms: 200,
        input_tokens: 5,
        output_tokens: 3,
        total_tokens: 8,
        reasoning_tokens: null,
        content: "Done",
        error: null,
      },
    });
    expect(result.turns[0].completed_at).toBe("2026-05-04T10:00:02Z");
    expect(result.turns[0].content).toBe("Done");
    expect(result.turns[0].total_tokens).toBe(8);
  });

  it("tool_call_completed updates an existing tool call by id", () => {
    const cache = makeDetail({
      turns: [
        makeTurn({
          id: "t-1",
          tool_calls: [makeToolCall({ id: "tc-1", result: null, error: null })],
        }),
      ],
    });
    const result = mergeFrame(cache, {
      seq: 2,
      server_ts: "2026-05-04T10:00:01.150Z",
      type: "tool_call_completed",
      data: {
        turn_id: "t-1",
        tool_call_id: "tc-1",
        completed_at: "2026-05-04T10:00:01.150Z",
        duration_ms: 50,
        result: { status: "shipped" },
        error: null,
      },
    });
    expect(result.turns[0].tool_calls[0].result).toEqual({
      status: "shipped",
    });
    expect(result.turns[0].tool_calls[0].duration_ms).toBe(50);
  });

  it("handoff frame returns the cache unchanged", () => {
    const cache = baseCache();
    const result = mergeFrame(cache, {
      seq: 3,
      server_ts: "2026-05-04T10:00:00Z",
      type: "handoff",
      data: {
        from_agent: "TriageAgent",
        to_agent: "OrderLookupAgent",
        turn_id: "t-1",
      },
    });
    expect(result).toBe(cache);
  });
});

// ============================================================================
// Phase 7.2-14 — mergeFrame: user_message_added regression-lock
// ============================================================================
//
// Locks in commit 4c9d5b7 (Store-internal UserMessageAdded publish + FE merge)
// and d0927c9 (Z-suffixed UTC on the wire). Uses a real ChatKit user_message
// segment-array fixture pulled from the 2026-05-06 UAT DB row format
// (Phase 7.1 plan-spec-drift guard — no hand-sketched flat shapes).
// ============================================================================

describe("mergeFrame: user_message_added", () => {
  // Real ChatKit user_message data blob shape — matches the JSONB stored in
  // chatkit_items.data after a /api/chatkit POST during 2026-05-06 UAT.
  // Z-suffixed created_at is the post-d0927c9 wire contract.
  const REAL_USER_MESSAGE_DATA = {
    id: "msg_abc123",
    type: "user_message",
    content: [{ type: "input_text", text: "Hi from test" }],
    thread_id: "f5239241-79f9-42e8-891d-e4b3ab0c2590",
    created_at: "2026-05-06T08:04:37.091156Z",
    attachments: [],
    quoted_text: "",
    inference_options: { model: null, tool_choice: null },
  };

  function makeUserMessageFrame(
    over: {
      chatkit_item_id?: string;
      created_at?: string;
      data?: Record<string, unknown>;
      seq?: number;
    } = {},
  ) {
    return {
      seq: over.seq ?? 1,
      server_ts: "2026-05-06T08:04:37.200Z",
      type: "user_message_added" as const,
      data: {
        chatkit_item_id: over.chatkit_item_id ?? "msg_abc123",
        conversation_id: "c-1",
        created_at: over.created_at ?? "2026-05-06T08:04:37.091156Z",
        data: over.data ?? REAL_USER_MESSAGE_DATA,
      },
    };
  }

  it("appends a user_message_added to chatkit_items", () => {
    const cache = makeDetail(); // chatkit_items: []
    const result = mergeFrame(cache, makeUserMessageFrame());
    expect(result.chatkit_items).toHaveLength(1);
    expect(result.chatkit_items[0].id).toBe("msg_abc123");
    expect(result.chatkit_items[0].role).toBe("user");
    expect(result.chatkit_items[0].content).toEqual(REAL_USER_MESSAGE_DATA);
  });

  it("is idempotent on duplicate chatkit_item_id", () => {
    const cache = makeDetail();
    const frame = makeUserMessageFrame();
    const once = mergeFrame(cache, frame);
    const twice = mergeFrame(once, frame);
    expect(twice.chatkit_items).toHaveLength(1);
    // Idempotency contract: same id → same reference (no churn).
    expect(twice).toBe(once);
  });

  it("preserves existing chatkit_items and appends in order", () => {
    const prior = {
      id: "msg_prior",
      role: "user",
      content: { type: "user_message", content: [] },
      created_at: "2026-05-06T08:00:00.000000Z",
    };
    const cache = makeDetail({ chatkit_items: [prior] });
    const result = mergeFrame(cache, makeUserMessageFrame());
    // Insertion order preserved (sort happens in Detail.tsx's buildMessages,
    // NOT in mergeFrame).
    expect(result.chatkit_items).toHaveLength(2);
    expect(result.chatkit_items[0].id).toBe("msg_prior");
    expect(result.chatkit_items[1].id).toBe("msg_abc123");
  });

  it("Z-suffixed created_at survives the round-trip", () => {
    const cache = makeDetail();
    const inputCreatedAt = "2026-05-06T08:04:37.091156Z";
    const result = mergeFrame(
      cache,
      makeUserMessageFrame({ created_at: inputCreatedAt }),
    );
    // No parsing / reformatting — the FE merge must pass the wire string
    // through verbatim so the Detail.tsx sort uses exactly the same value
    // as the REST snapshot (the d0927c9 contract).
    expect(result.chatkit_items[0].created_at).toBe(inputCreatedAt);
    expect(result.chatkit_items[0].created_at.endsWith("Z")).toBe(true);
  });
});
