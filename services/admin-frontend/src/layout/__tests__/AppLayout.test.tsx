import { describe, expect, it } from "vitest";
import { MemoryRouter } from "react-router";
import { ThemeProvider } from "../../context/ThemeContext";
import { renderWithQueryClient } from "../../test/renderWithQueryClient";
import AppLayout from "../AppLayout";

// AppLayout brings its own SidebarProvider in via SidebarProvider in the
// component tree (not the test wrapper) — see ../AppLayout.tsx.
function renderLayout(initialEntries: string[] = ["/dashboard"]) {
  return renderWithQueryClient(
    <MemoryRouter initialEntries={initialEntries}>
      <ThemeProvider>
        <AppLayout />
      </ThemeProvider>
    </MemoryRouter>,
  );
}

describe("AppLayout", () => {
  it("renders the three nav links: Dashboard, Conversations, Agents", () => {
    const { getByText } = renderLayout();
    expect(getByText("Dashboard")).toBeInTheDocument();
    expect(getByText("Conversations")).toBeInTheDocument();
    expect(getByText("Agents")).toBeInTheDocument();
  });

  it("renders the AgentKit wordmark in the sidebar (and possibly topbar)", () => {
    const { getAllByText } = renderLayout();
    // Wordmark may appear in sidebar header AND topbar — assert >=1.
    expect(getAllByText("AgentKit").length).toBeGreaterThanOrEqual(1);
  });

  it("renders a hamburger button (mobile sidebar trigger)", () => {
    const { container } = renderLayout();
    // TailAdmin's upstream label is "Toggle Sidebar" (verified verbatim in
    // services/admin-frontend/src/layout/AppHeader.tsx). The selector is
    // intentionally case-insensitive + substring-match so future upstream
    // pulls that change "Sidebar" -> "Sidebar Menu" don't break the gate.
    const hamburger = container.querySelector(
      "button[aria-label*='sidebar' i]",
    );
    expect(hamburger).not.toBeNull();
  });
});
