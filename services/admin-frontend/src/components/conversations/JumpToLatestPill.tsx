// services/admin-frontend/src/components/conversations/JumpToLatestPill.tsx
//
// D-15 floating pill at bottom-centre of the chat history card.
// UI-SPEC §"Primary CTAs" line 188 — verbatim text "↓ Jump to latest".
// Visible only when scrolled up from bottom (parent ChatHistoryCard
// gates rendering via the IntersectionObserver state).
//
// Layout: absolute positioned to the parent container (ChatHistoryCard
// uses `relative` on its outer wrapper), bottom-4 + left-1/2 +
// -translate-x-1/2 for centred placement above the chat input area.
// min-h-11 keeps the D-41 mobile tap target compliant.

type Props = { onClick: () => void };

export default function JumpToLatestPill({ onClick }: Props) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="absolute left-1/2 -translate-x-1/2 bottom-4 inline-flex items-center gap-2 rounded-full bg-brand-500 hover:bg-brand-600 text-white px-4 py-2 text-sm font-semibold shadow-lg transition-colors min-h-11 z-10"
    >
      ↓ Jump to latest
    </button>
  );
}
