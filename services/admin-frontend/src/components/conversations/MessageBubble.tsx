// services/admin-frontend/src/components/conversations/MessageBubble.tsx
//
// D-31 chat rendering: user messages right-aligned (rounded-tr-sm,
// brand-500 fill), AI messages left-aligned (rounded-tl-sm, gray fill)
// with the AgentNamePill above (D-14). Timestamp under the bubble:
// relative by default, absolute on hover (UI-SPEC pattern).
//
// AI bubbles can be clicked to open the TurnDetailCard in the right
// pane (D-09 right-pane swap). The click target uses role="button" +
// keyboard support (Enter/Space) so screen readers + keyboard users
// can navigate. User bubbles never get the click handler.
//
// XSS note: `message.content` is rendered as React text content; backend
// returns plain strings (no HTML smuggling vector). agent_name flows to
// AgentNamePill which is also text-only.

import { useState } from "react";
import AgentNamePill from "./AgentNamePill";

export type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  agent_name?: string; // assistant-only
  agent_chain?: string[]; // Phase 7.2 item 16: multi-step chain like ["TriageAgent", "CatalogAgent"]
  timestamp: string; // ISO
  onAiClick?: () => void; // assistant-only; opens TurnDetailCard
};

export default function MessageBubble({ message }: { message: Message }) {
  const [showAbsTime, setShowAbsTime] = useState(false);
  const isUser = message.role === "user";
  const wrapperClasses = isUser
    ? "flex flex-col items-end"
    : "flex flex-col items-start";
  const bubbleClasses = isUser
    ? "rounded-2xl rounded-tr-sm bg-brand-500 text-white px-4 py-2 max-w-[75%] whitespace-pre-wrap break-words"
    : "rounded-2xl rounded-tl-sm bg-gray-100 dark:bg-gray-800 text-gray-900 dark:text-gray-100 px-4 py-2 max-w-[75%] whitespace-pre-wrap break-words";

  const isClickable = !isUser && Boolean(message.onAiClick);

  return (
    <div className={wrapperClasses}>
      {!isUser && message.agent_name && (
        <AgentNamePill agentName={message.agent_name} chain={message.agent_chain} />
      )}
      <div
        className={`${bubbleClasses} ${
          isClickable
            ? "cursor-pointer [@media(hover:hover)]:hover:ring-2 [@media(hover:hover)]:hover:ring-brand-500/30 transition-all"
            : ""
        }`}
        onClick={isClickable ? message.onAiClick : undefined}
        role={isClickable ? "button" : undefined}
        tabIndex={isClickable ? 0 : undefined}
        onKeyDown={(e) => {
          if (
            isClickable &&
            message.onAiClick &&
            (e.key === "Enter" || e.key === " ")
          ) {
            e.preventDefault();
            message.onAiClick();
          }
        }}
      >
        {message.content}
      </div>
      <span
        className="text-xs text-gray-500 mt-1"
        title={message.timestamp}
        onMouseEnter={() => setShowAbsTime(true)}
        onMouseLeave={() => setShowAbsTime(false)}
      >
        {showAbsTime ? message.timestamp : formatRelative(message.timestamp)}
      </span>
    </div>
  );
}

function formatRelative(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const min = Math.floor(diff / 60_000);
  if (min < 1) return "just now";
  if (min < 60) return `${min}m ago`;
  const h = Math.floor(min / 60);
  if (h < 24) return `${h}h ago`;
  const d = Math.floor(h / 24);
  return `${d}d ago`;
}
