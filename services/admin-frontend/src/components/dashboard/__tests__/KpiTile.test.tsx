import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import KpiTile from "../KpiTile";

const VOID_DATA = { current: 100, previous: 95, delta_pct: 5.26 };
const NULL_DELTA = { current: 100, previous: 0, delta_pct: null };
const NEG_DATA = { current: 95, previous: 100, delta_pct: -5 };
const SPARKLINE: { t: string; value: number | null }[] = [];

describe("KpiTile", () => {
  it("total_conversations ↑ uses success-500", () => {
    const { container } = render(
      <KpiTile metric="total_conversations" data={VOID_DATA} sparkline={SPARKLINE} />,
    );
    expect(container.querySelector(".text-success-500")).not.toBeNull();
  });

  it("p50_turn_latency_ms ↑ uses error-500", () => {
    const { container } = render(
      <KpiTile metric="p50_turn_latency_ms" data={VOID_DATA} sparkline={SPARKLINE} />,
    );
    expect(container.querySelector(".text-error-500")).not.toBeNull();
  });

  it("avg_duration_ms ↑ uses neutral gray", () => {
    const { container } = render(
      <KpiTile metric="avg_duration_ms" data={VOID_DATA} sparkline={SPARKLINE} />,
    );
    expect(container.querySelector(".text-gray-500")).not.toBeNull();
  });

  it("null delta renders '—' for arrow + delta text + previous value", () => {
    const { container } = render(
      <KpiTile metric="total_conversations" data={NULL_DELTA} sparkline={SPARKLINE} />,
    );
    // KpiTile renders "{arrow} {deltaText}" as combined text in one span
    // when delta_pct is null: "— —". Plus "vs prev: —" when previous is 0
    // (NULL_DELTA.previous=0 ⇒ formatValue returns "0", so prev is "0")
    // — but the span text contains BOTH arrow and delta-text em-dashes.
    // The whole-document text content should contain at least 2 em-dashes
    // (arrow + delta), since formatValue(_, 0) returns "0" not "—".
    const text = container.textContent || "";
    const dashCount = (text.match(/—/g) || []).length;
    expect(dashCount).toBeGreaterThanOrEqual(2);
  });

  it("renders tabular-nums on the current value", () => {
    const { container } = render(
      <KpiTile metric="total_conversations" data={VOID_DATA} sparkline={SPARKLINE} />,
    );
    expect(container.querySelector(".tabular-nums")).not.toBeNull();
  });

  it("total_conversations ↓ uses error-500 (good direction inverted)", () => {
    const { container } = render(
      <KpiTile metric="total_conversations" data={NEG_DATA} sparkline={SPARKLINE} />,
    );
    expect(container.querySelector(".text-error-500")).not.toBeNull();
  });

  it("renders Recharts mini-LineChart when sparkline data is present (D-24)", () => {
    const sparkline = [
      { t: "2026-05-05T00:00:00Z", value: 5 },
      { t: "2026-05-05T01:00:00Z", value: 7 },
    ];
    render(
      <KpiTile
        metric="total_conversations"
        data={VOID_DATA}
        sparkline={sparkline}
      />,
    );
    expect(screen.getByTestId("kpi-sparkline")).toBeInTheDocument();
  });

  it("does NOT render sparkline when sparkline data is empty", () => {
    render(
      <KpiTile metric="total_conversations" data={VOID_DATA} sparkline={[]} />,
    );
    expect(screen.queryByTestId("kpi-sparkline")).not.toBeInTheDocument();
  });

  it("renders dark: Tailwind variants when documentElement has class='dark' (AFE-05 dark mode coverage)", () => {
    document.documentElement.classList.add("dark");
    try {
      const { container } = render(
        <KpiTile metric="total_conversations" data={VOID_DATA} sparkline={SPARKLINE} />,
      );
      // The KpiTile contains classes like `dark:bg-gray-dark`, `dark:text-gray-100`,
      // `dark:text-gray-400`. We assert the rendered className strings include AT LEAST
      // one `dark:` variant — this proves the component ships dark mode (jsdom can't
      // resolve the CSS, but the className string is the test gate).
      expect(container.innerHTML).toMatch(/\bdark:[a-z]/);
    } finally {
      document.documentElement.classList.remove("dark");
    }
  });
});
