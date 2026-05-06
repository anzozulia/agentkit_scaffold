// services/admin-frontend/src/components/dashboard/__tests__/KpiTile.test.tsx
//
// Phase 7.2 item 10: KpiTile is simplified to label + current value only.
// The sparkline mini-chart, prev-period delta arrow + percentage, and
// "vs prev" subtext are deleted. Tests assert the surviving behaviour:
// label rendering, value formatting (ms suffix for *_ms metrics, 1
// decimal for avg_messages_per_conversation, integer thousand-grouping
// for the rest), tabular-nums on the value span, and dark-mode classes.

import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import KpiTile from "../KpiTile";

const VOID_DATA = { current: 100, previous: 95, delta_pct: 5.26 };

describe("KpiTile", () => {
  it("renders the label for total_conversations", () => {
    render(<KpiTile metric="total_conversations" data={VOID_DATA} />);
    expect(screen.getByText("Total conversations")).toBeInTheDocument();
  });

  it("renders the current value with thousand-grouping for integer metrics", () => {
    render(
      <KpiTile
        metric="total_conversations"
        data={{ current: 12_345, previous: null, delta_pct: null }}
      />,
    );
    // toLocaleString defaults to en-US in jsdom; 12,345 is the expected
    // grouping. We use a regex tolerant of locale variants (comma OR
    // non-breaking space OR period thousand separator).
    expect(screen.getByText(/12[,.  ]?345/)).toBeInTheDocument();
  });

  it("appends ' ms' for sub-second *_ms metrics", () => {
    render(
      <KpiTile
        metric="p50_turn_latency_ms"
        data={{ current: 250, previous: null, delta_pct: null }}
      />,
    );
    expect(screen.getByText(/250\s*ms/)).toBeInTheDocument();
  });

  it("renders 's' suffix for *_ms metrics >= 1000ms", () => {
    render(
      <KpiTile
        metric="avg_duration_ms"
        data={{ current: 1366, previous: null, delta_pct: null }}
      />,
    );
    expect(screen.getByText("1.37 s")).toBeInTheDocument();
  });

  it("renders avg_messages_per_conversation with one decimal", () => {
    render(
      <KpiTile
        metric="avg_messages_per_conversation"
        data={{ current: 4.5, previous: null, delta_pct: null }}
      />,
    );
    expect(screen.getByText("4.5")).toBeInTheDocument();
  });

  it("renders '—' when current is null", () => {
    render(
      <KpiTile
        metric="total_conversations"
        data={{ current: null, previous: null, delta_pct: null }}
      />,
    );
    expect(screen.getByText("—")).toBeInTheDocument();
  });

  it("renders tabular-nums on the current value", () => {
    const { container } = render(
      <KpiTile metric="total_conversations" data={VOID_DATA} />,
    );
    expect(container.querySelector(".tabular-nums")).not.toBeNull();
  });

  it("does NOT render any sparkline (Phase 7.2 item 10)", () => {
    const { container } = render(
      <KpiTile metric="total_conversations" data={VOID_DATA} />,
    );
    expect(
      container.querySelector('[data-testid="kpi-sparkline"]'),
    ).toBeNull();
  });

  it("does NOT render any 'vs prev' subtext (Phase 7.2 item 10)", () => {
    const { container } = render(
      <KpiTile metric="total_conversations" data={VOID_DATA} />,
    );
    expect(container.textContent || "").not.toMatch(/vs prev/i);
  });

  it("renders dark: Tailwind variants when documentElement has class='dark'", () => {
    document.documentElement.classList.add("dark");
    try {
      const { container } = render(
        <KpiTile metric="total_conversations" data={VOID_DATA} />,
      );
      expect(container.innerHTML).toMatch(/\bdark:[a-z]/);
    } finally {
      document.documentElement.classList.remove("dark");
    }
  });
});
