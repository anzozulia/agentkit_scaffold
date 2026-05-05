// services/admin-frontend/src/components/shared/SkeletonKpi.tsx
//
// Reusable skeleton loader for KPI tiles. Mirrors the KpiTile.tsx layout:
// label line, big value line, delta line, sparkline (60px) — all rendered
// as pulsing gray rectangles. Phase 7 D-35 per-panel triplet.

export default function SkeletonKpi() {
  return (
    <div className="rounded-2xl bg-white dark:bg-gray-dark p-6 space-y-3 animate-pulse">
      <div className="h-3 w-24 bg-gray-200 dark:bg-gray-700 rounded" />
      <div className="h-8 w-32 bg-gray-200 dark:bg-gray-700 rounded" />
      <div className="h-3 w-16 bg-gray-200 dark:bg-gray-700 rounded" />
      <div className="h-[60px] bg-gray-100 dark:bg-gray-800 rounded" />
    </div>
  );
}
