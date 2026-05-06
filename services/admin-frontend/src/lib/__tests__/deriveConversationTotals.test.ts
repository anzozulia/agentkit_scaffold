// services/admin-frontend/src/lib/__tests__/deriveConversationTotals.test.ts
//
// Quick task 260506-waz Task 2: Unit tests for the pure helper.
//
// Mirrors the backend's get_full_detail aggregation semantics over the
// live arrays (turns + chatkit_items) with a snapshot-summary fallback.
// Cases enumerated in the plan's <behavior> block (Task 2).

import { describe, expect, it } from "vitest";
import { deriveConversationTotals } from "../deriveConversationTotals";
import type {
  ChatKitItemSummary,
  ConversationSummary,
  TurnDetail,
} from "../../types/api";

function makeSummary(
  overrides: Partial<ConversationSummary> = {},
): ConversationSummary {
  return {
    id: "c-1",
    user_name: "Alice",
    customer_id: "12345678-90ab-cdef-1234-567890abcdef",
    is_new_customer: false,
    created_at: "2026-05-04T10:00:00Z",
    last_activity_at: "2026-05-04T10:05:00Z",
    ended_at: null,
    title: null,
    status: "active",
    total_turns: 3,
    total_tool_calls: 2,
    total_input_tokens: 7,
    total_output_tokens: 8,
    total_tokens: 15,
    agents_involved: ["TriageAgent", "OrderAgent"],
    ...overrides,
  };
}

function makeTurn(overrides: Partial<TurnDetail> = {}): TurnDetail {
  return {
    id: "t-x",
    agent_name: "TriageAgent",
    role: "assistant",
    content: "",
    started_at: "2026-05-04T10:00:01Z",
    completed_at: "2026-05-04T10:00:02Z",
    duration_ms: 1000,
    input_tokens: null,
    output_tokens: null,
    total_tokens: null,
    reasoning_tokens: null,
    model: null,
    error: null,
    tool_calls: [],
    ...overrides,
  };
}

function makeItem(
  overrides: Partial<ChatKitItemSummary> = {},
): ChatKitItemSummary {
  return {
    id: "i-x",
    role: "user",
    content: { text: "hi" },
    created_at: "2026-05-04T10:00:00Z",
    ...overrides,
  };
}

describe("deriveConversationTotals", () => {
  it("falls back entirely to fallbackSummary when both arrays are empty", () => {
    const summary = makeSummary({
      total_turns: 4,
      total_tool_calls: 6,
      total_tokens: 99,
      last_activity_at: "2026-05-04T10:42:00Z",
      agents_involved: ["TriageAgent", "OrderAgent", "BillingAgent"],
    });

    const totals = deriveConversationTotals([], [], summary);

    expect(totals.total_messages).toBe(4);
    expect(totals.total_tool_calls).toBe(6);
    expect(totals.total_tokens).toBe(99);
    expect(totals.last_activity_at).toBe("2026-05-04T10:42:00Z");
    // Order preserved verbatim from the snapshot.
    expect(totals.agents_involved).toEqual([
      "TriageAgent",
      "OrderAgent",
      "BillingAgent",
    ]);
  });

  it("counts chatkit_items.length, NOT turns.length (Bug C 260507-0hl)", () => {
    // Bug C: total_messages must mirror the chat-history pane (chatkit_items),
    // not turns (which include tool-only / handoff turns with empty content
    // that don't render a bubble). With 3 turns + 4 items, total_messages MUST
    // be 4.
    const turns: TurnDetail[] = [
      makeTurn({ id: "t-1" }),
      makeTurn({ id: "t-2" }),
      makeTurn({ id: "t-3" }),
    ];
    const items: ChatKitItemSummary[] = [
      makeItem({ id: "i-1", role: "user" }),
      makeItem({ id: "i-2", role: "assistant" }),
      makeItem({ id: "i-3", role: "user" }),
      makeItem({ id: "i-4", role: "assistant" }),
    ];

    const totals = deriveConversationTotals(turns, items, makeSummary());

    expect(totals.total_messages).toBe(4);
  });

  it("sums tool_calls.length across turns", () => {
    const turns: TurnDetail[] = [
      makeTurn({
        id: "t-1",
        tool_calls: [
          { id: "tc-1" } as unknown as TurnDetail["tool_calls"][0],
          { id: "tc-2" } as unknown as TurnDetail["tool_calls"][0],
        ],
      }),
      makeTurn({
        id: "t-2",
        tool_calls: [{ id: "tc-3" } as unknown as TurnDetail["tool_calls"][0]],
      }),
      makeTurn({ id: "t-3", tool_calls: [] }),
    ];

    const totals = deriveConversationTotals(turns, [], makeSummary());

    expect(totals.total_tool_calls).toBe(3);
  });

  it("sums total_tokens skipping null contributions", () => {
    const turns: TurnDetail[] = [
      makeTurn({ id: "t-1", total_tokens: 10 }),
      makeTurn({ id: "t-2", total_tokens: null }),
      makeTurn({ id: "t-3", total_tokens: 5 }),
    ];

    const totals = deriveConversationTotals(turns, [], makeSummary());

    expect(totals.total_tokens).toBe(15);
  });

  it("returns fallback total_tokens when turns array is empty", () => {
    const summary = makeSummary({ total_tokens: null });

    const totals = deriveConversationTotals([], [], summary);

    expect(totals.total_tokens).toBeNull();
  });

  it("returns null total_tokens when all turns have null total_tokens AND fallback is null", () => {
    // Mirrors backend semantics: int(agg.total_tokens) if agg.total_tokens else None.
    // Sum of zero non-null contributions should be null, NOT 0.
    const turns: TurnDetail[] = [
      makeTurn({ id: "t-1", total_tokens: null }),
    ];

    const totals = deriveConversationTotals(
      turns,
      [],
      makeSummary({ total_tokens: null }),
    );

    expect(totals.total_tokens).toBeNull();
  });

  it("last_activity_at = max ISO across turn started_at, turn completed_at, and item created_at", () => {
    const turns: TurnDetail[] = [
      makeTurn({
        id: "t-1",
        started_at: "2026-05-04T10:00:01Z",
        completed_at: "2026-05-04T10:00:05Z",
      }),
      makeTurn({
        id: "t-2",
        started_at: "2026-05-04T10:00:08Z",
        completed_at: "2026-05-04T10:00:10Z", // <-- the latest in turns
      }),
    ];
    const items: ChatKitItemSummary[] = [
      makeItem({ id: "i-1", created_at: "2026-05-04T10:00:00Z" }),
      makeItem({ id: "i-2", created_at: "2026-05-04T10:00:11Z" }), // overall max
    ];

    const totals = deriveConversationTotals(
      turns,
      items,
      makeSummary({ last_activity_at: "2026-05-04T09:00:00Z" }),
    );

    expect(totals.last_activity_at).toBe("2026-05-04T10:00:11Z");
  });

  it("last_activity_at falls back to fallbackSummary when both arrays are empty", () => {
    const summary = makeSummary({
      last_activity_at: "2026-05-04T10:42:00Z",
    });

    const totals = deriveConversationTotals([], [], summary);

    expect(totals.last_activity_at).toBe("2026-05-04T10:42:00Z");
  });

  it("agents_involved preserves first-seen order with dedup", () => {
    const turns: TurnDetail[] = [
      makeTurn({ id: "t-1", agent_name: "TriageAgent" }),
      makeTurn({ id: "t-2", agent_name: "OrderAgent" }),
      makeTurn({ id: "t-3", agent_name: "TriageAgent" }), // duplicate, ignored
      makeTurn({ id: "t-4", agent_name: "BillingAgent" }),
    ];

    const totals = deriveConversationTotals(turns, [], makeSummary());

    expect(totals.agents_involved).toEqual([
      "TriageAgent",
      "OrderAgent",
      "BillingAgent",
    ]);
  });

  it("agents_involved with empty turns falls back to fallbackSummary verbatim", () => {
    const summary = makeSummary({
      agents_involved: ["BillingAgent", "TriageAgent"], // arbitrary order from snapshot
    });

    const totals = deriveConversationTotals([], [], summary);

    expect(totals.agents_involved).toEqual(["BillingAgent", "TriageAgent"]);
  });

  it("ignores null completed_at when computing last_activity_at; still considers started_at", () => {
    // T1 = "2026-05-04T11:00:00Z" (turn started, not yet completed)
    // T0 = "2026-05-04T10:00:00Z" (chatkit item)
    // expected last_activity_at = T1
    const turns: TurnDetail[] = [
      makeTurn({
        id: "t-1",
        started_at: "2026-05-04T11:00:00Z",
        completed_at: null,
      }),
    ];
    const items: ChatKitItemSummary[] = [
      makeItem({ id: "i-1", created_at: "2026-05-04T10:00:00Z" }),
    ];

    const totals = deriveConversationTotals(
      turns,
      items,
      makeSummary({ last_activity_at: "2026-05-04T09:00:00Z" }),
    );

    expect(totals.last_activity_at).toBe("2026-05-04T11:00:00Z");
  });
});
