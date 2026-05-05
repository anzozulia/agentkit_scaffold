// services/admin-frontend/src/components/conversations/DateRangePicker.tsx
//
// Popover with two react-day-picker v9 calendars in range mode (Phase 7
// D-30 / 07-10 Task 2). Opens from a trigger button that summarises the
// current selection ("2026-04-01 → 2026-04-30") or shows the placeholder
// "Date range" when neither bound is set.
//
// Output is ISO date strings (YYYY-MM-DD) so they round-trip through the
// URL state and the backend `/api/admin/conversations` filter contract
// (Phase 6 D-27 — date-only string filters).

import { useState } from "react";
import { DayPicker } from "react-day-picker";
import "react-day-picker/dist/style.css";

type Props = {
  from: string | null;
  to: string | null;
  onChange: (next: { from: string | null; to: string | null }) => void;
};

function toIso(d: Date | undefined): string | null {
  return d ? d.toISOString().slice(0, 10) : null;
}

function fromIso(s: string | null): Date | undefined {
  return s ? new Date(s) : undefined;
}

export default function DateRangePicker({ from, to, onChange }: Props) {
  const [open, setOpen] = useState(false);
  const range = { from: fromIso(from), to: fromIso(to) };
  const label = from && to ? `${from} → ${to}` : "Date range";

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
        <div className="absolute z-50 mt-2 rounded-lg bg-white dark:bg-gray-dark shadow-lg p-3">
          <DayPicker
            mode="range"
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
