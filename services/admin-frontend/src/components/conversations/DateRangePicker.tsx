// services/admin-frontend/src/components/conversations/DateRangePicker.tsx
//
// flatpickr range-mode wrapper styled to match TailAdmin's date inputs.
// Replaces the prior react-day-picker bespoke wrapper.
//
// URL-state contract preserved verbatim: from/to round-trip through ISO
// `YYYY-MM-DD` strings (Phase 6 D-27).
//
// Hotfix (quick task 260506-waz): do NOT enable altInput. flatpickr's
// altInput option renders a SECOND visible input next to the custom
// `render`-prop input, producing a duplicate date-field display. The
// custom calendar-icon input is the single source of display truth;
// URL state stays ISO via the onChange handler.

import { useId } from "react";
import Flatpickr from "react-flatpickr";
import { CalendarDays } from "lucide-react";
import "flatpickr/dist/themes/light.css";

type Props = {
  from: string | null;
  to: string | null;
  onChange: (next: { from: string | null; to: string | null }) => void;
};

function toIso(d: Date | undefined | null): string | null {
  if (!d) return null;
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

export default function DateRangePicker({ from, to, onChange }: Props) {
  const inputId = useId();

  return (
    <div className="relative">
      <label htmlFor={inputId} className="sr-only">
        Date range filter
      </label>
      <div className="relative">
        <Flatpickr
          options={{
            mode: "range",
            dateFormat: "Y-m-d",
            showMonths: window.matchMedia("(min-width: 768px)").matches ? 2 : 1,
            allowInput: false,
            disableMobile: true,
          }}
          value={
            from && to
              ? [from, to]
              : from
                ? [from]
                : []
          }
          onChange={(dates) => {
            onChange({
              from: toIso(dates[0]),
              to: toIso(dates[1]),
            });
          }}
          render={(_, ref) => (
            <input
              id={inputId}
              ref={ref as React.Ref<HTMLInputElement>}
              placeholder="Pick a date range"
              className="h-10 w-64 rounded-lg border border-gray-300 bg-white pl-10 pr-3 text-sm text-gray-800 placeholder:text-gray-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20 dark:border-gray-700 dark:bg-gray-dark dark:text-gray-100 dark:placeholder:text-gray-500"
            />
          )}
        />
        <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 dark:text-gray-500">
          <CalendarDays className="h-4 w-4" aria-hidden="true" />
        </span>
      </div>
    </div>
  );
}
