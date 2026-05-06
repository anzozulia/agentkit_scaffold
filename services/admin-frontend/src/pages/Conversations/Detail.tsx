// services/admin-frontend/src/pages/Conversations/Detail.tsx
//
// Phase 7 07-11: static (snapshot-only) Conversation Detail page.
// Two-card layout (D-09): chat history left, info card right; right
// card swaps to TurnDetailCard when an AI message is clicked. Below
// `lg` the layout stacks vertically (D-41 mobile pass / Pitfall #23).
//
// Phase 7 07-12: Live mode wired on top via useConversationStream
// (Pitfall #15 mitigation). Phase 7.2 item 13: the header-bar wrapper
// containing the live-mode UI control is removed and the WS stream is
// always-on for any conversation (the hook is invoked unconditionally
// when an id is present). The hook updates the same `['conversation', id]`
// query cache via queryClient.setQueryData so the existing render path
// is unchanged.
//
// `staleTime: 0` per-query override (D-27): refetch on mount because
// 07-12's WS handler owns the cache for the live phase; we don't want
// a 30s background refetch fight. The default queryClient staleTime
// (30_000) does NOT apply here.

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router";
import { AnimatePresence, motion } from "framer-motion";
import ChatHistoryCard from "../../components/conversations/ChatHistoryCard";
import ConversationInfoCard from "../../components/conversations/ConversationInfoCard";
import TurnDetailCard from "../../components/conversations/TurnDetailCard";
import ErrorPanel from "../../components/shared/ErrorPanel";
import { useConversationStream } from "../../hooks/useConversationStream";
import { apiFetch } from "../../lib/apiClient";
import type {
  ConversationDetailResponse,
  TurnDetail,
} from "../../types/api";
import type { Message } from "../../components/conversations/MessageBubble";

type RightPaneView = { type: "overview" } | { type: "turn"; turnId: string };

export function extractItemText(content: Record<string, unknown>): string {
  // ChatKit message items carry text in `content: [{type, text}, ...]`
  // (segments). type is "input_text" (user) or "output_text" (assistant).
  // Older plan-spec assumed flat {text: "..."} — keep both branches.
  if (typeof content?.text === "string") return content.text;
  const arr = content?.content;
  if (Array.isArray(arr)) {
    const parts = arr
      .map((seg) =>
        typeof seg === "object" && seg !== null && typeof (seg as { text?: unknown }).text === "string"
          ? (seg as { text: string }).text
          : "",
      )
      .filter(Boolean);
    if (parts.length > 0) return parts.join("");
  }
  return JSON.stringify(content);
}

function buildMessages(
  detail: ConversationDetailResponse,
  onAiClick: (turnId: string) => void,
): Message[] {
  // D-31: User from chatkit_items (role==='user'); AI from turns
  // (role==='assistant'). Sort the merged set by their respective
  // timestamps so the chat history is chronological.
  const userMessages: Message[] = detail.chatkit_items
    .filter((it) => it.role === "user")
    .map((it) => ({
      id: it.id,
      role: "user" as const,
      content: extractItemText(it.content),
      timestamp: it.created_at,
    }));
  // Phase 7.2 item 16 (CONTEXT D-locked): skip pure-handoff assistant turns
  // (content === "") and infer a multi-step authoring chain by walking
  // backward through any contiguous prior empty turns whose agent_name
  // differs from the IMMEDIATE successor. FE-only inference per CONTEXT
  // Claude's Discretion default; backend Turn / TurnDetail unchanged.
  const assistantTurns = detail.turns
    .filter((t) => t.role === "assistant")
    .slice()
    .sort(
      (a, b) =>
        new Date(a.started_at).getTime() - new Date(b.started_at).getTime(),
    );

  const aiMessages: Message[] = [];
  for (let i = 0; i < assistantTurns.length; i++) {
    const t = assistantTurns[i];
    if (t.content === "") continue; // skip pure-handoff turns (item 16)

    const chain: string[] = [];
    let j = i - 1;
    while (
      j >= 0 &&
      assistantTurns[j].content === "" &&
      assistantTurns[j].agent_name !== assistantTurns[j + 1].agent_name
    ) {
      chain.unshift(assistantTurns[j].agent_name);
      j--;
    }
    chain.push(t.agent_name);

    aiMessages.push({
      id: t.id,
      role: "assistant",
      content: t.content,
      agent_name: t.agent_name,
      agent_chain: chain.length > 1 ? chain : undefined,
      timestamp: t.started_at,
      onAiClick: () => onAiClick(t.id),
    });
  }
  return [...userMessages, ...aiMessages].sort(
    (a, b) =>
      new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime(),
  );
}

export default function ConversationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [rightPane, setRightPane] = useState<RightPaneView>({
    type: "overview",
  });

  const query = useQuery<ConversationDetailResponse>({
    queryKey: ["conversation", id],
    queryFn: async () => {
      const res = await apiFetch(`/api/admin/conversations/${id}`);
      if (!res.ok) {
        throw new Error(`Conversation detail failed: ${res.status}`);
      }
      return res.json();
    },
    staleTime: 0, // D-27: WS owns cache in 07-12; refetch on mount.
    enabled: !!id,
  });

  // Phase 7.2 item 13: live updates always-on; no toggle. The hook is a
  // no-op when id is empty. Pitfall #15 mitigation — single source of
  // truth via setQueryData inside the hook.
  useConversationStream(id ?? "", !!id);

  if (!id) return null;

  if (query.isLoading) {
    return (
      <div className="p-6 text-sm text-gray-500 dark:text-gray-400" role="status">
        Loading…
      </div>
    );
  }

  if (query.error || !query.data) {
    return (
      <ErrorPanel
        message="Failed to load this conversation."
        onRetry={() => query.refetch()}
      />
    );
  }

  const messages = buildMessages(query.data, (turnId) =>
    setRightPane({ type: "turn", turnId }),
  );
  const turn: TurnDetail | undefined =
    rightPane.type === "turn"
      ? query.data.turns.find((t) => t.id === rightPane.turnId)
      : undefined;

  return (
    <div className="flex flex-col gap-4 h-[calc(100dvh-7rem)] overflow-hidden">
      <div className="grid grid-cols-1 lg:grid-cols-[1fr_400px] gap-6 flex-1 min-h-0">
        <ChatHistoryCard messages={messages} />
        {/* Phase 7.2 item 9 (D-03 + D-04 LOCKED): right-pane swap animates
            via framer-motion AnimatePresence + motion.div. The wait-mode
            below sequences exit-then-enter so consecutive bubble clicks
            don't stack overlapping animations (RESEARCH Pitfall 4). Each
            motion.div has a unique key (overview literal vs per-turn id)
            so AnimatePresence detects mount/unmount and the slide-in
            fires. Locked timing per CONTEXT D-04: initial x=24/opacity=0,
            animate x=0/opacity=1, exit opacity=0, duration 0.2s easeOut. */}
        <AnimatePresence mode="wait">
          {rightPane.type === "overview" || !turn ? (
            <motion.div
              key="overview"
              initial={{ x: 24, opacity: 0 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2, ease: "easeOut" }}
              className="h-full min-h-0"
            >
              <ConversationInfoCard
                conversation={query.data.conversation}
                turns={query.data.turns}
                chatkitItems={query.data.chatkit_items}
              />
            </motion.div>
          ) : (
            <motion.div
              key={`turn-${turn.id}`}
              initial={{ x: 24, opacity: 0 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2, ease: "easeOut" }}
              className="h-full min-h-0"
            >
              <TurnDetailCard
                turn={turn}
                onBack={() => setRightPane({ type: "overview" })}
              />
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
