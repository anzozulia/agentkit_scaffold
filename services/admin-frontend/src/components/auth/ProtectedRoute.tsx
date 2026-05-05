// services/admin-frontend/src/components/auth/ProtectedRoute.tsx
//
// D-26 nested-route guard: every protected route is wrapped in
//   <ProtectedRoute><AppLayout /></ProtectedRoute>.
//
// JWT presence + local exp check is DEFENSE-IN-DEPTH ONLY (RESEARCH §"Security
// Domain" line 2174). The backend is the auth authority — every protected REST
// call goes through apiClient → backend signature-verifies (Phase 3 D-09 +
// 03-11 hardening). The local check just prevents a forged token with a
// future exp from rendering an empty admin shell while the API 401 catches
// up. decodeJwt() does no signature verification by design.
import { Navigate, useLocation } from "react-router";
import type { ReactNode } from "react";
import { decodeJwt } from "../../lib/jwt";

export default function ProtectedRoute({ children }: { children: ReactNode }) {
  const location = useLocation();
  const jwt = localStorage.getItem("jwt");
  if (!jwt) {
    return (
      <Navigate
        to={`/login?redirect=${encodeURIComponent(location.pathname)}`}
        replace
      />
    );
  }
  // Defense-in-depth: check exp claim locally to redirect proactively.
  // Server is authoritative (Phase 3 D-09); this avoids briefly rendering
  // a protected shell only to be kicked out by the next API 401.
  const payload = decodeJwt(jwt);
  if (payload && payload.exp && payload.exp * 1000 < Date.now()) {
    localStorage.removeItem("jwt");
    return (
      <Navigate
        to={`/login?redirect=${encodeURIComponent(location.pathname)}`}
        replace
      />
    );
  }
  return <>{children}</>;
}
