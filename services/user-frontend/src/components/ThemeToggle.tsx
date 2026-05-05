import { Moon, Sun } from "lucide-react";
import type { ColorScheme } from "../hooks/useColorScheme";

type Props = {
  scheme: ColorScheme;
  onToggle: () => void;
};

/**
 * ThemeToggle — light/dark toggle button, sample-shape (07-RESEARCH §1 line 371-373:
 * "VERBATIM keep") simplified to use lucide-react icons (D-07 brand library).
 *
 * 44×44 hit target (`min-w-11 min-h-11`) per UI-SPEC §"Spacing Scale" exception
 * line 60 + §"Responsive contract" line 339.
 */
export default function ThemeToggle({ scheme, onToggle }: Props) {
  const isDark = scheme === "dark";
  return (
    <button
      type="button"
      onClick={onToggle}
      className="inline-flex items-center justify-center min-w-11 min-h-11 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 hover:bg-slate-50 dark:hover:bg-slate-700 transition-colors"
      aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
    >
      {isDark ? <Sun className="w-5 h-5" /> : <Moon className="w-5 h-5" />}
    </button>
  );
}
