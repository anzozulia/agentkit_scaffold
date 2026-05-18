import { useState } from "react";
import BrandMark from "./BrandMark";
import ChatKitPanel from "./ChatKitPanel";
import ThemeToggle from "./ThemeToggle";
import type { ColorScheme } from "../hooks/useColorScheme";

type Props = {
  scheme: ColorScheme;
  onToggleTheme: () => void;
  onSessionExpired: () => void;
};

/**
 * Home — chat surface (rewrite of `customer-support/frontend/src/components/Home.tsx`
 * per 07-RESEARCH §1 line 375 disposition table). Drops `<CustomerContextPanel>`;
 * renders the BrandMark + ThemeToggle in a small header and ChatKitPanel in main.
 *
 * D-13 enforcement: header shows ONLY BrandMark + ThemeToggle. NO agent name,
 * NO conversation_id, NO handoff banner.
 *
 * Phase 8 POL-03: a `data-testid="chatkit-panel-loading"` skeleton renders until
 * <ChatKitPanel> signals readiness via the optional `onReady` prop; the
 * `data-testid="chatkit-panel-ready"` wrapper carries the live panel after that.
 * Playwright TEST-04 waits on chatkit-panel-ready before driving the chat.
 */
export default function Home({ scheme, onToggleTheme, onSessionExpired }: Props) {
  const [isChatKitReady, setIsChatKitReady] = useState(false);

  return (
    <div className="flex flex-col h-screen bg-slate-100 dark:bg-slate-950">
      <header className="flex items-center justify-between px-6 py-3 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <BrandMark />
        <ThemeToggle scheme={scheme} onToggle={onToggleTheme} />
      </header>
      <main className="flex-1 min-h-0 relative">
        {!isChatKitReady && (
          <div
            data-testid="chatkit-panel-loading"
            role="status"
            aria-live="polite"
            aria-label="Loading chat panel"
            className="absolute inset-0 flex items-center justify-center bg-slate-100 dark:bg-slate-950"
          >
            <div className="flex flex-col items-center gap-3">
              <span
                aria-hidden
                className="inline-block h-8 w-8 rounded-full border-2 border-slate-400 border-t-transparent animate-spin"
              />
              <span className="text-sm text-slate-500 dark:text-slate-400">
                Loading chat…
              </span>
            </div>
          </div>
        )}
        <div
          data-testid="chatkit-panel-ready"
          className={
            isChatKitReady
              ? "h-full w-full"
              : "h-full w-full invisible pointer-events-none"
          }
        >
          <ChatKitPanel
            scheme={scheme}
            onSessionExpired={onSessionExpired}
            onReady={() => setIsChatKitReady(true)}
          />
        </div>
      </main>
    </div>
  );
}
