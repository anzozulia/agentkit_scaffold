// services/admin-frontend/src/components/dashboard/RangeGranularityDropdown.tsx
//
// Single dropdown for time-range + granularity selection (Phase 7 D-23).
// Combines the two axes into 3 preset combos so the user never picks an
// invalid pairing (e.g., 24h-daily). Selection writes through to URL via
// useDashboardRange in the parent page.
//
// Phase 7.2 item 11: the user-facing arbitrary-date preset is removed.
// The backend continues to accept arbitrary `from`/`to` query params (no
// contract change); the FE simply no longer surfaces a UI to set them.

import type { DashboardRange } from "../../hooks/useDashboardRange";

const PRESETS: {
  label: string;
  value: { range: DashboardRange["range"]; granularity: DashboardRange["granularity"] };
}[] = [
  { label: "Last 24h — hourly", value: { range: "24h", granularity: "hour" } },
  { label: "Last 7d — daily", value: { range: "7d", granularity: "day" } },
  { label: "Last 30d — daily", value: { range: "30d", granularity: "day" } },
];

type Props = {
  value: DashboardRange;
  onChange: (next: DashboardRange) => void;
};

export default function RangeGranularityDropdown({ value, onChange }: Props) {
  // If the URL state somehow points outside the 3 presets (e.g. a bookmarked
  // ?range=custom URL from before item 11), fall back to the first preset
  // label so the <select value=...> still has a matching <option>.
  const currentLabel =
    PRESETS.find(
      (p) =>
        p.value.range === value.range &&
        p.value.granularity === value.granularity,
    )?.label ?? PRESETS[0].label;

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
