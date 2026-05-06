// FORK: edited (Phase 7 plan 07-07a; Phase 7.2 plan 07) — based on
// TailAdmin/free-react-tailwind-admin-dashboard@21dc917cb6cb22b5f1d12e5af57359a849d19aa8
// Edits vs upstream:
//   - replaced upstream Link-to-"/" + logo image set with inline brand mark
//     (lucide:Bot + "AgentKit" wordmark) per D-07
//   - replaced two-section nav (navItems + othersItems with submenus and
//     "pro" / "new" badges) with a single flat list of three NavLink rows:
//     Dashboard / Conversations / Agents (per D-34 + AFE-03)
//   - dropped <SidebarWidget> render (RESEARCH §2 line 651 marks it OPTIONAL;
//     v1 admin has no sidebar CTA card)
//   - dropped imports: ChevronDownIcon, HorizontaLDots, GridIcon, CalenderIcon
//     and other section icons; replaced with lucide-react LayoutDashboard,
//     MessagesSquare, Bot
//   - swapped useLocation-based active-state for react-router NavLink's
//     built-in `isActive` render prop (no manual location.pathname compare)
//   - Phase 7.2 (items 4, 5): moved the sign-out control from AppHeader's
//     bottom-right to this sidebar's bottom (mt-auto wrapper); pulled the
//     left border into the baseline class as a 2px transparent bar that
//     swaps to blue-500 on active, so a selected row no longer widens
//     compared to its neighbours (the prior styling applied a 4px border
//     only on the active row, shifting the layout).
import { useCallback } from "react";
import { NavLink } from "react-router";
import { Bot, LayoutDashboard, LogOut, MessagesSquare } from "lucide-react";
import { useSidebar } from "../context/SidebarContext";

type NavItem = {
  name: string;
  path: string;
  icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
};

const navItems: NavItem[] = [
  { name: "Dashboard", path: "/dashboard", icon: LayoutDashboard },
  { name: "Conversations", path: "/conversations", icon: MessagesSquare },
  { name: "Agents", path: "/agents", icon: Bot },
];

const AppSidebar: React.FC = () => {
  const { isExpanded, isMobileOpen, isHovered, setIsHovered } = useSidebar();

  const showLabels = isExpanded || isHovered || isMobileOpen;

  // D-43 best-effort logout (moved verbatim from AppHeader per Phase 7.2 item 4):
  // POST /api/admin/auth/logout for hygiene, do NOT await before clearing
  // local state. The backend has no denylist (Phase 3 D-09); the token will
  // naturally expire if the POST never lands.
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
    <aside
      className={`fixed mt-16 flex flex-col lg:mt-0 top-0 px-5 left-0 bg-white dark:bg-gray-900 dark:border-gray-800 text-gray-900 dark:text-gray-100 h-screen transition-all duration-300 ease-in-out z-50 border-r border-gray-200
        ${isExpanded || isMobileOpen ? "w-[290px]" : isHovered ? "w-[290px]" : "w-[90px]"}
        ${isMobileOpen ? "translate-x-0" : "-translate-x-full"}
        lg:translate-x-0`}
      onMouseEnter={() => !isExpanded && setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      <div
        className={`py-8 flex ${showLabels ? "justify-start" : "lg:justify-center"}`}
      >
        <NavLink
          to="/dashboard"
          className="flex items-center gap-2"
          aria-label="AgentKit dashboard"
        >
          <Bot className="size-7 text-brand-500" aria-hidden="true" />
          {showLabels && (
            <span className="text-lg font-semibold text-gray-900 dark:text-white">
              AgentKit
            </span>
          )}
        </NavLink>
      </div>
      <div className="flex flex-col overflow-y-auto duration-300 ease-linear no-scrollbar">
        <nav className="mb-6">
          <h2
            className={`mb-4 text-xs uppercase flex leading-[20px] text-gray-400 ${
              showLabels ? "justify-start" : "lg:justify-center"
            }`}
          >
            {showLabels ? "Menu" : <span aria-hidden="true">···</span>}
          </h2>
          <ul className="flex flex-col gap-2">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <li key={item.name}>
                  <NavLink
                    to={item.path}
                    className={({ isActive }) =>
                      `menu-item group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors border-l-2 ${
                        isActive
                          ? "bg-brand-50 text-brand-500 border-blue-500 dark:bg-brand-500/10"
                          : "text-gray-700 border-transparent [@media(hover:hover)]:hover:bg-gray-100 dark:text-gray-300 [@media(hover:hover)]:dark:hover:bg-gray-800"
                      } ${!showLabels ? "lg:justify-center" : "lg:justify-start"}`
                    }
                  >
                    <Icon
                      className="size-5 shrink-0"
                      aria-hidden={true}
                    />
                    {showLabels && (
                      <span className="menu-item-text">{item.name}</span>
                    )}
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </nav>
      </div>
      <div className="mt-auto pb-6">
        <button
          type="button"
          onClick={handleLogout}
          className="flex items-center gap-3 px-3 py-2 text-sm font-medium text-gray-700 dark:text-gray-300 [@media(hover:hover)]:hover:bg-gray-100 dark:[@media(hover:hover)]:hover:bg-gray-800 rounded-lg w-full"
        >
          <LogOut className="size-5 shrink-0" aria-hidden="true" />
          {showLabels && <span>Log out</span>}
        </button>
      </div>
    </aside>
  );
};

export default AppSidebar;
