// services/admin-frontend/src/components/dashboard/DurationHistogram.tsx
//
// Vertical bar histogram for conversation-duration distribution (Phase 7
// D-22). One bar per duration bucket; y-axis is conversation count.
//
// The bin scheme is researcher's choice (RESEARCH §5 line 1218 — equal-
// width or quantile-based). v1 ships an equal-width fixed scheme:
//   <30s, 30-60s, 1-2m, 2-5m, 5-15m, >15m
// Documented and stable across demos. UAT step 14 in 07-15 spot-checks
// the histogram populated against seeded conversations.
//
// Bar fill #465FFF (brand-500) matches VolumeChart for visual coherence.
//
// Pitfall H: fixed `h-[300px]` wrapper around ResponsiveContainer.

import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

type HistogramBucket = { bucket: string; count: number };
type Props = { buckets: HistogramBucket[] };

export default function DurationHistogram({ buckets }: Props) {
  return (
    <div className="h-[300px]">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={buckets}
          margin={{ top: 16, right: 16, bottom: 8, left: 8 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#EAECF0" />
          <XAxis dataKey="bucket" />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Bar dataKey="count" fill="#465FFF" isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
