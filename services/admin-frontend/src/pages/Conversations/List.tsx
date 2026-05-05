// services/admin-frontend/src/pages/Conversations/List.tsx
//
// Production CONV-01..04 deliverable (Phase 7 D-29 / D-30 / D-41 / 07-10):
//   CONV-01: paginated table with started_at, user_name, last_activity,
//            total_messages, total_tool_calls, status (D-29).
//   CONV-02: 5 filters above the table (FilterBar) — date range, status,
//            agent, has_tool_calls, user_name search.
//   CONV-03: removable chips below the filter row + URL-encoded state
//            (refresh + share preserves view).
//   CONV-04: click row → navigate to /conversations/:id detail page.
//
// Responsive (Pitfall #23 / D-41): below `md` the table renders as a
// vertical card list. The `useMediaQuery("(min-width: 768px)")` hook is
// declared inline (small enough that a shared hook would be over-
// engineered for v1; if a third surface needs it, extract).
//
// Pagination (Phase 6 D-29): {page, page_size, total, has_next}; the
// footer renders Previous / Next / page-size-selector and is omitted
// entirely when there are zero items.

import { useQuery } from "@tanstack/react-query";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  useReactTable,
} from "@tanstack/react-table";
import { useMemo, useSyncExternalStore } from "react";
import { useNavigate } from "react-router";
import FilterBar from "../../components/conversations/FilterBar";
import FilterChip from "../../components/conversations/FilterChip";
import EmptyState from "../../components/shared/EmptyState";
import ErrorPanel from "../../components/shared/ErrorPanel";
import SkeletonRow from "../../components/shared/SkeletonRow";
import { apiFetch } from "../../lib/apiClient";
import {
  buildConversationsQueryString,
  useFiltersUrl,
  type Filters,
} from "../../hooks/useFiltersUrl";
import type {
  ConversationListItem,
  ConversationListResponse,
} from "../../types/api";

function useMediaQuery(query: string): boolean {
  const subscribe = (cb: () => void) => {
    const m = window.matchMedia(query);
    m.addEventListener("change", cb);
    return () => m.removeEventListener("change", cb);
  };
  const getSnapshot = () => window.matchMedia(query).matches;
  const getServerSnapshot = () => false;
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}

function formatRelative(iso: string): string {
  const d = new Date(iso);
  const diff = Date.now() - d.getTime();
  const min = Math.floor(diff / 60_000);
  if (min < 1) return "just now";
  if (min < 60) return `${min}m ago`;
  const h = Math.floor(min / 60);
  if (h < 24) return `${h}h ago`;
  const days = Math.floor(h / 24);
  return `${days}d ago`;
}

type ChipDescriptor = { key: keyof Filters; label: string };

export default function ConversationsListPage() {
  const navigate = useNavigate();
  const { filters, setFilter, clearFilter } = useFiltersUrl();
  const queryString = buildConversationsQueryString(filters);
  const isDesktop = useMediaQuery("(min-width: 768px)");

  const query = useQuery<ConversationListResponse>({
    queryKey: ["conversations", queryString],
    queryFn: async () => {
      const res = await apiFetch(`/api/admin/conversations?${queryString}`);
      if (!res.ok) throw new Error(`Conversations list failed: ${res.status}`);
      return res.json();
    },
  });

  // Build chip set
  const chips: ChipDescriptor[] = [];
  if (filters.from && filters.to)
    chips.push({ key: "from", label: `${filters.from} → ${filters.to}` });
  if (filters.status)
    chips.push({ key: "status", label: `Status: ${filters.status}` });
  if (filters.agent)
    chips.push({ key: "agent", label: `Agent: ${filters.agent}` });
  if (filters.has_tool_calls === true)
    chips.push({ key: "has_tool_calls", label: "Has tool calls" });
  if (filters.user_name)
    chips.push({ key: "user_name", label: `User: ${filters.user_name}` });

  // TanStack Table v8 columns (D-29).
  const columnHelper = useMemo(
    () => createColumnHelper<ConversationListItem>(),
    [],
  );
  const columns = useMemo(
    () => [
      columnHelper.accessor("created_at", {
        header: "Started",
        cell: (i) => formatRelative(i.getValue()),
      }),
      columnHelper.accessor("user_name", { header: "User" }),
      columnHelper.accessor("last_activity_at", {
        header: "Last activity",
        cell: (i) => formatRelative(i.getValue()),
      }),
      columnHelper.accessor("total_turns", { header: "Messages" }),
      columnHelper.accessor("total_tool_calls", { header: "Tool calls" }),
      columnHelper.accessor("status", {
        header: "Status",
        cell: (i) => {
          const s = i.getValue();
          return (
            <span
              className={`inline-block rounded-full px-2 py-0.5 text-xs ${
                s === "active"
                  ? "bg-success-500/10 text-success-500"
                  : "bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300"
              }`}
            >
              {s === "active" ? "Active" : "Ended"}
            </span>
          );
        },
      }),
    ],
    [columnHelper],
  );

  const table = useReactTable({
    data: query.data?.items ?? [],
    columns,
    getCoreRowModel: getCoreRowModel(),
  });

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-lg font-semibold leading-tight">Conversations</h1>
      <FilterBar />
      {chips.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {chips.map((c) => (
            <FilterChip
              key={c.key}
              label={c.label}
              onDismiss={() => {
                if (c.key === "from") {
                  clearFilter("from");
                  clearFilter("to");
                } else {
                  clearFilter(c.key);
                }
              }}
            />
          ))}
        </div>
      )}

      {query.error && !query.isLoading && (
        <ErrorPanel
          message="Failed to load conversations."
          onRetry={() => query.refetch()}
        />
      )}
      {query.data &&
        query.data.items.length === 0 &&
        (chips.length > 0 ? (
          <EmptyState
            heading="No conversations match these filters."
            message="Try widening the date range or clearing a filter chip above."
          />
        ) : (
          <EmptyState
            heading="No conversations yet."
            message="Conversations appear here as users chat. Start the demo by opening the user chat in another tab."
          />
        ))}

      {!query.error &&
        (query.isLoading || (query.data && query.data.items.length > 0)) &&
        (isDesktop ? (
          <div className="rounded-2xl bg-white dark:bg-gray-dark overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                {table.getHeaderGroups().map((hg) => (
                  <tr
                    key={hg.id}
                    className="border-b border-gray-200 dark:border-gray-800"
                  >
                    {hg.headers.map((h) => (
                      <th
                        key={h.id}
                        className="text-left py-3 px-4 text-xs font-semibold text-gray-500 dark:text-gray-400"
                      >
                        {flexRender(h.column.columnDef.header, h.getContext())}
                      </th>
                    ))}
                  </tr>
                ))}
              </thead>
              <tbody>
                {query.isLoading
                  ? Array.from({ length: 8 }).map((_, i) => (
                      <SkeletonRow key={i} />
                    ))
                  : table.getRowModel().rows.map((row) => (
                      <tr
                        key={row.id}
                        className="border-b border-gray-200 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-800/50 cursor-pointer"
                        onClick={() =>
                          navigate(`/conversations/${row.original.id}`)
                        }
                      >
                        {row.getVisibleCells().map((cell) => (
                          <td key={cell.id} className="py-3 px-4">
                            {flexRender(
                              cell.column.columnDef.cell,
                              cell.getContext(),
                            )}
                          </td>
                        ))}
                      </tr>
                    ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="space-y-3">
            {query.isLoading
              ? Array.from({ length: 4 }).map((_, i) => (
                  <div
                    key={i}
                    className="rounded-2xl bg-white dark:bg-gray-dark p-4 animate-pulse h-24"
                  />
                ))
              : (query.data?.items ?? []).map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => navigate(`/conversations/${c.id}`)}
                    className="block w-full text-left rounded-2xl bg-white dark:bg-gray-dark p-4 hover:bg-gray-50 dark:hover:bg-gray-800/50"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">{c.user_name}</span>
                      <span className="text-xs text-gray-500">
                        {formatRelative(c.last_activity_at)}
                      </span>
                    </div>
                    <div className="text-xs text-gray-500 mt-1">
                      {c.total_turns} messages · {c.total_tool_calls} tool
                      calls · {c.status}
                    </div>
                  </button>
                ))}
          </div>
        ))}

      {/* Pagination footer */}
      {query.data && query.data.items.length > 0 && (
        <div className="flex items-center justify-between text-sm pt-4">
          <span className="text-gray-500">
            Page {query.data.page} · {query.data.total} total
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={filters.page <= 1}
              onClick={() => setFilter("page", filters.page - 1)}
              className="rounded-lg border border-gray-300 dark:border-gray-700 px-3 py-1 disabled:opacity-50"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={!query.data.has_next}
              onClick={() => setFilter("page", filters.page + 1)}
              className="rounded-lg border border-gray-300 dark:border-gray-700 px-3 py-1 disabled:opacity-50"
            >
              Next
            </button>
            <select
              value={filters.page_size}
              onChange={(e) => setFilter("page_size", Number(e.target.value))}
              className="rounded-lg border border-gray-300 dark:border-gray-700 px-2 py-1 text-sm"
              aria-label="Page size"
            >
              {[20, 50, 100, 200].map((n) => (
                <option key={n} value={n}>
                  {n} / page
                </option>
              ))}
            </select>
          </div>
        </div>
      )}
    </div>
  );
}
