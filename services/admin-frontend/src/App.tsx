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
//   /dashboard                     → Dashboard (07-10 fills)
//   /conversations                 → ConversationsList (07-11 fills)
//   /conversations/:id             → ConversationDetail (07-12/07-13 fill)
//   /agents                        → AgentsList (07-14 fills)
//   /agents/:key                   → AgentEdit (07-14 fills)
//   *                              → 404 page
//
// Every protected route is wrapped in <ProtectedRoute><AppLayout /></ProtectedRoute>
// so the JWT presence/exp gate runs once before any page content renders.
import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
} from "react-router";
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

export default function App() {
  return (
    <Router>
      <ScrollToTop />
      <Routes>
        <Route path="/login" element={<SignIn />} />
        <Route
          element={
            <ProtectedRoute>
              <AppLayout />
            </ProtectedRoute>
          }
        >
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/conversations" element={<ConversationsList />} />
          <Route path="/conversations/:id" element={<ConversationDetail />} />
          <Route path="/agents" element={<AgentsList />} />
          <Route path="/agents/:key" element={<AgentEdit />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Router>
  );
}
