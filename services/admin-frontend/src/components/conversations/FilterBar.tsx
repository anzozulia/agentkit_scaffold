// services/admin-frontend/src/components/conversations/FilterBar.tsx
//
// Filter row above the Conversations table (Phase 7 D-30 / 07-10 Task 2).
// Phase 7.2 item 12: the boolean tool-call toggle is removed from this row.
// Inputs:
//   1. DateRangePicker (from/to)        — flatpickr range-mode popover
//   2. Status select                    — {active, ended, any}
//   3. Agent select                     — {Triage, Order, Catalog, Returns}
//   4. User name search input           — debounced 300ms before URL push
//
// All inputs read/write through useFiltersUrl so the URL is the single
// source of truth (refresh + share preserve view per CONV-03 / D-30).
//
// User-name debounce: typing fires local state immediately for responsive
// UX, then a 300ms setTimeout pushes to URL (and triggers refetch) only
// after the user pauses. clearTimeout on every keystroke = single push.

import { useEffect, useState } from "react";
import DateRangePicker from "./DateRangePicker";
import { useFiltersUrl } from "../../hooks/useFiltersUrl";

const AGENT_OPTIONS = [
  "TriageAgent",
  "OrderLookupAgent",
  "CatalogAgent",
  "ReturnsAgent",
];

export default function FilterBar() {
  const { filters, setFilter } = useFiltersUrl();
  const [localUserName, setLocalUserName] = useState(filters.user_name ?? "");

  // Debounce user-name search 300ms before pushing to URL (D-30).
  useEffect(() => {
    const t = setTimeout(() => {
      if (localUserName !== (filters.user_name ?? "")) {
        setFilter("user_name", localUserName === "" ? null : localUserName);
      }
    }, 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [localUserName]);

  return (
    <div className="flex flex-wrap gap-3 items-center">
      <DateRangePicker
        from={filters.from}
        to={filters.to}
        onChange={({ from, to }) => {
          setFilter("from", from);
          setFilter("to", to);
        }}
      />
      <select
        value={filters.status ?? ""}
        onChange={(e) =>
          setFilter(
            "status",
            e.target.value === ""
              ? null
              : (e.target.value as "active" | "ended"),
          )
        }
        className="rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-dark px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
        aria-label="Status filter"
      >
        <option value="">Status: any</option>
        <option value="active">Active</option>
        <option value="ended">Ended</option>
      </select>
      <select
        value={filters.agent ?? ""}
        onChange={(e) =>
          setFilter("agent", e.target.value === "" ? null : e.target.value)
        }
        className="rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-dark px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
        aria-label="Agent filter"
      >
        <option value="">Agent: any</option>
        {AGENT_OPTIONS.map((a) => (
          <option key={a} value={a}>
            {a}
          </option>
        ))}
      </select>
      <input
        type="search"
        value={localUserName}
        onChange={(e) => setLocalUserName(e.target.value)}
        placeholder="Search user name…"
        className="rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-dark px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
        aria-label="User name search"
      />
    </div>
  );
}
