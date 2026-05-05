import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, type RenderResult } from "@testing-library/react";
import type { ReactElement } from "react";

/**
 * RTL render() wrapped in a fresh QueryClientProvider per test —
 * prevents cache leaking across tests (TanStack Query v5 best practice).
 */
export function renderWithQueryClient(
  ui: ReactElement,
  opts: { client?: QueryClient } = {},
): RenderResult & { client: QueryClient } {
  const client =
    opts.client ??
    new QueryClient({
      defaultOptions: {
        queries: { retry: false, gcTime: 0, staleTime: 0 },
        mutations: { retry: false },
      },
    });
  const result = render(
    <QueryClientProvider client={client}>{ui}</QueryClientProvider>,
  );
  return Object.assign(result, { client });
}
