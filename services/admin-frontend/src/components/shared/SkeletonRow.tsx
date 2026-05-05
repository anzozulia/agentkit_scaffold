// services/admin-frontend/src/components/shared/SkeletonRow.tsx
//
// Animated skeleton table row (Phase 7 D-35 / 07-10). Mirrors SkeletonChart
// shape but fits inside a `<tbody>` — six pulsing cells matching the
// Conversations List columns (started_at, user_name, last_activity_at,
// total_turns, total_tool_calls, status). Reusable for any future admin
// table whose loading state needs an "8 rows × 6 cells" placeholder.

export default function SkeletonRow() {
  return (
    <tr className="border-b border-gray-200 dark:border-gray-800">
      {Array.from({ length: 6 }).map((_, i) => (
        <td key={i} className="py-3 px-4">
          <div className="h-3 bg-gray-200 dark:bg-gray-700 rounded animate-pulse" />
        </td>
      ))}
    </tr>
  );
}
