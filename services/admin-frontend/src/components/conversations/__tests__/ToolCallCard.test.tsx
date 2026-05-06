// services/admin-frontend/src/components/conversations/__tests__/ToolCallCard.test.tsx
//
// Behaviour tests for ToolCallCard (Phase 7 D-12 / 07-11 Task 1).
// Seven tests cover collapsed-by-default, click-to-expand, success/error
// border + badge, expanded error text, duration_ms rendering, and an
// XSS-via-args safety check (Security V10 / T-07-11-01 mitigation).

import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ToolCallCard from "../ToolCallCard";
import type { ToolCallDetail } from "../../../types/api";

function makeToolCall(overrides: Partial<ToolCallDetail> = {}): ToolCallDetail {
  return {
    id: "tc-1",
    tool_name: "lookup_order",
    args: { order_id: "ord-7" },
    result: { status: "shipped" },
    started_at: "2026-05-05T00:00:00Z",
    completed_at: "2026-05-05T00:00:00.500Z",
    duration_ms: 500,
    error: null,
    ...overrides,
  };
}

describe("ToolCallCard", () => {
  it("collapsed by default — no <pre> element visible", () => {
    const { container } = render(<ToolCallCard toolCall={makeToolCall()} />);
    expect(container.querySelector("pre")).toBeNull();
  });

  it("clicking header expands args + result <pre>", async () => {
    const user = userEvent.setup();
    const { container } = render(<ToolCallCard toolCall={makeToolCall()} />);
    await user.click(screen.getByRole("button"));
    const pres = container.querySelectorAll("pre");
    expect(pres.length).toBeGreaterThanOrEqual(2);
    // The first <pre> should contain the JSON.stringify of args
    const argsText = JSON.stringify({ order_id: "ord-7" }, null, 2);
    expect(pres[0]?.textContent).toContain(argsText);
  });

  it("error tool call has red border + 'Error' badge", () => {
    const { container } = render(
      <ToolCallCard toolCall={makeToolCall({ error: "boom" })} />,
    );
    // Outer wrapper should carry the border-error-500 class
    const outer = container.firstChild as HTMLElement | null;
    expect(outer?.className).toContain("border-error-500");
    expect(screen.getByText("Error")).toBeInTheDocument();
  });

  it("success tool call has 'Success' badge", () => {
    render(<ToolCallCard toolCall={makeToolCall({ error: null })} />);
    expect(screen.getByText("Success")).toBeInTheDocument();
  });

  it("expanded error shows the error text", async () => {
    const user = userEvent.setup();
    render(<ToolCallCard toolCall={makeToolCall({ error: "boom" })} />);
    await user.click(screen.getByRole("button"));
    expect(screen.getByText("boom")).toBeInTheDocument();
  });

  it("renders duration_ms via formatDuration helper (Phase 7.2 item 15)", () => {
    // formatDuration: 1234ms → "1.23 s" (>= 1000ms uses '<n.nn> s' shape).
    render(<ToolCallCard toolCall={makeToolCall({ duration_ms: 1234 })} />);
    expect(screen.getByText("1.23 s")).toBeInTheDocument();
    // And a sub-second case → '<n> ms' shape.
    render(<ToolCallCard toolCall={makeToolCall({ duration_ms: 845 })} />);
    expect(screen.getByText("845 ms")).toBeInTheDocument();
  });

  it("args/result rendered as <pre> text — XSS guard", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <ToolCallCard
        toolCall={makeToolCall({
          args: { evil: "<script>alert(1)</script>" },
        })}
      />,
    );
    await user.click(screen.getByRole("button"));
    // Critical: no <script> tag injected into the DOM. The literal string
    // is escaped by React text rendering inside <pre>.
    expect(container.querySelector("script")).toBeNull();
    // The literal raw text IS present in the <pre> as text content
    const pre = container.querySelector("pre");
    expect(pre?.textContent).toContain("<script>alert(1)</script>");
  });
});
