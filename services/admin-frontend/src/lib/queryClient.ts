import { QueryClient } from "@tanstack/react-query";

/**
 * QueryClient for the admin FE.
 *
 * D-27 staleTime defaults — overridden at the call site for:
 *   ["conversation", id]      → staleTime: 0       (WS owns cache; refetch on mount; Pitfall #15 mitigation)
 *   ["agents", "models"]      → staleTime: Infinity (Phase 6 D-44 — static for the session)
 *   ["stats", "overview", …]  → staleTime: 30_000   (default)
 *   ["conversations", …]      → staleTime: 30_000   (default)
 *
 * `refetchOnWindowFocus: false` prevents refetch races with the WS handler
 * for ['conversation', id] (RESEARCH §"Pitfall C").
 */
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      gcTime: 5 * 60_000,
      retry: 2,
      refetchOnWindowFocus: false,
    },
  },
});
