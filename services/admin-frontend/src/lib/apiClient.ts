// services/admin-frontend/src/lib/apiClient.ts
//
// Convention: every admin-FE REST call goes through apiFetch.
// The ONE exception is the SignInForm's pre-auth POST (07-07) — there is
// no JWT yet to send, and a 401 from a wrong password should render
// inline (not redirect to /login from /login).
//
// RESEARCH §"Phase 7 security checklist" item 4: lint-enforce that no raw
// `fetch(` appears outside this file and `SignInForm.tsx`. Phase 8 polish
// may add a dedicated ESLint rule; for v1 grep audits in CI / pre-commit
// are sufficient.

export async function apiFetch(
  path: string,
  init?: RequestInit,
): Promise<Response> {
  const jwt = localStorage.getItem("jwt");
  const baseUrl = import.meta.env.VITE_BACKEND_URL;
  const res = await fetch(`${baseUrl}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(jwt ? { Authorization: `Bearer ${jwt}` } : {}),
      ...init?.headers,
    },
  });
  if (res.status === 401) {
    localStorage.removeItem("jwt");
    // Use the existing pathname as the redirect target; encodeURIComponent
    // prevents double-decode tampering when the backend mounts the FE
    // under a sub-path. The render side (07-07 SignInForm) sanitizes the
    // value before navigate() — pathname-only never carries an off-origin
    // host, but the SignInForm gate is defense-in-depth (RESEARCH §"Security
    // Domain" line 2197).
    const redirect = encodeURIComponent(window.location.pathname || "/");
    window.location.href = `/login?redirect=${redirect}`;
  }
  return res;
}
