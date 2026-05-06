// FILE PURPOSE: Wave-0 stub for item 7 (ToolUsageChart YAxis must NOT overflow
// for long tool names; truncate to ~18 chars with full name in tooltip).
// Populated by plan 07.2-08.
import { describe, it } from "vitest";

describe("ToolUsageChart — item 7 (YAxis overflow fix)", () => {
  it.skip(
    "tickFormatter truncates tool names longer than 18 characters with ellipsis (Wave 0 stub - populated in plan 07.2-08)",
    () => {
      // Render with rows = [{ tool: "list_orders_for_customer_with_filtering", count: 5 }];
      // querySelectorAll('.recharts-cartesian-axis-tick-value') should contain
      // a node whose text starts with "list_orders_for_c" + "…" (18 chars + ellipsis).
    },
  );

  it.skip(
    "short tool names (<= 18 chars) render verbatim without truncation (Wave 0 stub - populated in plan 07.2-08)",
    () => {
      // Render with rows = [{ tool: "search_products", count: 5 }];
      // assert no ellipsis in the tick value text.
    },
  );
});
