// services/admin-frontend/src/components/shared/EmptyState.tsx
//
// Reusable empty-state copy for any panel that has no data in its current
// range/filter selection. Phase 7 D-35: per-panel empty/loading/error
// triplet consumed by Dashboard (07-09), Conversations List (07-10/11),
// Conversation Detail (07-12), and Agents pages (07-13/14).
//
// Verbatim copy patterns documented in 07-UI-SPEC.md §"Empty states"
// (lines 196-204). Heading + message stay project-controlled (T-07-09-02
// info-disclosure mitigation — never echo backend error strings here).

type Props = {
  heading?: string;
  message: string;
};

export default function EmptyState({ heading, message }: Props) {
  return (
    <div className="flex flex-col items-center justify-center text-center p-8 text-gray-500 dark:text-gray-400">
      {heading && (
        <p className="text-base font-semibold text-gray-700 dark:text-gray-300 mb-1">
          {heading}
        </p>
      )}
      <p className="text-sm">{message}</p>
    </div>
  );
}
