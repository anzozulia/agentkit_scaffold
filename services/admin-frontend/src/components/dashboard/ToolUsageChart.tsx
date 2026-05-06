// services/admin-frontend/src/components/dashboard/ToolUsageChart.tsx
//
// Horizontal stacked-bar chart for tool usage (Phase 7 D-22). UI-SPEC
// palette (07-UI-SPEC lines 169-170):
//   Success — fill #12B76A (success-500)
//   Error   — fill #F04438 (error-500)
// Both bars share `stackId="usage"` so they render as one stacked column
// per tool. `layout="vertical"` gives horizontal bars (Recharts naming
// convention is inverse: "vertical" = horizontal bars to humans).
//
// Sorted descending by total volume (count + error_count) so the most-used
// tool appears at the top of the visual.
//
// Pitfall H: fixed `h-[300px]` wrapper around ResponsiveContainer.

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ToolUsageRow } from "../../types/api";

type Props = { rows: ToolUsageRow[] };

export default function ToolUsageChart({ rows }: Props) {
  // sort by total descending (count + error_count); D-22
  const sorted = [...rows].sort(
    (a, b) => b.count + b.error_count - (a.count + a.error_count),
  );
  return (
    <div className="h-[300px]">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={sorted}
          layout="vertical"
          margin={{ top: 16, right: 16, bottom: 8, left: 24 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#EAECF0" />
          <XAxis type="number" />
          <YAxis
            dataKey="tool"
            type="category"
            width={120}
            tickFormatter={(v: string) =>
              v.length > 18 ? `${v.slice(0, 18)}…` : v
            }
          />
          <Tooltip />
          <Legend />
          <Bar
            dataKey="count"
            name="Success"
            stackId="usage"
            fill="#12B76A"
            isAnimationActive={false}
          />
          <Bar
            dataKey="error_count"
            name="Error"
            stackId="usage"
            fill="#F04438"
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
