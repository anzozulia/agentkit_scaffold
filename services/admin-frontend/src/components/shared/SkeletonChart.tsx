// services/admin-frontend/src/components/shared/SkeletonChart.tsx
//
// Reusable skeleton loader for chart panels (Recharts charts that render
// at h-[300px]). Phase 7 D-35: per-panel triplet. The animated bar
// columns telegraph "chart is coming" without the heavyweight Recharts
// render path — Pitfall H avoided because the skeleton uses pure flex,
// no ResponsiveContainer.

export default function SkeletonChart() {
  return (
    <div className="h-[300px] flex items-end gap-2 p-4 animate-pulse">
      {[60, 80, 50, 75, 65, 90, 70, 85].map((h, i) => (
        <div
          key={i}
          className="flex-1 bg-gray-200 dark:bg-gray-700 rounded-t"
          style={{ height: `${h}%` }}
        />
      ))}
    </div>
  );
}
