// services/admin-frontend/src/App.tsx
//
// D-26 route table. React Router 7 imports come from the unified "react-router"
// package (the v6-era *-dom split is gone — RESEARCH §"State of the Art"
// line 2013). The plan's verify gate `! grep \x22react-router-dom\x22` enforces
// this; the literal package name is intentionally absent from this comment.
//
// Layout:
//   /login                         → SignIn page
//   /                              → Navigate to /dashboard (redirect)
//   /dashboard                     → Dashboard (07-09)
//   /conversations                 → ConversationsList (07-10)
//   /conversations/:id             → ConversationDetail (07-11/07-12)
//   /agents                        → AgentsList (07-13)
//   /agents/:key                   → AgentEdit (07-13)
//   *                              → 404 page
//
// Every protected route is wrapped in <ProtectedRoute><AppLayout /></ProtectedRoute>
// so the JWT presence/exp gate runs once before any page content renders.
//
// Plan 07-13 migrated from <BrowserRouter> + <Routes> to createBrowserRouter +
// RouterProvider so useBlocker (D-19 nav-away guard) works at runtime.
// Legacy router does not provide DataRouterContext; useBlocker would throw.
import { createBrowserRouter, RouterProvider, Outlet, Navigate } from "react-router";
import AppLayout from "./layout/AppLayout";
// ScrollToTop is a NAMED export (TailAdmin upstream verbatim — see 07-07a
// FORK: VERBATIM header in src/components/common/ScrollToTop.tsx). The plan
// sketch's default-import shape would break the build; named-import matches
// the verbatim file we must not edit (Pitfall E).
import { ScrollToTop } from "./components/common/ScrollToTop";
import ProtectedRoute from "./components/auth/ProtectedRoute";
import SignIn from "./pages/AuthPages/SignIn";
import Dashboard from "./pages/Dashboard/Home";
import ConversationsList from "./pages/Conversations/List";
import ConversationDetail from "./pages/Conversations/Detail";
import AgentsList from "./pages/Agents/List";
import AgentEdit from "./pages/Agents/Edit";
import NotFound from "./pages/OtherPage/NotFound";

// Root layout that mounts ScrollToTop once, then renders the matched
// child route via <Outlet />. Equivalent to the prior render-tree where
// ScrollToTop sat as a sibling to <Routes>.
function RootLayout() {
  return (
    <>
      <ScrollToTop />
      <Outlet />
    </>
  );
}

const router = createBrowserRouter([
  {
    element: <RootLayout />,
    children: [
      { path: "/login", element: <SignIn /> },
      {
        element: (
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        ),
        children: [
          { path: "/", element: <Navigate to="/dashboard" replace /> },
          { path: "/dashboard", element: <Dashboard /> },
          { path: "/conversations", element: <ConversationsList /> },
          { path: "/conversations/:id", element: <ConversationDetail /> },
          { path: "/agents", element: <AgentsList /> },
          { path: "/agents/:key", element: <AgentEdit /> },
        ],
      },
      { path: "*", element: <NotFound /> },
    ],
  },
]);

export default function App() {
  return <RouterProvider router={router} />;
}
