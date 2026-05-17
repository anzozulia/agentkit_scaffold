// FILE PURPOSE: quick-260517-wha — LatencyChart X-axis tick formatting.
// Mirror of VolumeChart.test.tsx — verifies that the `granularity` prop
// wires through to a tickFormatter on <XAxis>, so the SVG shows compact
// HH:mm / dd.MM tick labels instead of the raw ISO timestamp.
//
// Recharts/jsdom gotcha — same pattern as VolumeChart.test.tsx /
// ToolUsageChart.test.tsx (mock ResponsiveContainer + stub ResizeObserver).
import * as React from "react";
import { describe, expect, it, vi } from "vitest";
import { render } from "@testing-library/react";

class ResizeObserverStub {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
}
type GlobalWithRO = typeof globalThis & { ResizeObserver?: unknown };
const g = globalThis as GlobalWithRO;
g.ResizeObserver ||= ResizeObserverStub;

vi.mock("recharts", async () => {
  const actual =
    await vi.importActual<typeof import("recharts")>("recharts");
  const ReactLib =
    await vi.importActual<typeof import("react")>("react");
  type RCProps = {
    children: React.ReactElement<{ width?: number; height?: number }>;
  };
  const FixedSize = ({ children }: RCProps) =>
    ReactLib.createElement(
      "div",
      { style: { width: 800, height: 300 } },
      ReactLib.cloneElement(children, { width: 800, height: 300 }),
    );
  return { ...actual, ResponsiveContainer: FixedSize };
});

// Import the component AFTER vi.mock declarations so the mocked module is
// resolved when the component imports recharts.
import LatencyChart from "../LatencyChart";

function tickTexts(container: HTMLElement): string[] {
  const ticks = container.querySelectorAll(
    ".recharts-cartesian-axis-tick-value tspan",
  );
  return Array.from(ticks).map((t) => t.textContent ?? "");
}

describe("LatencyChart X-axis tick formatting (quick-260517-wha)", () => {
  it("renders HH:mm ticks for granularity='hour'", () => {
    const { container } = render(
      <LatencyChart
        buckets={[{ t: "2026-05-17T14:00:00Z", p50: 100, p95: 200 }]}
        granularity="hour"
      />,
    );
    const texts = tickTexts(container);
    expect(texts).toContain("14:00");
    expect(texts).not.toContain("2026-05-17T14:00:00Z");
  });

  it("renders dd.MM ticks for granularity='day'", () => {
    const { container } = render(
      <LatencyChart
        buckets={[{ t: "2026-05-17T00:00:00Z", p50: 100, p95: 200 }]}
        granularity="day"
      />,
    );
    const texts = tickTexts(container);
    expect(texts).toContain("17.05");
    expect(texts).not.toContain("2026-05-17T00:00:00Z");
  });
});
