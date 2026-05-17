// FILE PURPOSE: quick-260517-wha — VolumeChart X-axis tick formatting.
// Verifies that the `granularity` prop wires through to a tickFormatter
// on <XAxis>, so the SVG shows compact HH:mm / dd.MM tick labels
// instead of the raw ISO timestamp from the backend's date_trunc query.
//
// Recharts/jsdom gotcha (mirrors ToolUsageChart.test.tsx): jsdom returns
// 0×0 from ResponsiveContainer's ResizeObserver, which makes Recharts
// skip rendering tick <text> nodes. Mock ResponsiveContainer to inject
// explicit dimensions into the child chart via React.cloneElement, and
// stub ResizeObserver for completeness.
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
import VolumeChart from "../VolumeChart";

function tickTexts(container: HTMLElement): string[] {
  const ticks = container.querySelectorAll(
    ".recharts-cartesian-axis-tick-value tspan",
  );
  return Array.from(ticks).map((t) => t.textContent ?? "");
}

describe("VolumeChart X-axis tick formatting (quick-260517-wha)", () => {
  it("renders HH:mm ticks for granularity='hour'", () => {
    const { container } = render(
      <VolumeChart
        buckets={[
          { t: "2026-05-17T14:00:00Z", count: 3 },
          { t: "2026-05-17T15:00:00Z", count: 5 },
        ]}
        granularity="hour"
      />,
    );
    const texts = tickTexts(container);
    expect(texts).toContain("14:00");
    expect(texts).toContain("15:00");
    // Raw ISO must NOT appear among the tick labels.
    expect(texts).not.toContain("2026-05-17T14:00:00Z");
  });

  it("renders dd.MM ticks for granularity='day'", () => {
    const { container } = render(
      <VolumeChart
        buckets={[{ t: "2026-05-17T00:00:00Z", count: 10 }]}
        granularity="day"
      />,
    );
    const texts = tickTexts(container);
    expect(texts).toContain("17.05");
    expect(texts).not.toContain("2026-05-17T00:00:00Z");
  });
});
