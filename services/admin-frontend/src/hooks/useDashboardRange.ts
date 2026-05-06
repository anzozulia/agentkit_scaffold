// services/admin-frontend/src/hooks/useDashboardRange.ts
//
// URL-state hook for the Dashboard's range + granularity selection
// (Phase 7 D-23). The selection lives in the URL query string so refresh
// + share both preserve view, matching Phase 6 D-31 backend allowlist:
//   ?range=24h|7d|30d&granularity=hour|day
//
// Phase 7.2 item 11: the user-facing arbitrary-date range option is
// removed. The `from` / `to` URL params are no longer set by the FE;
// the backend continues to accept them on the wire (no contract change),
// but the FE only emits the 3 preset combos.
//
// Defense-in-depth (T-07-09-01 mitigation): the parser allowlists `range`
// and `granularity` and falls back to defaults on mismatch even though the
// backend re-validates. `parseRange` is the trust boundary on the FE side.
//
// `buildStatsQueryString` is the export the DashboardPage passes to
// apiFetch — keeps the encoding rules colocated with the parsing rules.

import { useSearchParams } from "react-router";

export type RangePreset = "24h" | "7d" | "30d";
export type Granularity = "hour" | "day";

export type DashboardRange = {
  range: RangePreset;
  granularity: Granularity;
  from: string | null;
  to: string | null;
};

const DEFAULT_RANGE: DashboardRange = {
  range: "24h",
  granularity: "hour",
  from: null,
  to: null,
};

const VALID_RANGES: RangePreset[] = ["24h", "7d", "30d"];

function parseRange(p: URLSearchParams): DashboardRange {
  const rawRange = p.get("range") ?? "24h";
  if (!VALID_RANGES.includes(rawRange as RangePreset)) return DEFAULT_RANGE;
  const range = rawRange as RangePreset;
  const rawGran = p.get("granularity") ?? "hour";
  if (rawGran !== "hour" && rawGran !== "day") return DEFAULT_RANGE;
  return {
    range,
    granularity: rawGran,
    from: p.get("from"),
    to: p.get("to"),
  };
}

export function useDashboardRange(): {
  range: DashboardRange;
  setRange: (next: DashboardRange) => void;
} {
  const [params, setParams] = useSearchParams();
  const range = parseRange(params);
  const setRange = (next: DashboardRange) => {
    const np = new URLSearchParams(params);
    np.set("range", next.range);
    np.set("granularity", next.granularity);
    np.delete("from");
    np.delete("to");
    setParams(np);
  };
  return { range, setRange };
}

/**
 * Builds the `?range=...&granularity=...` query string the DashboardPage
 * passes to `apiFetch('/api/admin/stats/overview?...')`. Mirrors
 * `useDashboardRange.setRange` rules byte-for-byte so the URL state and
 * the backend request stay in lockstep.
 */
export function buildStatsQueryString(r: DashboardRange): string {
  const p = new URLSearchParams();
  p.set("range", r.range);
  p.set("granularity", r.granularity);
  return p.toString();
}
