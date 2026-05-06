// services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx
//
// D-32: right-card initial state for the Conversation Detail page.
// Always visible until the user clicks an AI message; on click the
// parent page swaps this for TurnDetailCard (D-09 right-pane swap).
//
// Phase 7.3 D-16 / D-17 / D-18 / D-21:
// - 'New customer' pill (D-18) shown above the <dl> when is_new_customer.
// - Customer ID row (D-17) renders 8-char prefix + lucide <Copy /> button
//   + tooltip with full UUID + transient "Copied" toast on click.
// - The Unicode copy-glyph placeholder from D-17's display string is rendered
//   as the lucide-react <Copy /> icon per D-21 amendment (visual consistency
//   with surrounding admin pages; lucide-react is already a dep).
//
// Compact single-column layout; no expand/collapse. Fields per CONV-08:
// user_name + status + started_at + ended_at? + last_activity + total
// messages + total tool calls + total tokens? + agents involved.
//
// XSS note (T-07-11-03): user_name comes from backend; React auto-
// escapes via text content. customer_id is a UUID (not user-controllable);
// agents_involved badges are also text-only.
//
// Quick task 260506-waz: ConversationSummary scalars (total_turns,
// total_tool_calls, total_tokens, last_activity_at, agents_involved)
// come from a one-shot REST snapshot. The WS hook (useConversationStream)
// merges live events into turns + chatkit_items only — the summary scalar
// fields stay frozen on the connect-time values. Derive those 5 fields
// from the live arrays at render time so the right-card overview tracks
// live state without a refetch. Mirrors backend semantics — see
// services/backend/app/persistence/repos/conversation.py.get_full_detail.

import { useMemo, useState } from "react";
import { Copy } from "lucide-react";

import { formatDateTime } from "../../lib/format";
import { deriveConversationTotals } from "../../lib/deriveConversationTotals";
import type {
  ChatKitItemSummary,
  ConversationSummary,
  TurnDetail,
} from "../../types/api";

type Props = {
  conversation: ConversationSummary;
  turns: TurnDetail[];
  chatkitItems: ChatKitItemSummary[];
};

export default function ConversationInfoCard({
  conversation,
  turns,
  chatkitItems,
}: Props) {
  // Derive at render time from the live arrays, with the snapshot summary
  // as the empty-arrays fallback. Keyed on the three inputs that affect
  // the result: turns + chatkitItems references (mergeFrame returns NEW
  // arrays so identity-compare is sufficient) plus conversation
  // .last_activity_at (the only ConversationSummary scalar that's read by
  // the helper when the live arrays are empty AND that ever changes once
  // we're on a single conversation page).
  const totals = useMemo(
    () => deriveConversationTotals(turns, chatkitItems, conversation),
    [turns, chatkitItems, conversation.last_activity_at, conversation],
  );

  return (
    <aside className="rounded-2xl bg-white dark:bg-gray-dark p-6 space-y-4 overflow-y-auto">
      <h2 className="text-base font-semibold leading-tight">
        Conversation overview
      </h2>
      {conversation.is_new_customer && (
        <span className="text-xs rounded-full bg-brand-50 dark:bg-brand-500/10 text-brand-500 px-2 py-0.5 inline-block">
          New customer
        </span>
      )}
      <dl className="space-y-3 text-sm">
        <Row label="User name" value={conversation.user_name} />
        <CustomerIdRow id={conversation.customer_id} />
        <Row
          label="Status"
          value={conversation.status === "active" ? "Active" : "Ended"}
        />
        <Row label="Started at" value={formatDateTime(conversation.created_at)} />
        {conversation.ended_at && (
          <Row label="Ended at" value={formatDateTime(conversation.ended_at)} />
        )}
        <Row label="Last activity" value={formatDateTime(totals.last_activity_at)} />
        <Row label="Total messages" value={String(totals.total_messages)} />
        <Row
          label="Total tool calls"
          value={String(totals.total_tool_calls)}
        />
        {totals.total_tokens !== null && (
          <Row
            label="Total tokens"
            value={totals.total_tokens.toLocaleString()}
          />
        )}
        <div>
          <dt className="text-xs text-gray-500 dark:text-gray-400">Agents involved</dt>
          <dd className="flex flex-wrap gap-1 mt-1">
            {totals.agents_involved.map((a) => (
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

// Phase 7.3 D-17 / D-21 — Customer ID row with prefix-truncated UUID,
// lucide <Copy /> icon button, tooltip (title attr) with full UUID,
// transient "Copied" toast on click.
//
// WR-07 — accessibility + non-secure-context fallback:
// (a) feature-detect navigator.clipboard before calling writeText. On
//     http:// or in cross-origin iframes navigator.clipboard is undefined;
//     fall back to selecting the prefix span so the user can manually copy
//     with the keyboard. We also surface a "Copy unavailable — UUID
//     selected" message via the same aria-live region so the failure is
//     not silent for sighted or screen-reader users.
// (b) keep the role="status" aria-live region MOUNTED at all times with
//     empty content; some screen readers (NVDA in particular) only
//     announce updates inside live regions that were registered at
//     initial render. Mounting the empty span on first paint and only
//     swapping its text content on click guarantees the announcement
//     fires reliably.
function CustomerIdRow({ id }: { id: string }) {
  const [toast, setToast] = useState<"" | "Copied" | "Copy unavailable">("");

  const onCopy = async () => {
    // WR-07 (a): feature-detect navigator.clipboard. Optional chaining covers
    // both "no clipboard at all" (http://) and "clipboard exists but
    // writeText is undefined" (very old Safari).
    if (navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(id);
        setToast("Copied");
        setTimeout(() => setToast(""), 1500);
        return;
      } catch {
        // Permissions-denied or DOMException — fall through to manual fallback.
      }
    }
    // Fallback: select the prefix span so the user can Cmd/Ctrl-C manually.
    // The full UUID is in the title attribute / dataset, so a manual copy
    // also works against the visible prefix's enclosing element.
    const span = document.querySelector<HTMLSpanElement>(
      `[data-customer-id="${id}"]`,
    );
    if (span) {
      const range = document.createRange();
      range.selectNodeContents(span);
      const sel = window.getSelection();
      sel?.removeAllRanges();
      sel?.addRange(range);
    }
    setToast("Copy unavailable");
    setTimeout(() => setToast(""), 1500);
  };

  const prefix = id.slice(0, 8);

  return (
    <div className="flex items-baseline justify-between gap-3">
      <dt className="text-xs text-gray-500 dark:text-gray-400">Customer ID</dt>
      <dd className="text-sm font-medium tabular-nums flex items-center gap-1">
        <span title={id} data-customer-id={id}>
          {prefix}…
        </span>
        <button
          type="button"
          onClick={onCopy}
          aria-label="Copy customer ID"
          className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
        >
          <Copy className="w-3 h-3" />
        </button>
        {/* WR-07 (b): aria-live region MOUNTED at all times with empty
             content so screen readers register it at page-load and reliably
             announce updates. Swapping textContent is what triggers the
             announcement; the conditional render approach used previously
             registered the region only on click, which NVDA/JAWS often
             miss. */}
        <span
          role="status"
          aria-live="polite"
          className="ml-1 text-xs text-brand-500"
        >
          {toast}
        </span>
      </dd>
    </div>
  );
}
