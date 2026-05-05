// services/admin-frontend/src/context/__tests__/ThemeContext.test.tsx
//
// Behaviour tests for the ThemeContext that lifts the TailAdmin
// implementation verbatim (07-06 SUMMARY records the upstream SHA).
// Phase 7 plan 07-14 Task 2: AFE-05 BLOCKER fix — the dark-mode
// contract previously had only manual UAT proof; this file ships
// automated Vitest gates so the toggle behaviour is verified
// without a human eye-check.
//
// API verified at execute time (see ThemeContext.tsx):
//   useTheme() -> { theme: "light" | "dark", toggleTheme: () => void }
//   storage key = "theme"
//   initial theme = localStorage.getItem("theme") || "light"
//   on theme === "dark" -> documentElement.classList.add("dark")
//   on theme === "light" -> documentElement.classList.remove("dark")
//
// Tests assert the contract:
//   1. Default theme is light; <html> does NOT carry the `dark` class
//   2. toggleTheme() flips theme to dark; <html> gains `dark` class
//   3. toggleTheme() called twice flips back; `dark` class removed
//   4. Theme preference persists to localStorage under key "theme"

import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ThemeProvider, useTheme } from "../ThemeContext";

function ThemeProbe() {
  const { theme, toggleTheme } = useTheme();
  return (
    <div>
      <span data-testid="theme">{theme}</span>
      <button data-testid="toggle" onClick={toggleTheme}>
        Toggle
      </button>
    </div>
  );
}

beforeEach(() => {
  try {
    window.localStorage.clear();
  } catch {
    /* ignore */
  }
  document.documentElement.classList.remove("dark");
});

afterEach(() => {
  try {
    window.localStorage.clear();
  } catch {
    /* ignore */
  }
  document.documentElement.classList.remove("dark");
});

describe("ThemeContext", () => {
  it("default theme is light; documentElement does NOT have `dark` class", () => {
    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>,
    );
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(screen.getByTestId("theme").textContent).toBe("light");
  });

  it("toggleTheme() adds `dark` to documentElement.classList", async () => {
    const user = userEvent.setup();
    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>,
    );
    await user.click(screen.getByTestId("toggle"));
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(screen.getByTestId("theme").textContent).toBe("dark");
  });

  it("toggleTheme() removes `dark` on second call", async () => {
    const user = userEvent.setup();
    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>,
    );
    await user.click(screen.getByTestId("toggle"));
    await user.click(screen.getByTestId("toggle"));
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(screen.getByTestId("theme").textContent).toBe("light");
  });

  it("theme preference persists to localStorage under key 'theme'", async () => {
    const user = userEvent.setup();
    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>,
    );
    await user.click(screen.getByTestId("toggle"));
    expect(window.localStorage.getItem("theme")).toBe("dark");
  });
});
