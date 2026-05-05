// services/admin-frontend/src/hooks/useAvailableModels.ts
//
// useQuery wrapping GET /api/admin/agents/models (Phase 6 D-44).
// Backend returns the GPT-5 family allowlist loaded at backend startup.
//
// staleTime: Infinity — backend's app.state.available_models is set at
// startup and effectively static for the session (Phase 7 D-27); refetch
// would be wasted work. gcTime: Infinity to keep in cache for the session.

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "../lib/apiClient";
import type { AvailableModelsResponse } from "../types/api";

export function useAvailableModels() {
  return useQuery<AvailableModelsResponse>({
    queryKey: ["agents", "models"],
    queryFn: async () => {
      const res = await apiFetch("/api/admin/agents/models");
      if (!res.ok) throw new Error(`Models fetch failed: ${res.status}`);
      return res.json();
    },
    staleTime: Infinity,
    gcTime: Infinity,
  });
}
