// services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx
//
// D-32: right-card initial state for the Conversation Detail page.
// Always visible until the user clicks an AI message; on click the
// parent page swaps this for TurnDetailCard (D-09 right-pane swap).
//
// Compact single-column layout; no expand/collapse. Fields per CONV-08:
// user_name + status + started_at + ended_at? + last_activity + total
// messages + total tool calls + total tokens? + agents involved.
//
// XSS note (T-07-11-03): user_name comes from backend; React auto-
// escapes via text content. agents_involved badges are also text-only.

import { formatDateTime } from "../../lib/format";
import type { ConversationSummary } from "../../types/api";

type Props = { conversation: ConversationSummary };

export default function ConversationInfoCard({ conversation }: Props) {
  return (
    <aside className="rounded-2xl bg-white dark:bg-gray-dark p-6 space-y-4 overflow-y-auto">
      <h2 className="text-base font-semibold leading-tight">
        Conversation overview
      </h2>
      <dl className="space-y-3 text-sm">
        <Row label="User name" value={conversation.user_name} />
        <Row
          label="Status"
          value={conversation.status === "active" ? "Active" : "Ended"}
        />
        <Row label="Started at" value={formatDateTime(conversation.created_at)} />
        {conversation.ended_at && (
          <Row label="Ended at" value={formatDateTime(conversation.ended_at)} />
        )}
        <Row label="Last activity" value={formatDateTime(conversation.last_activity_at)} />
        <Row label="Total messages" value={String(conversation.total_turns)} />
        <Row
          label="Total tool calls"
          value={String(conversation.total_tool_calls)}
        />
        {conversation.total_tokens !== null && (
          <Row
            label="Total tokens"
            value={conversation.total_tokens.toLocaleString()}
          />
        )}
        <div>
          <dt className="text-xs text-gray-500 dark:text-gray-400">Agents involved</dt>
          <dd className="flex flex-wrap gap-1 mt-1">
            {conversation.agents_involved.map((a) => (
              <span
                key={a}
                className="text-xs rounded-full bg-brand-50 dark:bg-brand-500/10 text-brand-500 px-2 py-0.5"
              >
                {a}
              </span>
            ))}
          </dd>
        </div>
      </dl>
    </aside>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <dt className="text-xs text-gray-500 dark:text-gray-400">{label}</dt>
      <dd className="text-sm font-medium tabular-nums">{value}</dd>
    </div>
  );
}
