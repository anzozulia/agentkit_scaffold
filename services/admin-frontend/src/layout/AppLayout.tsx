// FORK: edited (Phase 7.2 item 1) — based on TailAdmin/free-react-tailwind-admin-dashboard@21dc917cb6cb22b5f1d12e5af57359a849d19aa8
// Edits vs upstream:
//   - tightened layout shell padding from `p-4 ... md:p-6` to `p-3 ... md:p-4`
//     (Phase 7.2 D-locked "drop one Tailwind step" — admin densification per item 1)
import { SidebarProvider, useSidebar } from "../context/SidebarContext";
import { Outlet } from "react-router";
import AppHeader from "./AppHeader";
import Backdrop from "./Backdrop";
import AppSidebar from "./AppSidebar";

const LayoutContent: React.FC = () => {
  const { isExpanded, isHovered, isMobileOpen } = useSidebar();

  return (
    <div className="min-h-screen xl:flex">
      <div>
        <AppSidebar />
        <Backdrop />
      </div>
      <div
        className={`flex-1 transition-all duration-300 ease-in-out ${
          isExpanded || isHovered ? "lg:ml-[290px]" : "lg:ml-[90px]"
        } ${isMobileOpen ? "ml-0" : ""}`}
      >
        <AppHeader />
        <div className="p-3 mx-auto max-w-(--breakpoint-2xl) md:p-4">
          <Outlet />
        </div>
      </div>
    </div>
  );
};

const AppLayout: React.FC = () => {
  return (
    <SidebarProvider>
      <LayoutContent />
    </SidebarProvider>
  );
};

export default AppLayout;
