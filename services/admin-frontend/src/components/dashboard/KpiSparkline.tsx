// services/admin-frontend/src/components/dashboard/KpiSparkline.tsx
//
// 60-pixel mini-LineChart for KPI tiles (Phase 7 D-24). No axes, no grid,
// no legend, no animation — just the trend line itself. Color is passed
// in by the parent KpiTile so the sparkline matches the delta arrow's
// D-25 color rule (green good / red bad / gray neutral).
//
// Pitfall H mitigation: the fixed `h-[60px]` Tailwind wrapper guarantees
// Recharts' ResponsiveContainer measures a positive height — without
// this, a flexbox parent can render the chart at 0×0 (RESEARCH §"Pitfall
// H" line 1977). The h-[60px] enforcement is verified by grep, not by
// jsdom layout (jsdom doesn't compute Tailwind classes).
//
// Returns `null` when `data` is empty so the KpiTile can omit the
// sparkline area entirely (test 8 verifies this).

import { Line, LineChart, ResponsiveContainer } from "recharts";
import type { SparklineBucket } from "../../types/api";

type Props = {
  data: SparklineBucket[];
  color: string; // hex; semantic color resolved by KpiTile per D-25
};

export default function KpiSparkline({ data, color }: Props) {
  if (data.length === 0) return null;
  return (
    <div className="h-[60px]" data-testid="kpi-sparkline">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={data}
          margin={{ top: 4, right: 4, bottom: 4, left: 4 }}
        >
          <Line
            type="monotone"
            dataKey="value"
            stroke={color}
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
