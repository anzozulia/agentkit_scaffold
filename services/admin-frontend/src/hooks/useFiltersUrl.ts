// services/admin-frontend/src/hooks/useFiltersUrl.ts
//
// URL-state hook for the Conversations List filters (Phase 7 D-30 / 07-10).
// Mirrors the shape of `useDashboardRange` from 07-09: a parser pulls a
// typed `Filters` view out of the URL search params, `setFilter` writes
// back through `setSearchParams`, and `buildConversationsQueryString`
// produces the matching outgoing query string for `apiFetch`.
//
// Wire mapping (Phase 6 D-27): direct passthrough — `?from&to&status&
// has_tool_calls&agent&user_name&page&page_size`. Any change to a non-
// pagination filter resets `page` to 1 (D-30 — keeps the offset valid).
//
// Defense in depth: `status` is parsed via a tag cast and the backend
// allowlists {active, ended} server-side; an invalid value here would
// surface as a backend 400 → ErrorPanel render (T-07-10-02 mitigation).

import { useSearchParams } from "react-router";

export type Filters = {
  from: string | null;
  to: string | null;
  status: "active" | "ended" | null;
  agent: string | null;
  has_tool_calls: boolean | null;
  user_name: string | null;
  page: number;
  page_size: number;
};

export function useFiltersUrl(): {
  filters: Filters;
  setFilter: <K extends keyof Filters>(key: K, value: Filters[K]) => void;
  clearFilter: (key: keyof Filters) => void;
} {
  const [params, setParams] = useSearchParams();
  const filters: Filters = {
    from: params.get("from"),
    to: params.get("to"),
    status: (params.get("status") as Filters["status"]) ?? null,
    agent: params.get("agent"),
    has_tool_calls:
      params.get("has_tool_calls") === "true"
        ? true
        : params.get("has_tool_calls") === "false"
          ? false
          : null,
    user_name: params.get("user_name"),
    page: Number(params.get("page") ?? 1),
    page_size: Number(params.get("page_size") ?? 50),
  };
  const setFilter = <K extends keyof Filters>(key: K, value: Filters[K]) => {
    const next = new URLSearchParams(params);
    if (value === null || value === "" || value === undefined) {
      next.delete(key);
    } else {
      next.set(key, String(value));
    }
    if (key !== "page" && key !== "page_size") {
      // Any filter change resets pagination (D-30) — the previous page
      // index may be out of range under the new filter set.
      next.set("page", "1");
    }
    setParams(next);
  };
  const clearFilter = (key: keyof Filters) => setFilter(key, null);
  return { filters, setFilter, clearFilter };
}

/**
 * Builds the query string consumed by `GET /api/admin/conversations`.
 * Mirrors `setFilter` encoding rules so the URL state and the outgoing
 * API request stay in lockstep automatically.
 */
export function buildConversationsQueryString(f: Filters): string {
  const p = new URLSearchParams();
  if (f.from) p.set("from", f.from);
  if (f.to) p.set("to", f.to);
  if (f.status) p.set("status", f.status);
  if (f.agent) p.set("agent", f.agent);
  if (f.has_tool_calls !== null)
    p.set("has_tool_calls", String(f.has_tool_calls));
  if (f.user_name) p.set("user_name", f.user_name);
  p.set("page", String(f.page));
  p.set("page_size", String(f.page_size));
  return p.toString();
}
