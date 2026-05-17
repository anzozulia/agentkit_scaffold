// services/admin-frontend/src/components/dashboard/LatencyChart.tsx
//
// Dual-line p50 vs p95 turn-latency chart (Phase 7 D-22). UI-SPEC chart
// palette (lines 167-168 of 07-UI-SPEC.md):
//   p50 — stroke #0EA5E9 (sky-500), 2px solid
//   p95 — stroke #7C3AED (violet-600), 1.5px dashed (strokeDasharray "5 5")
//
// The DashboardPage zips the two `kpi_sparklines` series into one
// `{t, p50, p95}` array per bucket time before passing to this chart —
// 07-08 backend tests already verify alignment of p50 and p95 bucket
// times so the zip is index-safe.
//
// Pitfall H: fixed `h-[300px]` wrapper around ResponsiveContainer.
//
// quick-260517-wha: granularity-aware X-axis tick formatting (HH:mm for
// hour, dd.MM for day) plus HH:mm dd.MM.yyyy tooltip label.

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatBucketTick, formatBucketTooltip } from "../../lib/format";

type Bucket = { t: string; p50: number | null; p95: number | null };
type Props = { buckets: Bucket[]; granularity: "hour" | "day" };

export default function LatencyChart({ buckets, granularity }: Props) {
  return (
    <div className="h-[300px]">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={buckets}
          margin={{ top: 16, right: 16, bottom: 8, left: 8 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#EAECF0" />
          <XAxis
            dataKey="t"
            tickFormatter={(v: string) => formatBucketTick(v, granularity)}
          />
          <YAxis />
          <Tooltip
            labelFormatter={(label) =>
              typeof label === "string" ? formatBucketTooltip(label) : label
            }
          />
          <Legend />
          <Line
            type="monotone"
            name="p50"
            dataKey="p50"
            stroke="#0EA5E9"
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
          <Line
            type="monotone"
            name="p95"
            dataKey="p95"
            stroke="#7C3AED"
            strokeWidth={1.5}
            strokeDasharray="5 5"
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
