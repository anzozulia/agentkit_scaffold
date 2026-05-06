// services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
//
// D-09 right-pane swap target. Renders after the user clicks an AI
// message bubble in ChatHistoryCard.
//
// Layout (quick task 260506-wub):
//   The aside is a flex-column with `h-full` (consumes the bounded
//   height set on the motion.div wrapper in Detail.tsx). The header
//   chrome — close button + "Turn details" heading — is a
//   `flex-shrink-0` row that stays pinned at the top. The body
//   (metadata rows, error block, tool calls list) lives in a
//   `flex-1 overflow-y-auto` sibling and scrolls underneath. The
//   header bg matches the card bg so scrolling content does not
//   bleed through. This solves the "lose the close button when a
//   large tool result (e.g. search_products ~132 products of JSON)
//   pushes the header off-screen" UX bug.
//
// Close action (quick task 260506-wub):
//   Header carries an icon-only `lucide:X` close button with
//   aria-label "Close turn details". onBack still hands control back
//   to ConversationInfoCard (the right-pane overview). Touch target
//   ≥ 44px via min-w-11 min-h-11 — UI-SPEC accessibility.
//
// Date formatting (quick task 260506-wub):
//   started_at / completed_at rendered via formatDateTime
//   ("HH:mm dd.MM.yyyy"), matching ConversationInfoCard.

import { X } from "lucide-react";
import ToolCallCard from "./ToolCallCard";
import { formatDateTime, formatDuration } from "../../lib/format";
import type { TurnDetail } from "../../types/api";

type Props = { turn: TurnDetail; onBack: () => void };

export default function TurnDetailCard({ turn, onBack }: Props) {
  return (
    <aside className="rounded-2xl bg-white dark:bg-gray-dark flex flex-col h-full overflow-hidden">
      <div className="flex items-center gap-3 flex-shrink-0 px-6 pt-6 pb-3 border-b border-gray-100 dark:border-gray-800 bg-white dark:bg-gray-dark">
        <button
          type="button"
          onClick={onBack}
          aria-label="Close turn details"
          className="inline-flex items-center justify-center min-w-11 min-h-11 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
        >
          <X className="w-5 h-5 text-brand-500" aria-hidden />
        </button>
        <h2 className="text-base font-semibold leading-tight">Turn details</h2>
      </div>
      <div className="flex-1 min-h-0 overflow-y-auto px-6 pt-4 pb-6 space-y-4">
        <dl className="space-y-2 text-sm">
          <Row label="Agent" value={turn.agent_name} />
          {turn.model && <Row label="Model" value={turn.model} />}
          <Row label="Started at" value={formatDateTime(turn.started_at)} />
          {turn.completed_at && (
            <Row label="Completed at" value={formatDateTime(turn.completed_at)} />
          )}
          {turn.duration_ms !== null && (
            <Row label="Duration" value={formatDuration(turn.duration_ms)} />
          )}
          {turn.input_tokens !== null && (
            <Row
              label="Prompt tokens"
              value={turn.input_tokens.toLocaleString()}
            />
          )}
          {turn.output_tokens !== null && (
            <Row
              label="Completion tokens"
              value={turn.output_tokens.toLocaleString()}
            />
          )}
          {turn.reasoning_tokens !== null && (
            <Row
              label="Reasoning tokens"
              value={turn.reasoning_tokens.toLocaleString()}
            />
          )}
        </dl>
        {turn.error && (
          <div className="rounded-lg border border-error-500 bg-error-500/10 p-3">
            <p className="text-xs font-semibold text-error-500">Turn failed</p>
            <pre className="text-xs font-mono text-error-500 mt-1 whitespace-pre-wrap break-words">
              {turn.error}
            </pre>
          </div>
        )}
        {turn.tool_calls.length > 0 && (
          <div>
            <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 mb-2">
              Tool calls ({turn.tool_calls.length})
            </p>
            <div className="space-y-2">
              {turn.tool_calls.map((tc) => (
                <ToolCallCard key={tc.id} toolCall={tc} />
              ))}
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <dt className="text-xs text-gray-500 dark:text-gray-400">{label}</dt>
      <dd className="text-sm tabular-nums">{value}</dd>
    </div>
  );
}
