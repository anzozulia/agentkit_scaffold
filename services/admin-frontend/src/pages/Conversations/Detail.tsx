// services/admin-frontend/src/pages/Conversations/Detail.tsx
//
// Phase 7 07-11: static (snapshot-only) Conversation Detail page.
// Two-card layout (D-09): chat history left, info card right; right
// card swaps to TurnDetailCard when an AI message is clicked. Below
// `lg` the layout stacks vertically (D-41 mobile pass / Pitfall #23).
//
// 07-12 layers Live mode + WS hook on top WITHOUT modifying this file
// (the WS handler updates the same query cache via setQueryData per
// Pitfall #15). This file must therefore be stable across that plan.
//
// `staleTime: 0` per-query override (D-27): refetch on mount because
// 07-12's WS handler will own the cache for the live phase; we don't
// want a 30s background refetch fight. The default queryClient
// staleTime (30_000) does NOT apply here — verified by Test 1 which
// asserts the GET fires on mount.

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router";
import ChatHistoryCard from "../../components/conversations/ChatHistoryCard";
import ConversationInfoCard from "../../components/conversations/ConversationInfoCard";
import TurnDetailCard from "../../components/conversations/TurnDetailCard";
import ErrorPanel from "../../components/shared/ErrorPanel";
import { apiFetch } from "../../lib/apiClient";
import type {
  ConversationDetailResponse,
  TurnDetail,
} from "../../types/api";
import type { Message } from "../../components/conversations/MessageBubble";

type RightPaneView = { type: "overview" } | { type: "turn"; turnId: string };

function extractItemText(content: Record<string, unknown>): string {
  // ChatKit user-message items typically carry {text: "..."}; fall back
  // to a JSON dump if the shape differs (researcher to record actual
  // production payload in SUMMARY).
  if (typeof content?.text === "string") return content.text;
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
  const aiMessages: Message[] = detail.turns
    .filter((t) => t.role === "assistant")
    .map((t) => ({
      id: t.id,
      role: "assistant" as const,
      content: t.content,
      agent_name: t.agent_name,
      timestamp: t.started_at,
      onAiClick: () => onAiClick(t.id),
    }));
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

  if (!id) return null;

  if (query.isLoading) {
    return (
      <div className="p-6 text-sm text-gray-500" role="status">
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
    <div className="p-6 grid grid-cols-1 lg:grid-cols-[1fr_400px] gap-6 h-[calc(100vh-4rem)]">
      <ChatHistoryCard messages={messages} />
      {rightPane.type === "overview" || !turn ? (
        <ConversationInfoCard conversation={query.data.conversation} />
      ) : (
        <TurnDetailCard
          turn={turn}
          onBack={() => setRightPane({ type: "overview" })}
        />
      )}
    </div>
  );
}
