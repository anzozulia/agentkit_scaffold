// FORK: edited (Phase 7 plan 07-07a) — based on TailAdmin/free-react-tailwind-admin-dashboard@21dc917cb6cb22b5f1d12e5af57359a849d19aa8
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
import { NavLink } from "react-router";
import { Bot, LayoutDashboard, MessagesSquare } from "lucide-react";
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

  return (
    <aside
      className={`fixed mt-16 flex flex-col lg:mt-0 top-0 px-5 left-0 bg-white dark:bg-gray-900 dark:border-gray-800 text-gray-900 h-screen transition-all duration-300 ease-in-out z-50 border-r border-gray-200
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
                      `menu-item group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                        isActive
                          ? "bg-brand-50 text-brand-500 border-l-4 border-brand-500 dark:bg-brand-500/10"
                          : "text-gray-700 [@media(hover:hover)]:hover:bg-gray-100 dark:text-gray-300 [@media(hover:hover)]:dark:hover:bg-gray-800"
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
    </aside>
  );
};

export default AppSidebar;
