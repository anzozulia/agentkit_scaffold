// services/admin-frontend/src/lib/deriveConversationTotals.ts
//
// Quick task 260506-waz Task 2: pure helper that derives the 5 scalar
// fields ConversationInfoCard reads from a ConversationSummary at
// REST-load time, but from the LIVE turns + chatkit_items arrays once
// the WS hook has merged events into the cache.
//
// Mirrors backend semantics in services/backend/app/persistence/repos/
// conversation.py.get_full_detail() except for total_messages (Bug C
// fix 260507-0hl):
//   - total_messages    → COUNT(chatkit_items) — user + assistant bubbles.
//                          Mirrors the backend chat-history surface (left
//                          pane); falls back to fallbackSummary.total_turns
//                          when chatkit_items is empty (REST-snapshot path
//                          before any merge has run). Renamed from
//                          total_turns to make the field name match its
//                          semantics — turns include tool-only / handoff
//                          rows with empty content that don't render in the
//                          chat history pane.
//   - total_tool_calls  → COUNT(ToolCall joined on Turn)
//   - total_tokens      → SUM(Turn.total_tokens), null when sum is 0/empty
//   - last_activity_at  → max(turn.started_at, turn.completed_at,
//                              item.created_at), with summary fallback
//   - agents_involved   → DISTINCT Turn.agent_name (FE preserves
//                          first-seen order for stable streaming render)
//
// When BOTH `turns` and `chatkit_items` are empty, every field falls back
// to the passed `fallbackSummary` (the REST snapshot). This preserves
// correctness in the pathological case where the cache has no live data
// yet (e.g. initial render before snapshot frame arrives).

import type {
  ChatKitItemSummary,
  ConversationSummary,
  TurnDetail,
} from "../types/api";

export type DerivedConversationTotals = {
  total_messages: number;
  total_tool_calls: number;
  total_tokens: number | null;
  last_activity_at: string;
  agents_involved: string[];
};

export function deriveConversationTotals(
  turns: TurnDetail[],
  chatkitItems: ChatKitItemSummary[],
  fallbackSummary: ConversationSummary,
): DerivedConversationTotals {
  // total_messages — COUNT(chatkit_items) — user + assistant bubbles
  // (Bug C fix 260507-0hl). Renamed from total_turns to match the InfoCard
  // "Total messages" label semantics. Falls back to fallbackSummary.total_turns
  // when chatkitItems is empty because the snapshot wire shape doesn't carry
  // a chatkit_items count separately — the empty-arrays branch only fires
  // before any merge has run, and the first WS frame replaces the cache anyway.
  const total_messages =
    chatkitItems.length === 0
      ? fallbackSummary.total_turns
      : chatkitItems.length;

  // total_tool_calls — sum tool_calls.length across turns.
  const total_tool_calls =
    turns.length === 0
      ? fallbackSummary.total_tool_calls
      : turns.reduce((acc, t) => acc + t.tool_calls.length, 0);

  // total_tokens — sum non-null TurnDetail.total_tokens; null if no
  // contributions at all (matches backend's `int(agg.total_tokens) if
  // agg.total_tokens else None`).
  let tokensSum = 0;
  let sawAnyToken = false;
  for (const t of turns) {
    if (t.total_tokens !== null) {
      tokensSum += t.total_tokens;
      sawAnyToken = true;
    }
  }
  const total_tokens =
    turns.length === 0
      ? fallbackSummary.total_tokens
      : sawAnyToken
        ? tokensSum
        : null;

  // last_activity_at — max ISO across turns and chatkit_items; falls back
  // to summary when both arrays are empty (or every timestamp is invalid).
  let bestIso: string | null = null;
  let bestEpoch = -Infinity;
  const consider = (iso: string | null | undefined) => {
    if (!iso) return;
    const ms = Date.parse(iso);
    if (!Number.isFinite(ms)) return;
    if (ms > bestEpoch) {
      bestEpoch = ms;
      bestIso = iso;
    }
  };
  for (const t of turns) {
    consider(t.started_at);
    consider(t.completed_at);
  }
  for (const it of chatkitItems) {
    consider(it.created_at);
  }
  const last_activity_at = bestIso ?? fallbackSummary.last_activity_at;

  // agents_involved — first-seen order, dedup'd. Empty turns → fallback
  // summary order (the snapshot).
  let agents_involved: string[];
  if (turns.length === 0) {
    agents_involved = fallbackSummary.agents_involved;
  } else {
    const seen = new Set<string>();
    const ordered: string[] = [];
    for (const t of turns) {
      if (!seen.has(t.agent_name)) {
        seen.add(t.agent_name);
        ordered.push(t.agent_name);
      }
    }
    agents_involved = ordered;
  }

  return {
    total_messages,
    total_tool_calls,
    total_tokens,
    last_activity_at,
    agents_involved,
  };
}
