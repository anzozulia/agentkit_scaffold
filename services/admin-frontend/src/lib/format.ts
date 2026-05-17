import { format } from "date-fns";

/**
 * Format an ISO datetime string for admin UI display.
 * Output: HH:MM DD.MM.YYYY (e.g. "11:00 05.05.2026" for 2026-05-05T11:00:00Z).
 */
export function formatDateTime(iso: string): string {
  return format(new Date(iso), "HH:mm dd.MM.yyyy");
}

/**
 * Format a duration in milliseconds for admin UI display.
 *
 * Rules (Phase 7.2 item 15 LOCKED via CONTEXT.md `<decisions>`):
 * - < 1000ms: "<n> ms" (e.g. "845 ms")
 * - >= 1000ms: "<n.nn> s" (two decimals, e.g. 1366 → "1.37 s")
 * - Mandatory single space between number and unit.
 */
export function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}

/**
 * Compact tick label for time-bucket X axes
 * (quick-260517-wha — dashboard chart date formatting).
 *
 * granularity="hour" → "HH:mm" (e.g. "14:00")
 * granularity="day"  → "dd.MM" (e.g. "17.05")
 *
 * Pair with `formatBucketTooltip` for the full HH:mm dd.MM.yyyy form
 * on tooltip hover. Tick is short to avoid axis-label overlap; the
 * tooltip carries the year.
 */
export function formatBucketTick(
  iso: string,
  granularity: "hour" | "day",
): string {
  return format(new Date(iso), granularity === "hour" ? "HH:mm" : "dd.MM");
}

/**
 * Full tooltip label for time-bucket charts. Currently a thin
 * re-export of `formatDateTime` (HH:mm dd.MM.yyyy) — kept under a
 * distinct name so chart consumers don't have to know which helper
 * to call. If the tooltip format ever diverges from the row format,
 * this is the swap point.
 */
export const formatBucketTooltip = formatDateTime;
