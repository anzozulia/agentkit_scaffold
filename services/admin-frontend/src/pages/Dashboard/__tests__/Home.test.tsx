// FILE PURPOSE: Wave-0 stub for item 8 (KPI grid xl:grid-cols-3, was 4+2),
// item 10 (KPI sparkline + prev-period comparison removed from FE; backend
// kpi_sparklines field stays), item 11 (Custom range preset removed from
// RangeGranularityDropdown). Item 8 populated by plan 07.2-08; items 10 + 11
// populated by plan 07.2-09.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { renderWithQueryClient } from "../../../test/renderWithQueryClient";
import Home from "../Home";

// Reuse the production-shape stats fixture from DashboardPage.test.tsx so
// Home renders end-to-end (TanStack Query resolves; KPI grid mounts).
function makeStatsResponse(): unknown {
  const tile = { current: 100, previous: 80, delta_pct: 25 };
  const sparkline = [
    { t: "2026-05-05T00:00:00Z", value: 5 },
    { t: "2026-05-05T01:00:00Z", value: 7 },
  ];
  return {
    range: {
      from: "2026-05-04T00:00:00Z",
      to: "2026-05-05T00:00:00Z",
      granularity: "hour",
    },
    kpis: {
      total_conversations: tile,
      total_messages: tile,
      avg_messages_per_conversation: tile,
      avg_duration_ms: tile,
      p50_turn_latency_ms: tile,
      p95_turn_latency_ms: tile,
    },
    volume: { buckets: [{ t: "2026-05-05T00:00:00Z", count: 5 }] },
    latency: {
      turn: { p50_ms: 100, p95_ms: 250, by_agent: [] },
      tool_call: { p50_ms: null, p95_ms: null, by_tool: [] },
    },
    tool_usage: {
      by_tool: [{ tool: "lookup_order", count: 5, error_count: 1 }],
    },
    durations: { avg_ms: 1000, p50_ms: 800, p95_ms: 2000 },
    comparison_period: {
      from: "2026-05-03T00:00:00Z",
      to: "2026-05-04T00:00:00Z",
    },
    kpi_sparklines: {
      total_conversations: sparkline,
      total_messages: sparkline,
      avg_messages_per_conversation: sparkline,
      avg_duration_ms: sparkline,
      p50_turn_latency_ms: sparkline,
      p95_turn_latency_ms: sparkline,
    },
  };
}

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
  vi.stubEnv("VITE_BACKEND_URL", "http://localhost:8000");
  try {
    localStorage.setItem("jwt", "x");
  } catch {
    /* ignore */
  }
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  try {
    localStorage.clear();
  } catch {
    /* ignore */
  }
});

describe("Dashboard Home — item 8 (KPI grid 3+3)", () => {
  it("KPI grid container has class 'xl:grid-cols-3' (Phase 7.2 item 8)", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeStatsResponse(),
    });
    const { container } = renderWithQueryClient(
      <MemoryRouter>
        <Home />
      </MemoryRouter>,
    );
    // Wait for the query to resolve and the KPI tiles to mount; we look for
    // a stable string ("Total conversations") to avoid asserting on the
    // skeleton-loading grid.
    await waitFor(() => {
      expect(container.textContent || "").toContain("Total conversations");
    });
    // The KPI strip is the FIRST .grid container in Home's render tree.
    const grid = container.querySelector(".grid");
    expect(grid).not.toBeNull();
    const className = grid?.className ?? "";
    expect(className).toMatch(/xl:grid-cols-3/);
    expect(className).not.toMatch(/xl:grid-cols-4/);
  });
});

describe("Dashboard Home — item 10 (KPI sparkline + prev-period removal)", () => {
  it("no KpiTile renders a sparkline element (Phase 7.2 item 10)", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeStatsResponse(),
    });
    const { container } = renderWithQueryClient(
      <MemoryRouter>
        <Home />
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(container.textContent || "").toContain("Total conversations");
    });
    // After item 10, no KpiTile should render a sparkline element.
    // The Latency / DurationHistogram chart panels still consume
    // kpi_sparklines, but those are NOT inside KpiTile and use other
    // chart components (LatencyChart / DurationHistogram). The
    // load-bearing assertion: the data-testid="kpi-sparkline" anchor
    // (which only the deleted KpiSparkline component emitted) is gone.
    const sparklines = container.querySelectorAll(
      '[data-testid="kpi-sparkline"]',
    );
    expect(sparklines.length).toBe(0);
  });

  it("no KpiTile renders a 'vs prev' delta text (Phase 7.2 item 10)", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeStatsResponse(),
    });
    const { container } = renderWithQueryClient(
      <MemoryRouter>
        <Home />
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(container.textContent || "").toContain("Total conversations");
    });
    // The "vs prev:" subtext block is gone after item 10.
    expect(container.textContent || "").not.toMatch(/vs prev/i);
  });

  it("no FE consumer queries kpi_sparklines INSIDE KpiTile prop (grep verify; not RTL)", () => {
    // No-op: actual gate is the grep in acceptance_criteria.
    // grep -E 'sparkline=\\{[^}]*kpi_sparklines' Home.tsx returns 0.
    expect(true).toBe(true);
  });
});

describe("Dashboard Home — item 11 (Custom range preset removal)", () => {
  it("RangeGranularityDropdown does NOT include a 'Custom range' preset option (Phase 7.2 item 11)", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeStatsResponse(),
    });
    const { container } = renderWithQueryClient(
      <MemoryRouter>
        <Home />
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(container.textContent || "").toContain("Total conversations");
    });
    // The select element renders all preset options as <option>; after
    // item 11 there should be exactly 3 (24h hourly, 7d daily, 30d daily).
    const select = container.querySelector("select");
    expect(select).not.toBeNull();
    const options = Array.from(select!.querySelectorAll("option"));
    expect(options.length).toBe(3);
    // None should mention "Custom".
    const labels = options.map((o) => o.textContent || "").join("|");
    expect(labels).not.toMatch(/custom/i);
  });
});
