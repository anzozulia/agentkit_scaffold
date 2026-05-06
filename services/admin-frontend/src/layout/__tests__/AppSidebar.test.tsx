// FILE PURPOSE: Items 4 (Logout button moves to AppSidebar bottom) + 5
// (sidebar nav rows have transparent baseline border-l-2 to prevent width-shift
// on active). Populated by plan 07.2-07 from the Wave-0 stub.
import { describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import AppSidebar from "../AppSidebar";
import { SidebarProvider } from "../../context/SidebarContext";

function renderSidebarAt(path: string = "/") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <SidebarProvider>
        <AppSidebar />
      </SidebarProvider>
    </MemoryRouter>,
  );
}

describe("AppSidebar — item 4 (Logout placement)", () => {
  it("renders a Logout button at the bottom of the sidebar", () => {
    renderSidebarAt("/dashboard");
    expect(
      screen.getByRole("button", { name: /log out/i }),
    ).toBeInTheDocument();
  });

  it("calls best-effort POST /api/admin/auth/logout, clears localStorage.jwt, and redirects to /login on click", () => {
    localStorage.setItem("jwt", "test-token");
    const fetchMock = vi
      .spyOn(global, "fetch")
      .mockResolvedValue(new Response(null, { status: 204 }));
    const originalLocation = window.location;
    Object.defineProperty(window, "location", {
      writable: true,
      configurable: true,
      value: { ...originalLocation, href: "" },
    });

    renderSidebarAt("/dashboard");
    fireEvent.click(screen.getByRole("button", { name: /log out/i }));

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/admin/auth/logout"),
      expect.objectContaining({ method: "POST" }),
    );
    expect(localStorage.getItem("jwt")).toBeNull();
    expect(window.location.href).toContain("/login");

    fetchMock.mockRestore();
    Object.defineProperty(window, "location", {
      writable: true,
      configurable: true,
      value: originalLocation,
    });
  });
});

describe("AppSidebar — item 5 (nav-row width stability)", () => {
  it("every nav row has baseline 'border-l-2 border-transparent' so width does not shift on active", () => {
    renderSidebarAt("/dashboard"); // /dashboard is active; the other 2 rows are NOT active
    const links = screen.getAllByRole("link");
    // Filter out the brand-mark link to /dashboard at the top; nav rows are 3 (Dashboard, Conversations, Agents).
    const navRows = links.filter(
      (a) => a.getAttribute("aria-label") !== "AgentKit dashboard",
    );
    for (const row of navRows) {
      expect(row.className).toMatch(/border-l-2/);
    }
    // At least one inactive row should have border-transparent.
    const inactiveRows = navRows.filter(
      (a) => !a.className.includes("border-blue-500"),
    );
    expect(inactiveRows.length).toBeGreaterThan(0);
    for (const row of inactiveRows) {
      expect(row.className).toMatch(/border-transparent/);
    }
  });

  it("active nav row swaps to border-blue-500 keeping the same border-l-2 width", () => {
    renderSidebarAt("/dashboard");
    const links = screen.getAllByRole("link");
    // Find the active link (Dashboard, since path = /dashboard).
    const dashboardLink = links.find(
      (a) =>
        a.getAttribute("href") === "/dashboard" &&
        a.getAttribute("aria-label") !== "AgentKit dashboard",
    );
    expect(dashboardLink).toBeDefined();
    expect(dashboardLink!.className).toMatch(/border-l-2/);
    expect(dashboardLink!.className).toMatch(/border-blue-500/);
    // CONTEXT-locked: must be border-l-2, not border-l-4
    expect(dashboardLink!.className).not.toMatch(/border-l-4/);
  });
});
