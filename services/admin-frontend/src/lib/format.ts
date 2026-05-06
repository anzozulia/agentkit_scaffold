import { format } from "date-fns";

/**
 * Format an ISO datetime string for admin UI display.
 * Output: HH:MM DD/MM/YYYY (e.g. "11:00 05/05/2026" for 2026-05-05T11:00:00Z).
 *
 * Phase 7.2 item 14 LOCKED via CONTEXT.md `<decisions>`. Normalizes locale
 * + timezone display across every admin timestamp consumer (Conversations
 * List, Conversation Detail, Turn Detail, Agents List).
 */
export function formatDateTime(iso: string): string {
  return format(new Date(iso), "HH:mm dd/MM/yyyy");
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
