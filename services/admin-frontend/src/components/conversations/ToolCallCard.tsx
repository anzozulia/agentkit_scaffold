// services/admin-frontend/src/components/conversations/ToolCallCard.tsx
//
// D-12: collapsible card per tool call rendered inside TurnDetailCard.
// Header always visible (tool_name + duration + Success/Error badge);
// click expands to show args + result + error as <pre> JSON text.
//
// Security V10 / T-07-11-01 mitigation:
// - JSON.stringify() returns a STRING; rendered inside <pre>{...}</pre>
//   as React text content; React auto-escapes any embedded markup
//   so script-style payloads inside args/result render as literal text.
//   No raw-HTML injection sink anywhere; no third-party JSON viewer
//   (would parse the JSON and render React nodes — different DOM tree
//   but still text-only). Plain pre is intentional for v1.
//
// Visual: rounded-lg border. Error tool calls get border-error-500
// (red); success/normal calls get border-gray-200 (light) /
// border-gray-800 (dark).

import { ChevronDown, ChevronRight } from "lucide-react";
import clsx from "clsx";
import { useState } from "react";
import { formatDuration } from "../../lib/format";
import type { ToolCallDetail } from "../../types/api";

type Props = { toolCall: ToolCallDetail };

export default function ToolCallCard({ toolCall }: Props) {
  const [expanded, setExpanded] = useState(false);
  const hasError = toolCall.error !== null;
  return (
    <div
      className={clsx(
        "rounded-lg border",
        hasError
          ? "border-error-500"
          : "border-gray-200 dark:border-gray-800",
      )}
    >
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left"
      >
        <span className="flex items-center gap-2 font-medium text-sm">
          {expanded ? (
            <ChevronDown className="w-4 h-4" aria-hidden />
          ) : (
            <ChevronRight className="w-4 h-4" aria-hidden />
          )}
          {toolCall.tool_name}
        </span>
        <span className="flex items-center gap-3">
          <span className="text-xs text-gray-500 dark:text-gray-400 tabular-nums">
            {formatDuration(toolCall.duration_ms)}
          </span>
          <span
            className={clsx(
              "rounded-full px-2 py-0.5 text-xs",
              hasError
                ? "bg-error-500/10 text-error-500"
                : "bg-success-500/10 text-success-500",
            )}
          >
            {hasError ? "Error" : "Success"}
          </span>
        </span>
      </button>
      {expanded && (
        <div className="border-t border-gray-200 dark:border-gray-800 px-4 py-3 space-y-3">
          <div>
            <div className="text-xs font-semibold text-gray-500 dark:text-gray-400 mb-1">
              Args
            </div>
            <pre className="text-xs font-mono bg-gray-50 dark:bg-gray-900 p-2 rounded overflow-auto">
              {JSON.stringify(toolCall.args, null, 2)}
            </pre>
          </div>
          <div>
            <div className="text-xs font-semibold text-gray-500 dark:text-gray-400 mb-1">
              Result
            </div>
            <pre className="text-xs font-mono bg-gray-50 dark:bg-gray-900 p-2 rounded overflow-auto">
              {JSON.stringify(toolCall.result, null, 2)}
            </pre>
          </div>
          {hasError && (
            <div>
              <div className="text-xs font-semibold text-error-500 mb-1">
                Error
              </div>
              <pre className="text-xs font-mono text-error-500">
                {toolCall.error}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
