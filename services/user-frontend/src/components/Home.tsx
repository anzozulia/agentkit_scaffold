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
 */
export default function Home({ scheme, onToggleTheme, onSessionExpired }: Props) {
  return (
    <div className="flex flex-col h-screen bg-slate-100 dark:bg-slate-950">
      <header className="flex items-center justify-between px-6 py-3 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <BrandMark />
        <ThemeToggle scheme={scheme} onToggle={onToggleTheme} />
      </header>
      <main className="flex-1 min-h-0">
        <ChatKitPanel scheme={scheme} onSessionExpired={onSessionExpired} />
      </main>
    </div>
  );
}
