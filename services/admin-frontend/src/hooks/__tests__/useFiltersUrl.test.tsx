// services/admin-frontend/src/hooks/__tests__/useFiltersUrl.test.ts
//
// Behaviour tests for the useFiltersUrl hook (Phase 7 D-30 / 07-10 Task 1).
// Probe pattern: a tiny FiltersProbe component renders the hook output and
// captures the live hook reference via onSet so each test can call setFilter
// and clearFilter against the *current* render's hook instance.

import { describe, expect, it } from "vitest";
import { act, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { useFiltersUrl } from "../useFiltersUrl";

type HookValue = ReturnType<typeof useFiltersUrl>;

function FiltersProbe({ onSet }: { onSet: (h: HookValue) => void }) {
  const hook = useFiltersUrl();
  // Capture on every render so the latest setter closure is available.
  onSet(hook);
  const loc = useLocation();
  return (
    <div>
      <span data-testid="filters">{JSON.stringify(hook.filters)}</span>
      <span data-testid="search">{loc.search}</span>
    </div>
  );
}

function setup(initialEntry: string): { getHook: () => HookValue } {
  let captured: HookValue | undefined;
  render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route
          path="*"
          element={
            <FiltersProbe
              onSet={(h) => {
                captured = h;
              }}
            />
          }
        />
      </Routes>
    </MemoryRouter>,
  );
  return {
    getHook: () => {
      if (!captured) throw new Error("hook not captured yet");
      return captured;
    },
  };
}

describe("useFiltersUrl", () => {
  it("parses filters from the URL", () => {
    setup(
      "/conversations?from=2026-04-01&to=2026-04-30&status=active",
    );
    const filters = JSON.parse(
      screen.getByTestId("filters").textContent ?? "{}",
    );
    expect(filters.from).toBe("2026-04-01");
    expect(filters.to).toBe("2026-04-30");
    expect(filters.status).toBe("active");
  });

  it("setFilter updates the URL and resets page to 1", () => {
    const { getHook } = setup("/conversations?page=3");
    act(() => {
      getHook().setFilter("status", "ended");
    });
    const search = screen.getByTestId("search").textContent ?? "";
    expect(search).toContain("status=ended");
    expect(search).toContain("page=1");
    expect(search).not.toContain("page=3");
  });

  it("setFilter with null deletes the param", () => {
    const { getHook } = setup("/conversations?status=active");
    act(() => {
      getHook().setFilter("status", null);
    });
    const search = screen.getByTestId("search").textContent ?? "";
    expect(search).not.toContain("status=");
  });

  it("clearFilter removes the param", () => {
    const { getHook } = setup("/conversations?agent=TriageAgent");
    act(() => {
      getHook().clearFilter("agent");
    });
    const search = screen.getByTestId("search").textContent ?? "";
    expect(search).not.toContain("agent=");
  });

  it("has_tool_calls boolean roundtrip", () => {
    const { getHook } = setup("/conversations?has_tool_calls=true");
    // Initial parse: has_tool_calls === true
    let filters = JSON.parse(
      screen.getByTestId("filters").textContent ?? "{}",
    );
    expect(filters.has_tool_calls).toBe(true);

    // Set to false → URL still carries has_tool_calls=false
    act(() => {
      getHook().setFilter("has_tool_calls", false);
    });
    let search = screen.getByTestId("search").textContent ?? "";
    expect(search).toContain("has_tool_calls=false");
    filters = JSON.parse(screen.getByTestId("filters").textContent ?? "{}");
    expect(filters.has_tool_calls).toBe(false);

    // Clear → has_tool_calls absent from URL
    act(() => {
      getHook().clearFilter("has_tool_calls");
    });
    search = screen.getByTestId("search").textContent ?? "";
    expect(search).not.toContain("has_tool_calls=");
  });
});
