// services/admin-frontend/src/components/dashboard/KpiTile.tsx
//
// One of the 6 KPI tiles in the Dashboard's strip (Phase 7 D-24 + D-25).
// Each tile carries:
//   - The metric label (e.g. "Total conversations")
//   - The current value (formatted per metric — ms suffix for latencies,
//     1 decimal for avg_messages_per_conversation, integer otherwise)
//   - A context-aware delta arrow + percentage (D-25):
//       * total_conversations / total_messages → "good" (↑ green / ↓ red)
//       * avg_messages_per_conversation / avg_duration_ms → "neutral"
//         (always gray — both directions are ambiguous in meaning)
//       * p50_turn_latency_ms / p95_turn_latency_ms → "bad" (↑ red / ↓ green)
//       * delta_pct === null → "—" with neutral gray (D-33 divide-by-zero)
//   - "vs prev: X" subtext
//   - A 60-pixel sparkline (KpiSparkline) when sparkline data is non-empty
//
// The DELTA_DIRECTION table is the verbatim rule from 07-PATTERNS.md
// lines 1069-1086. Future researcher: when adding new KPI metrics, extend
// this table and the LABEL/formatValue helpers in lockstep.
//
// `tabular-nums` Tailwind class on the value span keeps numeric columns
// vertically aligned (UI-SPEC §"Typography → Cross-FE constraints" line 93).

import KpiSparkline from "./KpiSparkline";
import type { KpiMetric, SparklineBucket } from "../../types/api";

type MetricKey =
  | "total_conversations"
  | "total_messages"
  | "avg_messages_per_conversation"
  | "avg_duration_ms"
  | "p50_turn_latency_ms"
  | "p95_turn_latency_ms";

const DELTA_DIRECTION: Record<MetricKey, "good" | "neutral" | "bad"> = {
  total_conversations: "good",
  total_messages: "good",
  avg_messages_per_conversation: "neutral",
  avg_duration_ms: "neutral",
  p50_turn_latency_ms: "bad",
  p95_turn_latency_ms: "bad",
};

function deltaColorClass(metric: MetricKey, deltaPct: number | null): string {
  if (deltaPct === null) return "text-gray-500";
  const direction = DELTA_DIRECTION[metric];
  const isUp = deltaPct > 0;
  if (direction === "good") return isUp ? "text-success-500" : "text-error-500";
  if (direction === "bad") return isUp ? "text-error-500" : "text-success-500";
  return "text-gray-500";
}

function sparklineColor(metric: MetricKey, deltaPct: number | null): string {
  if (deltaPct === null) return "#98A2B3"; // gray-400 (UI-SPEC neutral dark)
  const direction = DELTA_DIRECTION[metric];
  const isUp = deltaPct > 0;
  if (direction === "good") return isUp ? "#12B76A" : "#F04438";
  if (direction === "bad") return isUp ? "#F04438" : "#12B76A";
  return "#98A2B3";
}

function formatValue(metric: MetricKey, v: number | null): string {
  if (v === null) return "—";
  if (
    metric === "avg_duration_ms" ||
    metric === "p50_turn_latency_ms" ||
    metric === "p95_turn_latency_ms"
  ) {
    return `${Math.round(v).toLocaleString()} ms`;
  }
  if (metric === "avg_messages_per_conversation") {
    return v.toFixed(1);
  }
  return Math.round(v).toLocaleString();
}

const LABEL: Record<MetricKey, string> = {
  total_conversations: "Total conversations",
  total_messages: "Total messages",
  avg_messages_per_conversation: "Avg messages per chat",
  avg_duration_ms: "Avg conversation duration",
  p50_turn_latency_ms: "Turn latency p50",
  p95_turn_latency_ms: "Turn latency p95",
};

type Props = {
  metric: MetricKey;
  data: KpiMetric;
  sparkline: SparklineBucket[];
};

export default function KpiTile({ metric, data, sparkline }: Props) {
  const colorClass = deltaColorClass(metric, data.delta_pct);
  const arrow =
    data.delta_pct === null
      ? "—"
      : data.delta_pct > 0
        ? "↑"
        : data.delta_pct < 0
          ? "↓"
          : "→";
  const deltaText =
    data.delta_pct === null ? "—" : `${data.delta_pct.toFixed(1)}%`;
  return (
    <div className="rounded-2xl bg-white dark:bg-gray-dark p-6 space-y-3">
      <p className="text-xs font-normal text-gray-500 dark:text-gray-400">
        {LABEL[metric]}
      </p>
      <p className="text-3xl font-semibold leading-tight tabular-nums">
        {formatValue(metric, data.current)}
      </p>
      <div className="flex items-center gap-2 text-sm">
        <span className={colorClass}>
          {arrow} {deltaText}
        </span>
        <span className="text-xs text-gray-500 dark:text-gray-400">
          vs prev: {data.previous === null ? "—" : formatValue(metric, data.previous)}
        </span>
      </div>
      <KpiSparkline data={sparkline} color={sparklineColor(metric, data.delta_pct)} />
    </div>
  );
}
