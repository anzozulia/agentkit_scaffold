import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { renderWithQueryClient } from "../../../test/renderWithQueryClient";
import DashboardPage from "../Home";

function makeStatsResponse(): unknown {
  const oneTile = { current: 100, previous: 80, delta_pct: 25 };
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
      total_conversations: oneTile,
      total_messages: oneTile,
      avg_messages_per_conversation: oneTile,
      avg_duration_ms: oneTile,
      p50_turn_latency_ms: oneTile,
      p95_turn_latency_ms: oneTile,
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

describe("DashboardPage", () => {
  it("renders 6 KPI labels + 4 chart titles when query resolves", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeStatsResponse(),
    });
    renderWithQueryClient(
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(screen.getByText("Total conversations")).toBeInTheDocument();
    });
    expect(screen.getByText("Conversation volume")).toBeInTheDocument();
    // "Turn latency p50" and "Turn latency p95" are KPI tile labels; the
    // chart heading is the literal "Turn latency (p50 vs p95)" — match it
    // unambiguously.
    expect(
      screen.getByText("Turn latency (p50 vs p95)"),
    ).toBeInTheDocument();
    expect(screen.getByText("Tool usage")).toBeInTheDocument();
    expect(screen.getByText("Conversation duration")).toBeInTheDocument();
  });

  it("range dropdown selection updates URL", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => makeStatsResponse(),
    });
    const user = userEvent.setup();
    renderWithQueryClient(
      <MemoryRouter initialEntries={["/dashboard?range=24h&granularity=hour"]}>
        <DashboardPage />
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(screen.getByText("Total conversations")).toBeInTheDocument();
    });
    await user.selectOptions(
      screen.getByRole("combobox"),
      "Last 7d — daily",
    );
    // The next fetch URL should include range=7d
    await waitFor(() => {
      const calls = (fetch as ReturnType<typeof vi.fn>).mock.calls.map(
        (c) => c[0] as string,
      );
      expect(
        calls.some(
          (u) => u.includes("range=7d") && u.includes("granularity=day"),
        ),
      ).toBe(true);
    });
  });

  it("renders ErrorPanel on 500", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 500,
    });
    renderWithQueryClient(
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(screen.getByText("Failed to load dashboard.")).toBeInTheDocument();
    });
  });
});
