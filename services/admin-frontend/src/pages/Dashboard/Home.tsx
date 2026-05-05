// services/admin-frontend/src/pages/Dashboard/Home.tsx
//
// DASH-01..06 production page (Phase 7 D-22..D-25, D-35). One useQuery
// keyed by ['stats', 'overview', queryString]; query string is built from
// the URL-state range/granularity selection (useDashboardRange) so refresh
// + share both preserve the view.
//
// Per-panel loading/empty/error states (D-35 / DASH-06): each section
// independently swaps between SkeletonChart, EmptyState, ErrorPanel, or
// the real chart. KPI strip uses the shared SkeletonKpi for loading.
//
// Latency chart needs a zip step: backend returns p50 and p95 sparklines
// as separate parallel arrays in `kpi_sparklines`; we zip by index here
// (07-08 backend tests verify p50 and p95 share bucket-time alignment).
//
// Duration histogram bins the avg_duration_ms sparkline values into 6
// equal-width buckets (researcher's choice — RESEARCH §5 line 1218):
//   <30s, 30-60s, 1-2m, 2-5m, 5-15m, >15m
// UAT step 14 in 07-15 spot-checks the histogram against seeded data.

import { useQuery } from "@tanstack/react-query";
import KpiTile from "../../components/dashboard/KpiTile";
import RangeGranularityDropdown from "../../components/dashboard/RangeGranularityDropdown";
import VolumeChart from "../../components/dashboard/VolumeChart";
import LatencyChart from "../../components/dashboard/LatencyChart";
import ToolUsageChart from "../../components/dashboard/ToolUsageChart";
import DurationHistogram from "../../components/dashboard/DurationHistogram";
import EmptyState from "../../components/shared/EmptyState";
import ErrorPanel from "../../components/shared/ErrorPanel";
import SkeletonChart from "../../components/shared/SkeletonChart";
import SkeletonKpi from "../../components/shared/SkeletonKpi";
import { apiFetch } from "../../lib/apiClient";
import {
  buildStatsQueryString,
  useDashboardRange,
} from "../../hooks/useDashboardRange";
import type { StatsOverviewResponse } from "../../types/api";

const KPI_KEYS = [
  "total_conversations",
  "total_messages",
  "avg_messages_per_conversation",
  "avg_duration_ms",
  "p50_turn_latency_ms",
  "p95_turn_latency_ms",
] as const;

export default function DashboardPage() {
  const { range, setRange } = useDashboardRange();
  const queryString = buildStatsQueryString(range);

  const query = useQuery<StatsOverviewResponse>({
    queryKey: ["stats", "overview", queryString],
    queryFn: async () => {
      const res = await apiFetch(`/api/admin/stats/overview?${queryString}`);
      if (!res.ok) throw new Error(`Stats overview failed: ${res.status}`);
      return res.json();
    },
    // staleTime defaults to 30s from queryClient (list/aggregate query)
  });

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-semibold leading-tight">Dashboard</h1>
        <RangeGranularityDropdown value={range} onChange={setRange} />
      </div>

      {/* KPI strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {query.isLoading && KPI_KEYS.map((k) => <SkeletonKpi key={k} />)}
        {query.error && !query.isLoading && (
          <div className="col-span-full">
            <ErrorPanel
              message="Failed to load dashboard."
              onRetry={() => query.refetch()}
            />
          </div>
        )}
        {query.data &&
          KPI_KEYS.map((k) => (
            <KpiTile
              key={k}
              metric={k}
              data={query.data!.kpis[k]}
              sparkline={query.data!.kpi_sparklines[k]}
            />
          ))}
      </div>

      {/* Charts grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Volume */}
        <section className="rounded-2xl bg-white dark:bg-gray-dark p-4">
          <h2 className="text-base font-semibold mb-4">Conversation volume</h2>
          {query.isLoading && <SkeletonChart />}
          {query.error && !query.isLoading && (
            <ErrorPanel
              message="Couldn't load this chart."
              onRetry={() => query.refetch()}
            />
          )}
          {query.data && query.data.volume.buckets.length === 0 && (
            <EmptyState message="No data in this range." />
          )}
          {query.data && query.data.volume.buckets.length > 0 && (
            <VolumeChart buckets={query.data.volume.buckets} />
          )}
        </section>

        {/* Latency */}
        <section className="rounded-2xl bg-white dark:bg-gray-dark p-4">
          <h2 className="text-base font-semibold mb-4">
            Turn latency (p50 vs p95)
          </h2>
          {query.isLoading && <SkeletonChart />}
          {query.error && !query.isLoading && (
            <ErrorPanel
              message="Couldn't load this chart."
              onRetry={() => query.refetch()}
            />
          )}
          {query.data &&
            (() => {
              const p50 = query.data.kpi_sparklines.p50_turn_latency_ms;
              const p95 = query.data.kpi_sparklines.p95_turn_latency_ms;
              const buckets = p50.map((b, i) => ({
                t: b.t,
                p50: b.value,
                p95: p95[i]?.value ?? null,
              }));
              return buckets.length === 0 ? (
                <EmptyState message="No data in this range." />
              ) : (
                <LatencyChart buckets={buckets} />
              );
            })()}
        </section>

        {/* Tool usage */}
        <section className="rounded-2xl bg-white dark:bg-gray-dark p-4">
          <h2 className="text-base font-semibold mb-4">Tool usage</h2>
          {query.isLoading && <SkeletonChart />}
          {query.error && !query.isLoading && (
            <ErrorPanel
              message="Couldn't load this chart."
              onRetry={() => query.refetch()}
            />
          )}
          {query.data && query.data.tool_usage.by_tool.length === 0 && (
            <EmptyState message="No tool calls in this range." />
          )}
          {query.data && query.data.tool_usage.by_tool.length > 0 && (
            <ToolUsageChart rows={query.data.tool_usage.by_tool} />
          )}
        </section>

        {/* Duration histogram */}
        <section className="rounded-2xl bg-white dark:bg-gray-dark p-4">
          <h2 className="text-base font-semibold mb-4">Conversation duration</h2>
          {query.isLoading && <SkeletonChart />}
          {query.error && !query.isLoading && (
            <ErrorPanel
              message="Couldn't load this chart."
              onRetry={() => query.refetch()}
            />
          )}
          {query.data &&
            (() => {
              // Bin avg_duration_ms sparkline values into 6 equal-width buckets.
              // For v1 we use a fixed scheme: <30s, 30-60s, 1-2m, 2-5m, 5-15m, >15m.
              const values = query.data.kpi_sparklines.avg_duration_ms
                .map((b) => b.value)
                .filter((v): v is number => v !== null);
              if (values.length === 0) {
                return <EmptyState message="No data in this range." />;
              }
              const labels = ["<30s", "30-60s", "1-2m", "2-5m", "5-15m", ">15m"];
              const thresholds = [
                30_000,
                60_000,
                120_000,
                300_000,
                900_000,
                Infinity,
              ];
              const counts = labels.map(() => 0);
              for (const v of values) {
                for (let i = 0; i < thresholds.length; i++) {
                  if (v < thresholds[i]) {
                    counts[i]++;
                    break;
                  }
                }
              }
              const buckets = labels.map((label, i) => ({
                bucket: label,
                count: counts[i],
              }));
              return <DurationHistogram buckets={buckets} />;
            })()}
        </section>
      </div>
    </div>
  );
}
