import { useEffect, useState } from "react";

export type ColorScheme = "light" | "dark";

const STORAGE_KEY = "colorScheme";

function readInitial(): ColorScheme {
  if (typeof window === "undefined") return "light";
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored === "dark" ? "dark" : "light";
  } catch {
    return "light";
  }
}

/**
 * useColorScheme — verbatim shape from the customer-support sample (07-RESEARCH §1
 * line 372: "VERBATIM keep — theme persistence (D-06)"). Persists to localStorage
 * key "colorScheme"; toggles the `dark` class on `<html>`.
 *
 * D-06: light + dark with toggle, default light.
 */
export function useColorScheme() {
  const [scheme, setScheme] = useState<ColorScheme>(readInitial);

  useEffect(() => {
    const root = document.documentElement;
    if (scheme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    try {
      window.localStorage.setItem(STORAGE_KEY, scheme);
    } catch {
      /* ignore quota / disabled storage */
    }
  }, [scheme]);

  const toggle = () => setScheme((s) => (s === "dark" ? "light" : "dark"));

  return { scheme, setScheme, toggle };
}
