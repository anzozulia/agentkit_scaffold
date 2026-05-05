// services/admin-frontend/src/components/dashboard/VolumeChart.tsx
//
// Conversation-volume LineChart for the Dashboard (Phase 7 D-22). Single
// stroke #465FFF (brand-500 / UI-SPEC chart palette line 165). x-axis is
// the time bucket `t`; y-axis is integer count. No animation — this is a
// data viz, not a transition (matches the rest of the chart suite).
//
// Pitfall H mitigation: fixed `h-[300px]` wrapper around ResponsiveContainer
// (RESEARCH §"Pitfall H" line 1977). All 4 chart components in this folder
// follow the same wrapper convention.

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { VolumeBucket } from "../../types/api";

type Props = { buckets: VolumeBucket[] };

export default function VolumeChart({ buckets }: Props) {
  return (
    <div className="h-[300px]">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={buckets}
          margin={{ top: 16, right: 16, bottom: 8, left: 8 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#EAECF0" />
          <XAxis dataKey="t" />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Line
            type="monotone"
            dataKey="count"
            stroke="#465FFF"
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
