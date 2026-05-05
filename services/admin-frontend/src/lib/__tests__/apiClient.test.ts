import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { apiFetch } from "../apiClient";

const ORIGINAL_LOCATION = window.location;

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
  try {
    window.localStorage.clear();
  } catch {
    /* ignore */
  }
  // Replace window.location with a writable stub so we can assert href changes.
  Object.defineProperty(window, "location", {
    configurable: true,
    writable: true,
    value: { pathname: "/dashboard", href: "http://localhost:5174/dashboard" },
  });
  vi.stubEnv("VITE_BACKEND_URL", "http://localhost:8000");
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  Object.defineProperty(window, "location", {
    configurable: true,
    value: ORIGINAL_LOCATION,
  });
});

describe("apiFetch", () => {
  it("attaches Authorization: Bearer when JWT is in localStorage", async () => {
    localStorage.setItem("jwt", "abc.def.ghi");
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
    });
    await apiFetch("/api/admin/foo");
    const init = (fetch as ReturnType<typeof vi.fn>).mock.calls[0][1];
    expect(init.headers).toMatchObject({ Authorization: "Bearer abc.def.ghi" });
  });

  it("does NOT attach Authorization when JWT is absent", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
    });
    await apiFetch("/api/admin/foo");
    const init = (fetch as ReturnType<typeof vi.fn>).mock.calls[0][1];
    expect(
      (init.headers as Record<string, string>).Authorization,
    ).toBeUndefined();
  });

  it("clears JWT and navigates to /login?redirect=<path> on 401", async () => {
    localStorage.setItem("jwt", "x");
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 401,
    });
    await apiFetch("/api/admin/me");
    expect(localStorage.getItem("jwt")).toBeNull();
    expect(window.location.href).toBe("/login?redirect=%2Fdashboard");
  });

  it("does NOT clear JWT on non-401 errors", async () => {
    localStorage.setItem("jwt", "y");
    (fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 500,
    });
    await apiFetch("/api/admin/foo");
    expect(localStorage.getItem("jwt")).toBe("y");
  });
});
