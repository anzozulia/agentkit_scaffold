// services/admin-frontend/src/pages/Agents/List.tsx
//
// Production AgentsListPage (Phase 7 D-16 / 07-13 Task 3).
// AGNT-01: TanStack-Table-of-4-rows from GET /api/admin/agents.
// AGNT-02: click row → React Router navigate to /agents/{key}.
//
// Empty state covers a fresh DB; ErrorPanel covers backend failures
// (T-07-09-02 info-disclosure mitigation: never echoes backend message).

import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import EmptyState from "../../components/shared/EmptyState";
import ErrorPanel from "../../components/shared/ErrorPanel";
import SkeletonRow from "../../components/shared/SkeletonRow";
import { apiFetch } from "../../lib/apiClient";
import type { AgentConfigResponse } from "../../types/api";

function formatRelative(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const min = Math.floor(diff / 60_000);
  if (min < 1) return "just now";
  if (min < 60) return `${min}m ago`;
  const h = Math.floor(min / 60);
  if (h < 24) return `${h}h ago`;
  const d = Math.floor(h / 24);
  return `${d}d ago`;
}

export default function AgentsListPage() {
  const navigate = useNavigate();
  const query = useQuery<AgentConfigResponse[]>({
    queryKey: ["agents"],
    queryFn: async () => {
      const res = await apiFetch("/api/admin/agents");
      if (!res.ok) throw new Error(`Agents list failed: ${res.status}`);
      return res.json();
    },
  });

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-lg font-semibold leading-tight text-gray-900 dark:text-gray-100">
        Agents
      </h1>
      {query.error && !query.isLoading && (
        <ErrorPanel
          message="Failed to load agents."
          onRetry={() => query.refetch()}
        />
      )}
      {query.data && query.data.length === 0 && (
        <EmptyState
          heading="No agents configured."
          message="Run `make seed-agents` to seed the default 4-agent set."
        />
      )}
      {!query.error &&
        (query.isLoading || (query.data && query.data.length > 0)) && (
          <div className="rounded-2xl bg-white dark:bg-gray-dark overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-200 dark:border-gray-800">
                  <th className="text-left py-3 px-4 text-xs font-semibold text-gray-500">
                    Name
                  </th>
                  <th className="text-left py-3 px-4 text-xs font-semibold text-gray-500">
                    Role
                  </th>
                  <th className="text-left py-3 px-4 text-xs font-semibold text-gray-500">
                    Model
                  </th>
                  <th className="text-left py-3 px-4 text-xs font-semibold text-gray-500">
                    Last edited
                  </th>
                </tr>
              </thead>
              <tbody>
                {query.isLoading
                  ? Array.from({ length: 4 }).map((_, i) => (
                      <SkeletonRow key={i} />
                    ))
                  : (query.data ?? []).map((a) => (
                      <tr
                        key={a.key}
                        className="border-b border-gray-200 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-800/50 cursor-pointer"
                        onClick={() => navigate(`/agents/${a.key}`)}
                      >
                        <td className="py-3 px-4 font-medium text-gray-900 dark:text-gray-100">
                          {a.display_name}
                        </td>
                        <td className="py-3 px-4 text-gray-600 dark:text-gray-400">
                          {a.role}
                        </td>
                        <td className="py-3 px-4">
                          <code className="text-xs text-gray-700 dark:text-gray-300">
                            {a.model}
                          </code>
                        </td>
                        <td className="py-3 px-4 text-gray-500 text-xs">
                          {formatRelative(a.updated_at)}
                        </td>
                      </tr>
                    ))}
              </tbody>
            </table>
          </div>
        )}
    </div>
  );
}
