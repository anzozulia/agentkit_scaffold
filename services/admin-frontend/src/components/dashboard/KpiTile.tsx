// services/admin-frontend/src/components/dashboard/KpiTile.tsx
//
// One of the 6 KPI tiles in the Dashboard's strip.
//
// Phase 7.2 item 10 simplification: tiles render ONLY the metric label and
// the current value. The previous mini-trend chart, the prev-period delta
// arrow + percentage, and the "vs prev" subtext are all removed. The
// backend per-KPI bucket-series field continues to be served (preserved
// for the Latency / DurationHistogram chart panels in Home.tsx) but is no
// longer consumed by the tile itself.
//
// `tabular-nums` Tailwind class on the value span keeps numeric columns
// vertically aligned (UI-SPEC §"Typography → Cross-FE constraints").

import type { KpiMetric } from "../../types/api";
import { formatDuration } from "../../lib/format";

type MetricKey =
  | "total_conversations"
  | "total_messages"
  | "avg_messages_per_conversation"
  | "avg_duration_ms"
  | "p50_turn_latency_ms"
  | "p95_turn_latency_ms";

const LABEL: Record<MetricKey, string> = {
  total_conversations: "Total conversations",
  total_messages: "Total messages",
  avg_messages_per_conversation: "Avg messages per chat",
  avg_duration_ms: "Avg conversation duration",
  p50_turn_latency_ms: "Turn latency p50",
  p95_turn_latency_ms: "Turn latency p95",
};

function formatValue(metric: MetricKey, v: number | null): string {
  if (v === null) return "—";
  if (
    metric === "avg_duration_ms" ||
    metric === "p50_turn_latency_ms" ||
    metric === "p95_turn_latency_ms"
  ) {
    return formatDuration(Math.round(v));
  }
  if (metric === "avg_messages_per_conversation") {
    return v.toFixed(1);
  }
  return Math.round(v).toLocaleString();
}

type Props = {
  metric: MetricKey;
  data: KpiMetric;
};

export default function KpiTile({ metric, data }: Props) {
  return (
    <div className="rounded-2xl bg-white dark:bg-gray-dark p-6 space-y-3">
      <p className="text-xs font-normal text-gray-500 dark:text-gray-400">
        {LABEL[metric]}
      </p>
      <p className="text-3xl font-semibold leading-tight tabular-nums">
        {formatValue(metric, data.current)}
      </p>
    </div>
  );
}
