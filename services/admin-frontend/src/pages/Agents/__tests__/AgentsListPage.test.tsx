// services/admin-frontend/src/pages/Agents/__tests__/AgentsListPage.test.tsx
//
// Behaviour tests for AgentsListPage (Phase 7 D-16 / 07-13 Task 3).
// 3 tests cover: 4-row render, click-to-navigate-to-edit, error 500 panel.

import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { renderWithQueryClient } from "../../../test/renderWithQueryClient";
import AgentsListPage from "../List";
import type { AgentConfigResponse } from "../../../types/api";

const SEED_AGENTS: AgentConfigResponse[] = [
  {
    key: "triage",
    display_name: "TriageAgent",
    role: "Front-line triage",
    model: "gpt-5.4",
    instructions: "You are a triage agent.",
    updated_at: "2026-05-04T08:00:00Z",
    updated_by_admin_id: "admin-1",
  },
  {
    key: "order",
    display_name: "OrderLookupAgent",
    role: "Order lookup specialist",
    model: "gpt-5.4-mini",
    instructions: "You are an order specialist.",
    updated_at: "2026-05-04T09:00:00Z",
    updated_by_admin_id: "admin-1",
  },
  {
    key: "catalog",
    display_name: "CatalogAgent",
    role: "Catalog Q&A",
    model: "gpt-5.4",
    instructions: "You are a catalog agent.",
    updated_at: "2026-05-04T10:00:00Z",
    updated_by_admin_id: "admin-1",
  },
  {
    key: "returns",
    display_name: "ReturnsAgent",
    role: "Returns and cancellations",
    model: "gpt-5.4",
    instructions: "You are a returns agent.",
    updated_at: "2026-05-04T11:00:00Z",
    updated_by_admin_id: "admin-1",
  },
];

function renderPage(initialEntry = "/agents") {
  return renderWithQueryClient(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/agents" element={<AgentsListPage />} />
        <Route
          path="/agents/:key"
          element={<div data-testid="edit-page">Agent Edit Page</div>}
        />
      </Routes>
    </MemoryRouter>,
  );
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

describe("AgentsListPage", () => {
  it("renders 4 rows from /api/admin/agents", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => SEED_AGENTS,
    });
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    });
    expect(screen.getByText("OrderLookupAgent")).toBeInTheDocument();
    expect(screen.getByText("CatalogAgent")).toBeInTheDocument();
    expect(screen.getByText("ReturnsAgent")).toBeInTheDocument();
  });

  it("clicking a row navigates to /agents/{key}", async () => {
    const user = userEvent.setup();
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => SEED_AGENTS,
    });
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("TriageAgent")).toBeInTheDocument();
    });
    // Click the row (the row's parent <tr> has an onClick)
    await user.click(screen.getByText("TriageAgent"));
    await waitFor(() => {
      expect(screen.getByTestId("edit-page")).toBeInTheDocument();
    });
  });

  it("renders ErrorPanel on 500", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 500,
      json: async () => ({}),
    });
    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Failed to load agents.")).toBeInTheDocument();
    });
  });
});
