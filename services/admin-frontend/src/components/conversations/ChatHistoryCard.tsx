// services/admin-frontend/src/components/conversations/ChatHistoryCard.tsx
//
// Static (snapshot-only) chat history card for Phase 7 07-11. 07-12
// will layer IntersectionObserver-based auto-scroll + JumpToLatestPill
// (D-15) on top — this file MUST remain stable through that change.
//
// Empty state copy (D-31 / UI-SPEC §"Empty states" line 199): heading
// "Conversation hasn't started." + body "Waiting for the first message."

import MessageBubble, { type Message } from "./MessageBubble";
import EmptyState from "../shared/EmptyState";

type Props = {
  messages: Message[];
};

export default function ChatHistoryCard({ messages }: Props) {
  if (messages.length === 0) {
    return (
      <div className="rounded-2xl bg-white dark:bg-gray-dark flex-1 min-h-0 flex items-center justify-center">
        <EmptyState
          heading="Conversation hasn't started."
          message="Waiting for the first message."
        />
      </div>
    );
  }
  return (
    <div className="rounded-2xl bg-white dark:bg-gray-dark flex-1 min-h-0 overflow-y-auto p-6 space-y-4">
      {messages.map((m) => (
        <MessageBubble key={m.id} message={m} />
      ))}
    </div>
  );
}
