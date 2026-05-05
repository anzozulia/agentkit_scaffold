// FORK: edited (Phase 7 plan 07-07a) — based on TailAdmin/free-react-tailwind-admin-dashboard@21dc917cb6cb22b5f1d12e5af57359a849d19aa8
// Edits vs upstream:
//   - dropped the upstream alerts/inbox dropdown (not part of v1 admin scope)
//   - dropped header Search form + Cmd-K keyboard handler
//     (RESEARCH §2 line 779: minimize to ThemeToggle + UserDropdown)
//   - dropped UserDropdown component import; inlined dark-mode toggle +
//     admin email + logout button per D-34 (topbar contents) + D-43
//     (best-effort logout)
//   - replaced upstream <Link to="/"> wrapping logo image set with
//     <Link to="/dashboard"> wrapping lucide:Bot + "AgentKit" wordmark
//     per D-07 (byte-identical wordmark across both FEs)
import { useCallback, useState } from "react";
import { Link } from "react-router";
import { Bot, LogOut, Moon, Sun } from "lucide-react";
import { useSidebar } from "../context/SidebarContext";
import { useTheme } from "../context/ThemeContext";
import { decodeJwt } from "../lib/jwt";

const AppHeader: React.FC = () => {
  const [isApplicationMenuOpen, setApplicationMenuOpen] = useState(false);

  const { isMobileOpen, toggleSidebar, toggleMobileSidebar } = useSidebar();
  const { theme, toggleTheme } = useTheme();

  const handleToggle = () => {
    if (window.innerWidth >= 1024) {
      toggleSidebar();
    } else {
      toggleMobileSidebar();
    }
  };

  const toggleApplicationMenu = () => {
    setApplicationMenuOpen(!isApplicationMenuOpen);
  };

  // Admin email: decode JWT payload `sub` (set server-side per Phase 3 D-09).
  // The decoder catches all errors and returns null; rendered as plain text
  // (NOT dangerouslySetInnerHTML) so a tampered token can't yield XSS.
  // Fallback "—" preserves layout when no JWT is present (e.g., test renders).
  const jwt = typeof window !== "undefined" ? localStorage.getItem("jwt") : null;
  const adminEmail = (jwt && decodeJwt(jwt)?.sub) || "—";

  // D-43 best-effort logout: POST /api/admin/auth/logout for hygiene, do NOT
  // await before clearing local state. The backend has no denylist (Phase 3
  // D-09); the token will naturally expire if the POST never lands.
  const handleLogout = useCallback(() => {
    const currentJwt = localStorage.getItem("jwt");
    if (currentJwt) {
      void fetch(`${import.meta.env.VITE_BACKEND_URL}/api/admin/auth/logout`, {
        method: "POST",
        headers: { Authorization: `Bearer ${currentJwt}` },
      }).catch(() => {
        /* ignore — best-effort */
      });
    }
    localStorage.removeItem("jwt");
    window.location.href = "/login";
  }, []);

  return (
    <header className="sticky top-0 flex w-full bg-white border-gray-200 z-99999 dark:border-gray-800 dark:bg-gray-900 lg:border-b">
      <div className="flex flex-col items-center justify-between grow lg:flex-row lg:px-6">
        <div className="flex items-center justify-between w-full gap-2 px-3 py-3 border-b border-gray-200 dark:border-gray-800 sm:gap-4 lg:justify-normal lg:border-b-0 lg:px-0 lg:py-4">
          <button
            className="items-center justify-center w-10 h-10 text-gray-500 border-gray-200 rounded-lg z-99999 dark:border-gray-800 lg:flex dark:text-gray-400 lg:h-11 lg:w-11 lg:border"
            onClick={handleToggle}
            aria-label="Toggle Sidebar"
          >
            {isMobileOpen ? (
              <svg
                width="24"
                height="24"
                viewBox="0 0 24 24"
                fill="none"
                xmlns="http://www.w3.org/2000/svg"
              >
                <path
                  fillRule="evenodd"
                  clipRule="evenodd"
                  d="M6.21967 7.28131C5.92678 6.98841 5.92678 6.51354 6.21967 6.22065C6.51256 5.92775 6.98744 5.92775 7.28033 6.22065L11.999 10.9393L16.7176 6.22078C17.0105 5.92789 17.4854 5.92788 17.7782 6.22078C18.0711 6.51367 18.0711 6.98855 17.7782 7.28144L13.0597 12L17.7782 16.7186C18.0711 17.0115 18.0711 17.4863 17.7782 17.7792C17.4854 18.0721 17.0105 18.0721 16.7176 17.7792L11.999 13.0607L7.28033 17.7794C6.98744 18.0722 6.51256 18.0722 6.21967 17.7794C5.92678 17.4865 5.92678 17.0116 6.21967 16.7187L10.9384 12L6.21967 7.28131Z"
                  fill="currentColor"
                />
              </svg>
            ) : (
              <svg
                width="16"
                height="12"
                viewBox="0 0 16 12"
                fill="none"
                xmlns="http://www.w3.org/2000/svg"
              >
                <path
                  fillRule="evenodd"
                  clipRule="evenodd"
                  d="M0.583252 1C0.583252 0.585788 0.919038 0.25 1.33325 0.25H14.6666C15.0808 0.25 15.4166 0.585786 15.4166 1C15.4166 1.41421 15.0808 1.75 14.6666 1.75L1.33325 1.75C0.919038 1.75 0.583252 1.41422 0.583252 1ZM0.583252 11C0.583252 10.5858 0.919038 10.25 1.33325 10.25L14.6666 10.25C15.0808 10.25 15.4166 10.5858 15.4166 11C15.4166 11.4142 15.0808 11.75 14.6666 11.75L1.33325 11.75C0.919038 11.75 0.583252 11.4142 0.583252 11ZM1.33325 5.25C0.919038 5.25 0.583252 5.58579 0.583252 6C0.583252 6.41421 0.919038 6.75 1.33325 6.75L7.99992 6.75C8.41413 6.75 8.74992 6.41421 8.74992 6C8.74992 5.58579 8.41413 5.25 7.99992 5.25L1.33325 5.25Z"
                  fill="currentColor"
                />
              </svg>
            )}
          </button>

          <Link
            to="/dashboard"
            className="flex items-center gap-2 lg:hidden"
            aria-label="AgentKit dashboard"
          >
            <Bot className="size-7 text-brand-500" aria-hidden="true" />
            <span className="text-base font-semibold text-gray-900 dark:text-white">
              AgentKit
            </span>
          </Link>

          <button
            onClick={toggleApplicationMenu}
            aria-label="Open application menu"
            className="flex items-center justify-center w-10 h-10 text-gray-700 rounded-lg z-99999 [@media(hover:hover)]:hover:bg-gray-100 dark:text-gray-400 [@media(hover:hover)]:dark:hover:bg-gray-800 lg:hidden"
          >
            <svg
              width="24"
              height="24"
              viewBox="0 0 24 24"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <path
                fillRule="evenodd"
                clipRule="evenodd"
                d="M5.99902 10.4951C6.82745 10.4951 7.49902 11.1667 7.49902 11.9951V12.0051C7.49902 12.8335 6.82745 13.5051 5.99902 13.5051C5.1706 13.5051 4.49902 12.8335 4.49902 12.0051V11.9951C4.49902 11.1667 5.1706 10.4951 5.99902 10.4951ZM17.999 10.4951C18.8275 10.4951 19.499 11.1667 19.499 11.9951V12.0051C19.499 12.8335 18.8275 13.5051 17.999 13.5051C17.1706 13.5051 16.499 12.8335 16.499 12.0051V11.9951C16.499 11.1667 17.1706 10.4951 17.999 10.4951ZM13.499 11.9951C13.499 11.1667 12.8275 10.4951 11.999 10.4951C11.1706 10.4951 10.499 11.1667 10.499 11.9951V12.0051C10.499 12.8335 11.1706 13.5051 11.999 13.5051C12.8275 13.5051 13.499 12.8335 13.499 12.0051V11.9951Z"
                fill="currentColor"
              />
            </svg>
          </button>
        </div>
        <div
          className={`${
            isApplicationMenuOpen ? "flex" : "hidden"
          } items-center justify-between w-full gap-4 px-5 py-4 lg:flex shadow-theme-md lg:justify-end lg:px-0 lg:shadow-none`}
        >
          <div className="flex items-center gap-3">
            {/* Dark-mode toggle (D-06; AFE-05 markup) */}
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={
                theme === "dark"
                  ? "Switch to light mode"
                  : "Switch to dark mode"
              }
              className="flex items-center justify-center w-11 h-11 text-gray-500 transition-colors bg-white border border-gray-200 rounded-full [@media(hover:hover)]:hover:bg-gray-100 dark:border-gray-800 dark:bg-gray-900 dark:text-gray-400 [@media(hover:hover)]:dark:hover:bg-gray-800"
            >
              {theme === "dark" ? (
                <Sun className="size-5" aria-hidden="true" />
              ) : (
                <Moon className="size-5" aria-hidden="true" />
              )}
            </button>

            {/* Admin email (rendered as text — no dangerouslySetInnerHTML; T-07-07a-02 mitigation) */}
            <span
              className="hidden text-sm font-medium text-gray-700 sm:inline dark:text-gray-300"
              data-testid="admin-email"
            >
              {adminEmail}
            </span>

            {/* Log out button (sentence-case label per UI-SPEC §"Primary CTAs") */}
            <button
              type="button"
              onClick={handleLogout}
              className="flex items-center gap-2 px-4 h-11 text-sm font-medium text-gray-700 transition-colors bg-white border border-gray-200 rounded-lg [@media(hover:hover)]:hover:bg-gray-100 dark:border-gray-800 dark:bg-gray-900 dark:text-gray-300 [@media(hover:hover)]:dark:hover:bg-gray-800"
            >
              <LogOut className="size-4" aria-hidden="true" />
              <span>Log out</span>
            </button>
          </div>
        </div>
      </div>
    </header>
  );
};

export default AppHeader;
