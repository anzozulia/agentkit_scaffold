// services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
//
// D-09 right-pane swap target. Renders after the user clicks an AI
// message bubble in ChatHistoryCard. Header carries an icon-only
// `lucide:ArrowLeft` back button (UI-SPEC §"Primary CTAs" line 189)
// with verbatim aria-label "Back to conversation overview". Body shows
// turn metadata (agent / model / timing / tokens) plus a list of
// ToolCallCards (D-12) when the turn has tool calls.
//
// Touch target ≥ 44px via min-w-11 min-h-11 — UI-SPEC accessibility.

import { ArrowLeft } from "lucide-react";
import ToolCallCard from "./ToolCallCard";
import { formatDuration } from "../../lib/format";
import type { TurnDetail } from "../../types/api";

type Props = { turn: TurnDetail; onBack: () => void };

export default function TurnDetailCard({ turn, onBack }: Props) {
  return (
    <aside className="rounded-2xl bg-white dark:bg-gray-dark p-6 space-y-4 overflow-y-auto">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onBack}
          aria-label="Back to conversation overview"
          className="inline-flex items-center justify-center min-w-11 min-h-11 rounded-lg hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
        >
          <ArrowLeft className="w-5 h-5 text-brand-500" aria-hidden />
        </button>
        <h2 className="text-base font-semibold leading-tight">Turn details</h2>
      </div>
      <dl className="space-y-2 text-sm">
        <Row label="Agent" value={turn.agent_name} />
        {turn.model && <Row label="Model" value={turn.model} />}
        <Row label="Started at" value={turn.started_at} />
        {turn.completed_at && (
          <Row label="Completed at" value={turn.completed_at} />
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
