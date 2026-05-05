import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Routes, Route } from "react-router";
import SignInForm from "../SignInForm";

function renderForm(initialEntry = "/login") {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/login" element={<SignInForm />} />
        <Route
          path="/dashboard"
          element={<div data-testid="route-dashboard">dashboard</div>}
        />
        <Route
          path="/conversations"
          element={<div data-testid="route-conversations">conversations</div>}
        />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
  vi.stubEnv("VITE_BACKEND_URL", "http://localhost:8000");
  try {
    window.localStorage.clear();
  } catch {
    /* ignore */
  }
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  try {
    window.localStorage.clear();
  } catch {
    /* ignore */
  }
});

describe("SignInForm", () => {
  it("rejects empty email with inline 'Enter a valid email' error", async () => {
    const user = userEvent.setup();
    renderForm();
    await user.type(screen.getByLabelText(/Password/i), "secret");
    await user.click(screen.getByRole("button", { name: /Sign in/i }));
    expect(await screen.findByText("Enter a valid email")).toBeInTheDocument();
    expect(global.fetch).not.toHaveBeenCalled();
  });

  it("rejects empty password with inline 'Password required' error", async () => {
    const user = userEvent.setup();
    renderForm();
    await user.type(screen.getByLabelText(/Email/i), "admin@example.com");
    await user.click(screen.getByRole("button", { name: /Sign in/i }));
    expect(await screen.findByText("Password required")).toBeInTheDocument();
    expect(global.fetch).not.toHaveBeenCalled();
  });

  it("renders 'Wrong email or password.' inline on 401", async () => {
    const user = userEvent.setup();
    (global.fetch as ReturnType<typeof vi.fn>).mockResolvedValue(
      new Response(null, { status: 401 }),
    );
    renderForm();
    await user.type(screen.getByLabelText(/Email/i), "admin@example.com");
    await user.type(screen.getByLabelText(/Password/i), "wrong");
    await user.click(screen.getByRole("button", { name: /Sign in/i }));
    expect(
      await screen.findByText("Wrong email or password."),
    ).toBeInTheDocument();
    expect(localStorage.getItem("jwt")).toBeNull();
  });

  it("renders network/5xx error copy on fetch reject", async () => {
    const user = userEvent.setup();
    (global.fetch as ReturnType<typeof vi.fn>).mockRejectedValue(
      new Error("network down"),
    );
    renderForm();
    await user.type(screen.getByLabelText(/Email/i), "admin@example.com");
    await user.type(screen.getByLabelText(/Password/i), "secret");
    await user.click(screen.getByRole("button", { name: /Sign in/i }));
    expect(
      await screen.findByText(
        "We couldn't reach the server. Check your connection and try again.",
      ),
    ).toBeInTheDocument();
    expect(localStorage.getItem("jwt")).toBeNull();
  });

  it("stores JWT on 200 and navigates to ?redirect= path", async () => {
    const user = userEvent.setup();
    (global.fetch as ReturnType<typeof vi.fn>).mockResolvedValue(
      new Response(
        JSON.stringify({ access_token: "fake.jwt.token", expires_at: 0 }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    renderForm("/login?redirect=/conversations");
    await user.type(screen.getByLabelText(/Email/i), "admin@example.com");
    await user.type(screen.getByLabelText(/Password/i), "secret");
    await user.click(screen.getByRole("button", { name: /Sign in/i }));
    await waitFor(() => {
      expect(screen.getByTestId("route-conversations")).toBeInTheDocument();
    });
    expect(localStorage.getItem("jwt")).toBe("fake.jwt.token");
  });

  it("sanitizes ?redirect=//evil.com to /dashboard (open-redirect mitigation)", async () => {
    const user = userEvent.setup();
    (global.fetch as ReturnType<typeof vi.fn>).mockResolvedValue(
      new Response(
        JSON.stringify({ access_token: "fake.jwt.token", expires_at: 0 }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    renderForm("/login?redirect=//evil.com");
    await user.type(screen.getByLabelText(/Email/i), "admin@example.com");
    await user.type(screen.getByLabelText(/Password/i), "secret");
    await user.click(screen.getByRole("button", { name: /Sign in/i }));
    await waitFor(() => {
      expect(screen.getByTestId("route-dashboard")).toBeInTheDocument();
    });
    // Defense: must NOT have navigated to the malicious target.
    expect(screen.queryByTestId("route-conversations")).not.toBeInTheDocument();
  });

  it("sanitizes ?redirect=javascript:alert(1) to /dashboard", async () => {
    const user = userEvent.setup();
    (global.fetch as ReturnType<typeof vi.fn>).mockResolvedValue(
      new Response(
        JSON.stringify({ access_token: "fake.jwt.token", expires_at: 0 }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    renderForm("/login?redirect=javascript:alert(1)");
    await user.type(screen.getByLabelText(/Email/i), "admin@example.com");
    await user.type(screen.getByLabelText(/Password/i), "secret");
    await user.click(screen.getByRole("button", { name: /Sign in/i }));
    await waitFor(() => {
      expect(screen.getByTestId("route-dashboard")).toBeInTheDocument();
    });
  });

  it("renders 'Session expired' callout when ?redirect is present (BEFORE submit)", () => {
    renderForm("/login?redirect=/dashboard");
    expect(
      screen.getByText("Session expired — please sign in."),
    ).toBeInTheDocument();
  });
});
