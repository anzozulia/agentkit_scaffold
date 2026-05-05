// services/admin-frontend/src/pages/Conversations/Detail.tsx
//
// Phase 7 07-11: static (snapshot-only) Conversation Detail page.
// Two-card layout (D-09): chat history left, info card right; right
// card swaps to TurnDetailCard when an AI message is clicked. Below
// `lg` the layout stacks vertically (D-41 mobile pass / Pitfall #23).
//
// Phase 7 07-12: Live mode wired on top via useConversationStream
// (Pitfall #15 mitigation). Header row carries the LiveToggle; D-10
// initialises ON for active conversations / OFF & DISABLED for ended.
// The hook updates the same `['conversation', id]` query cache via
// queryClient.setQueryData so the existing render path is unchanged.
//
// `staleTime: 0` per-query override (D-27): refetch on mount because
// 07-12's WS handler owns the cache for the live phase; we don't want
// a 30s background refetch fight. The default queryClient staleTime
// (30_000) does NOT apply here.

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useParams } from "react-router";
import ChatHistoryCard from "../../components/conversations/ChatHistoryCard";
import ConversationInfoCard from "../../components/conversations/ConversationInfoCard";
import LiveToggle from "../../components/conversations/LiveToggle";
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
  const [live, setLive] = useState<boolean>(false);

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

  // D-10: Live ON for active conversations / OFF (and disabled in the
  // toggle component) for ended. We initialise on the first successful
  // detail load; the user can toggle off any time.
  const status = query.data?.conversation.status;
  useEffect(() => {
    if (status) {
      setLive(status === "active");
    }
  }, [status]);

  // Pitfall #15 mitigation — single source of truth via setQueryData.
  // The hook is a no-op when conversationId is empty or live=false.
  useConversationStream(id ?? "", live && !!id);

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
    <div className="p-6 flex flex-col gap-4 h-[calc(100vh-4rem)]">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-semibold leading-tight">
          {query.data.conversation.user_name} — Conversation
        </h1>
        <LiveToggle
          status={query.data.conversation.status}
          value={live}
          onChange={setLive}
        />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-[1fr_400px] gap-6 flex-1 min-h-0">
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
    </div>
  );
}
