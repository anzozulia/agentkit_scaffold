// FILE PURPOSE: Item 7 — ToolUsageChart YAxis must NOT overflow for long
// tool names. The fix truncates names > 18 chars with a Unicode ellipsis;
// short names render verbatim. Recharts default <Tooltip /> preserves the
// full name on hover (no Tooltip change required).
// Populated by plan 07.2-08; previously a Wave-0 stub from plan 07.2-03.
import * as React from "react";
import { describe, expect, it, vi } from "vitest";
import { render } from "@testing-library/react";

// Recharts' ResponsiveContainer measures its parent via ResizeObserver and
// jsdom returns 0×0 — BarChart then refuses to render axes/ticks. Mock
// ResponsiveContainer to inject explicit dimensions into its single child
// chart via React.cloneElement, and stub ResizeObserver for completeness.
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
      { style: { width: 600, height: 300 } },
      ReactLib.cloneElement(children, { width: 600, height: 300 }),
    );
  return { ...actual, ResponsiveContainer: FixedSize };
});

// Import the component AFTER vi.mock declarations so the mocked module is
// resolved when the component imports recharts.
import ToolUsageChart from "../ToolUsageChart";

function tickTexts(container: HTMLElement): string[] {
  const ticks = container.querySelectorAll(
    ".recharts-cartesian-axis-tick-value tspan",
  );
  return Array.from(ticks).map((t) => t.textContent ?? "");
}

describe("ToolUsageChart — item 7 (YAxis overflow fix)", () => {
  it("tickFormatter truncates tool names longer than 18 characters with ellipsis", () => {
    const longName = "list_orders_for_customer_with_filtering"; // 39 chars
    const { container } = render(
      <ToolUsageChart rows={[{ tool: longName, count: 5, error_count: 0 }]} />,
    );
    const expected = `${longName.slice(0, 18)}…`; // "list_orders_for_c…"
    expect(tickTexts(container)).toContain(expected);
  });

  it("short tool names (<= 18 chars) render verbatim without truncation", () => {
    const shortName = "search_products"; // 15 chars
    const { container } = render(
      <ToolUsageChart
        rows={[{ tool: shortName, count: 5, error_count: 0 }]}
      />,
    );
    const texts = tickTexts(container);
    expect(texts).toContain(shortName);
    // No spurious truncation — the verbatim-with-ellipsis form must NOT appear.
    expect(texts).not.toContain(`${shortName.slice(0, 18)}…`);
  });
});
