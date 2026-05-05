// services/admin-frontend/src/components/dashboard/RangeGranularityDropdown.tsx
//
// Single dropdown for time-range + granularity selection (Phase 7 D-23).
// Combines the two axes into 4 preset combos so the user never picks an
// invalid pairing (e.g., 24h-daily). Selection writes through to URL via
// useDashboardRange in the parent page.
//
// "Custom range…" sets `range: "custom"` + clears from/to; the parent page
// (07-09 Task 3) is responsible for rendering an inline date picker when
// `range === "custom"`. v1 ships the 3 fixed presets + a Custom stub —
// the date-picker UI is a v2 follow-up if demand emerges (per 07-09 plan
// Note in §<action> step 6).

import type { DashboardRange } from "../../hooks/useDashboardRange";

const PRESETS: {
  label: string;
  value: { range: DashboardRange["range"]; granularity: DashboardRange["granularity"] };
}[] = [
  { label: "Last 24h — hourly", value: { range: "24h", granularity: "hour" } },
  { label: "Last 7d — daily", value: { range: "7d", granularity: "day" } },
  { label: "Last 30d — daily", value: { range: "30d", granularity: "day" } },
  { label: "Custom range…", value: { range: "custom", granularity: "hour" } },
];

type Props = {
  value: DashboardRange;
  onChange: (next: DashboardRange) => void;
};

export default function RangeGranularityDropdown({ value, onChange }: Props) {
  const currentLabel =
    PRESETS.find(
      (p) =>
        p.value.range === value.range &&
        p.value.granularity === value.granularity,
    )?.label ?? "Custom range…";

  return (
    <label className="block">
      <span className="sr-only">Time range and granularity</span>
      <select
        value={currentLabel}
        onChange={(e) => {
          const preset = PRESETS.find((p) => p.label === e.target.value);
          if (preset) {
            onChange({ ...preset.value, from: null, to: null });
          }
        }}
        className="rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-dark px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
      >
        {PRESETS.map((p) => (
          <option key={p.label} value={p.label}>
            {p.label}
          </option>
        ))}
      </select>
    </label>
  );
}
