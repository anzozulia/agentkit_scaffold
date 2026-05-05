// services/admin-frontend/src/components/conversations/FilterChip.tsx
//
// Removable chip for an active filter (Phase 7 D-30 / 07-10 Task 1).
// Visual base: TailAdmin Badge — rounded-full pill, brand-500 border,
// brand-50 (light) / brand-500/10 (dark) fill, brand-500 text colour.
// Dismiss button: icon-only `lucide:X` with verbatim aria-label
// "Remove filter: {label}" per UI-SPEC §"Primary CTAs" line 190.
//
// XSS note (T-07-10-01 mitigation): `label` is composed by the parent
// page from `Filters` values (status / agent / user_name); React renders
// it as text content so any tampered URL string is auto-escaped. The
// aria-label is set via prop, also React-escaped.

import { X } from "lucide-react";

type Props = {
  label: string;
  onDismiss: () => void;
};

export default function FilterChip({ label, onDismiss }: Props) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-brand-500 bg-brand-50 dark:bg-brand-500/10 px-3 py-1 text-xs font-normal text-brand-500">
      {label}
      <button
        type="button"
        onClick={onDismiss}
        aria-label={`Remove filter: ${label}`}
        className="inline-flex items-center justify-center w-5 h-5 rounded-full hover:bg-brand-500/20 transition-colors"
      >
        <X className="w-3 h-3" aria-hidden />
      </button>
    </span>
  );
}
