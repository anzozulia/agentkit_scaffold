// services/admin-frontend/src/components/conversations/DateRangePicker.tsx
//
// Phase 7.2 item 17 polish: bespoke wrapper REWRITE around
// `react-day-picker@^9.14.0` (NOT a library swap — the library was
// already in use; the rewrite tightens presentation only).
//
// Behavior locked by 07.2-CONTEXT.md `<decisions>` and 07.2-12-PLAN.md:
// - URL-state contract preserved verbatim: from/to round-trip through
//   ISO `YYYY-MM-DD` strings via `toIso/fromIso` (Phase 6 D-27).
// - Two-month side-by-side calendar on desktop (numberOfMonths set to 2).
// - Trigger button label uses `formatDateTime` (Phase 7.2 item 14
//   helper, `HH:mm dd/MM/yyyy`) joined by Unicode `→` for visual
//   parity with item 16's AgentNamePill chain syntax.
// - Project palette via `--rdp-*` CSS variable overrides in
//   `src/index.css` (Option B per plan; keeps the component focused
//   on logic instead of polluting it with className strings).
// - Mobile-friendly tap targets inherit from rdp v9 defaults
//   (`--rdp-day-height/width: 44px`); no extra styling needed.

import { useState } from "react";
import { DayPicker } from "react-day-picker";
import { formatDateTime } from "../../lib/format";

type Props = {
  from: string | null;
  to: string | null;
  onChange: (next: { from: string | null; to: string | null }) => void;
};

// URL-state contract — DO NOT MODIFY. The `YYYY-MM-DD` slice is the
// shape `useFiltersUrl` round-trips through the URL and the backend
// `/api/admin/conversations` filter accepts (Phase 6 D-27).
function toIso(d: Date | undefined): string | null {
  return d ? d.toISOString().slice(0, 10) : null;
}

function fromIso(s: string | null): Date | undefined {
  return s ? new Date(s) : undefined;
}

export default function DateRangePicker({ from, to, onChange }: Props) {
  const [open, setOpen] = useState(false);
  const range = { from: fromIso(from), to: fromIso(to) };

  // Trigger label — formatDateTime("YYYY-MM-DDT00:00:00Z") yields
  // "00:00 DD/MM/YYYY". The HH:mm prefix conveys start-of-day boundary
  // semantics and is intentional; a date-only formatter would be a
  // separate helper (deferred — see 07.2-12-PLAN.md `<action>`).
  const label =
    from && to
      ? `${formatDateTime(`${from}T00:00:00Z`)} → ${formatDateTime(`${to}T00:00:00Z`)}`
      : "Date range";

  return (
    <div className="relative inline-block">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-dark px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
        aria-expanded={open}
        aria-label="Date range filter"
      >
        {label}
      </button>
      {open && (
        <div className="absolute z-50 mt-2 rounded-lg bg-white dark:bg-gray-dark shadow-theme-md p-3">
          <DayPicker
            mode="range"
            numberOfMonths={2}
            selected={
              range as { from: Date | undefined; to: Date | undefined }
            }
            onSelect={(r) => {
              onChange({ from: toIso(r?.from), to: toIso(r?.to) });
            }}
          />
          <div className="flex justify-end mt-2">
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="text-sm text-brand-500"
            >
              Done
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
