// services/admin-frontend/src/hooks/useDashboardRange.ts
//
// URL-state hook for the Dashboard's range + granularity selection
// (Phase 7 D-23). The selection lives in the URL query string so refresh
// + share both preserve view, matching Phase 6 D-31 backend allowlist:
//   ?range=24h|7d|30d|custom&granularity=hour|day&from=ISO&to=ISO
//
// Defense-in-depth (T-07-09-01 mitigation): the parser allowlists `range`
// and `granularity` and falls back to defaults on mismatch even though the
// backend re-validates. `parseRange` is the trust boundary on the FE side.
//
// `buildStatsQueryString` is the export the DashboardPage passes to
// apiFetch — keeps the encoding rules colocated with the parsing rules.

import { useSearchParams } from "react-router";

export type RangePreset = "24h" | "7d" | "30d" | "custom";
export type Granularity = "hour" | "day";

export type DashboardRange = {
  range: RangePreset;
  granularity: Granularity;
  from: string | null; // ISO date; only used when range === "custom"
  to: string | null;
};

const DEFAULT_RANGE: DashboardRange = {
  range: "24h",
  granularity: "hour",
  from: null,
  to: null,
};

const VALID_RANGES: RangePreset[] = ["24h", "7d", "30d", "custom"];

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
    if (next.range === "custom" && next.from && next.to) {
      np.set("from", next.from);
      np.set("to", next.to);
    } else {
      np.delete("from");
      np.delete("to");
    }
    setParams(np);
  };
  return { range, setRange };
}

/**
 * Builds the `?range=...&granularity=...&from=...&to=...` query string the
 * DashboardPage passes to `apiFetch('/api/admin/stats/overview?...')`.
 * Mirrors `useDashboardRange.setRange` rules byte-for-byte so the URL
 * state and the backend request stay in lockstep.
 */
export function buildStatsQueryString(r: DashboardRange): string {
  const p = new URLSearchParams();
  p.set("range", r.range);
  p.set("granularity", r.granularity);
  if (r.range === "custom" && r.from && r.to) {
    p.set("from", r.from);
    p.set("to", r.to);
  }
  return p.toString();
}
