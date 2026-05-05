import { describe, expect, it, beforeEach, afterEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Routes, Route } from "react-router";
import ProtectedRoute from "../ProtectedRoute";

// Build a 3-part JWT (header.payload.sig) with the given exp claim. Signature
// is a non-base64-meaningful placeholder; ProtectedRoute does NOT verify it
// (server is the auth authority — Phase 3 D-09).
function makeJwt(exp: number): string {
  const enc = (s: string) =>
    btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${enc('{"alg":"HS256","typ":"JWT"}')}.${enc(
    JSON.stringify({ sub: "admin-1", exp }),
  )}.sig`;
}

beforeEach(() => {
  try {
    window.localStorage.clear();
  } catch {
    /* ignore */
  }
});

afterEach(() => {
  try {
    window.localStorage.clear();
  } catch {
    /* ignore */
  }
});

describe("ProtectedRoute", () => {
  it("redirects to /login?redirect=<path> when no JWT", () => {
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <Routes>
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <div data-testid="dash">dash</div>
              </ProtectedRoute>
            }
          />
          <Route path="/login" element={<div data-testid="login">login</div>} />
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.getByTestId("login")).toBeInTheDocument();
    expect(screen.queryByTestId("dash")).not.toBeInTheDocument();
  });

  it("redirects when JWT exp is in the past", () => {
    localStorage.setItem(
      "jwt",
      makeJwt(Math.floor(Date.now() / 1000) - 3600),
    );
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <Routes>
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <div data-testid="dash">dash</div>
              </ProtectedRoute>
            }
          />
          <Route path="/login" element={<div data-testid="login">login</div>} />
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.getByTestId("login")).toBeInTheDocument();
    // Defense-in-depth: expired token cleared from storage on redirect.
    expect(localStorage.getItem("jwt")).toBeNull();
  });

  it("renders children when JWT is valid (future exp)", () => {
    localStorage.setItem(
      "jwt",
      makeJwt(Math.floor(Date.now() / 1000) + 3600),
    );
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <Routes>
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <div data-testid="dash">dash</div>
              </ProtectedRoute>
            }
          />
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.getByTestId("dash")).toBeInTheDocument();
  });
});
