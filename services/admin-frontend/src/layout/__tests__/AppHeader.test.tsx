// FILE PURPOSE: Items 3 (no UUID chip; admin email is the JWT email claim,
// not sub) + 4 (Logout button moves to AppSidebar). Populated by plan 07.2-07
// from the Wave-0 stub.
import { describe, expect, it, beforeEach, afterEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import AppHeader from "../AppHeader";
import { ThemeProvider } from "../../context/ThemeContext";
import { SidebarProvider } from "../../context/SidebarContext";

// Synthetic JWT helper — same shape as src/lib/__tests__/jwt.test.ts makeToken.
function makeToken(payload: Record<string, unknown>): string {
  const enc = (s: string) =>
    btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${enc('{"alg":"HS256","typ":"JWT"}')}.${enc(JSON.stringify(payload))}.sig`;
}

function renderHeader() {
  return render(
    <MemoryRouter>
      <SidebarProvider>
        <ThemeProvider>
          <AppHeader />
        </ThemeProvider>
      </SidebarProvider>
    </MemoryRouter>,
  );
}

describe("AppHeader — item 3 (UUID chip removal)", () => {
  beforeEach(() => {
    const token = makeToken({
      sub: "550e8400-e29b-41d4-a716-446655440000",
      email: "admin@example.com",
      exp: 9999999999,
    });
    localStorage.setItem("jwt", token);
  });
  afterEach(() => {
    localStorage.removeItem("jwt");
  });

  it("renders admin email from JWT 'email' claim, not 'sub' UUID", () => {
    renderHeader();
    expect(screen.getByTestId("admin-email").textContent).toBe(
      "admin@example.com",
    );
  });

  it("does NOT render any UUID-shaped string in the header", () => {
    const { container } = renderHeader();
    const uuidRegex = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;
    expect(container.textContent ?? "").not.toMatch(uuidRegex);
  });
});

describe("AppHeader — item 4 (Logout removal from header)", () => {
  it("does NOT render a Logout button in the header", () => {
    renderHeader();
    expect(screen.queryByRole("button", { name: /log out/i })).toBeNull();
  });
});
