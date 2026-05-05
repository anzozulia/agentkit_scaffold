---
phase: 07-frontends-user-chat-admin-panel
plan: 07b
type: execute
wave: 8
depends_on: [07a]
files_modified:
  - services/admin-frontend/src/App.tsx
  - services/admin-frontend/src/main.tsx
  - services/admin-frontend/src/components/auth/SignInForm.tsx
  - services/admin-frontend/src/components/auth/ProtectedRoute.tsx
  - services/admin-frontend/src/components/auth/__tests__/SignInForm.test.tsx
  - services/admin-frontend/src/components/auth/__tests__/ProtectedRoute.test.tsx
autonomous: true
requirements: [AFE-02, AFE-06]
notes: |
  Split half (b) of original plan 07-07 — created during revision-iteration-1
  to address scope-sanity warning #6. Auth shell + route table on top of the
  layout shipped in 07-07a. React Router 7 `BrowserRouter` per D-26;
  ProtectedRoute reads JWT from localStorage and decodes exp claim; SignInForm
  with react-hook-form + zod (D-33, D-36); sanitized `?redirect=&lt;path&gt;`
  (open-redirect mitigation — RESEARCH §Security Domain line 2197).

  ReactQueryDevtools is wired in `main.tsx` GUARDED by `import.meta.env.DEV`
  (warning #9 fix from revision-iteration-1: CLAUDE.md `.env`-only config rule
  spirit — Vite's `import.meta.env.DEV` is the build-time equivalent for FE
  config gating). Logout flow per D-43 lives in 07-07a's AppHeader.tsx.
must_haves:
  truths:
    - "Visiting `/` redirects to `/login` when no JWT (AFE-06)"
    - "Login with valid creds stores JWT, navigates to `/dashboard` (AFE-02)"
    - "Login with `?redirect=/conversations` navigates there on success (AFE-06)"
    - "Login with `?redirect=//evil.com` is sanitized to `/dashboard` (open-redirect mitigation)"
    - "ProtectedRoute redirects to `/login?redirect=&lt;path&gt;` when JWT absent or expired"
    - "ReactQueryDevtools mounted ONLY when `import.meta.env.DEV === true` (warning #9 — .env-only spirit)"
  artifacts:
    - path: "services/admin-frontend/src/App.tsx"
      provides: "BrowserRouter + Routes + ProtectedRoute wrapper per D-26"
      contains: "ProtectedRoute"
    - path: "services/admin-frontend/src/main.tsx"
      provides: "QueryClientProvider + ThemeProvider + SidebarProvider wrappers + DEV-gated ReactQueryDevtools"
      contains: "import.meta.env.DEV"
    - path: "services/admin-frontend/src/components/auth/SignInForm.tsx"
      provides: "react-hook-form + zod login form with sanitized redirect (D-33)"
    - path: "services/admin-frontend/src/components/auth/ProtectedRoute.tsx"
      provides: "JWT presence + exp decode + Navigate redirect (D-26)"
  key_links:
    - from: "services/admin-frontend/src/App.tsx"
      to: "services/admin-frontend/src/components/auth/ProtectedRoute.tsx"
      via: "<ProtectedRoute><AppLayout /></ProtectedRoute>"
      pattern: "ProtectedRoute"
    - from: "services/admin-frontend/src/App.tsx"
      to: "services/admin-frontend/src/layout/AppLayout.tsx (07-07a)"
      via: "imports AppLayout for the protected-route wrapper element"
      pattern: "AppLayout"
    - from: "services/admin-frontend/src/components/auth/SignInForm.tsx"
      to: "services/admin-frontend/src/lib/apiClient.ts"
      via: "raw fetch (pre-auth) + post-success localStorage.setItem('jwt', token)"
      pattern: "POST.*api/admin/auth/login"
---

<objective>
Wire the admin-FE routing + auth shell on top of the layout shipped in 07-07a.
BrowserRouter with the D-26 route table, ProtectedRoute wrapper, SignInForm
with sanitized redirect, main.tsx wrappers + DEV-gated ReactQueryDevtools.

Purpose: Implements AFE-02 (Login → JWT in localStorage → redirect) and AFE-06
(Logout — actual logout flow lives in 07-07a's AppHeader; ProtectedRoute is
the redirect side). Wraps every protected route in
`<ProtectedRoute><AppLayout /></ProtectedRoute>` (D-26 nested route).

Output:
- `App.tsx` with BrowserRouter + 7 routes (D-26)
- `main.tsx` wrapped in QueryClientProvider + ThemeProvider + SidebarProvider; ReactQueryDevtools gated by `import.meta.env.DEV`
- `<SignInForm>` with zod schema + sanitized redirect + 401 inline error
- `<ProtectedRoute>` with JWT presence + exp decode
- 11 RTL tests (8 SignInForm + 3 ProtectedRoute)
</objective>

<execution_context>
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/get-shit-done/workflows/execute-plan.md
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@.planning/PROJECT.md
@.planning/ROADMAP.md
@.planning/STATE.md
@.planning/phases/07-frontends-user-chat-admin-panel/07-CONTEXT.md
@.planning/phases/07-frontends-user-chat-admin-panel/07-RESEARCH.md
@.planning/phases/07-frontends-user-chat-admin-panel/07-PATTERNS.md
@.planning/phases/07-frontends-user-chat-admin-panel/07-UI-SPEC.md
@.planning/phases/07-frontends-user-chat-admin-panel/07-VALIDATION.md
@.planning/phases/07-frontends-user-chat-admin-panel/07-07a-SUMMARY.md

<interfaces>
<!-- From 07-06 -->
- `import { apiFetch } from "../lib/apiClient"` — wrapped fetch with Authorization + 401 redirect
- `import { decodeJwt } from "../lib/jwt"` — payload-only parse
- `import { queryClient } from "../lib/queryClient"` — TanStack Query client with D-27 defaults
- TailAdmin verbatim contexts: `SidebarContext` (SidebarProvider) + `ThemeContext` (ThemeProvider)

<!-- From 07-07a -->
- `import AppLayout from "./layout/AppLayout"` — shipped in 07-07a (3 nav items + topbar with logout)
- `import ScrollToTop from "./components/common/ScrollToTop"` — shipped in 07-07a
- 5 placeholder pages — Dashboard / Conversations List / Conversation Detail / Agents List / Agent Edit (07-07a)
- SignIn page (07-07a) — wraps `<SignInForm />` from this plan

<!-- React Router 7 imports come from "react-router" (NOT react-router-dom; v7 unified them) -->
- `BrowserRouter`, `Routes`, `Route`, `Navigate`, `Outlet`, `useNavigate`, `useSearchParams`, `useLocation`

<!-- Backend contracts (Phase 3 D-10 — already shipped, verified services/backend/app/api/admin/auth.py) -->
- POST `/api/admin/auth/login` body `{email, password}` → 200 `{access_token: string, expires_at: number}` / 401 invalid
- POST `/api/admin/auth/logout` → 204 (best-effort per D-43; called from 07-07a AppHeader)

<!-- Route table (D-26 verbatim) -->
/                              → redirect to /dashboard if authed, /login otherwise
/login                         → SignIn page
/dashboard                     → Dashboard (placeholder; 07-10 fills)
/conversations                 → Conversations List (placeholder; 07-11 fills)
/conversations/:id             → Conversation Detail (placeholder; 07-12/07-13 fill)
/agents                        → Agents List (placeholder; 07-14 fills)
/agents/:key                   → Agent Edit (placeholder; 07-14 fills)
*                              → 404 page
</interfaces>
</context>

<tasks>

<task type="auto" tdd="false">
  <name>Task 1: main.tsx wrappers + DEV-gated ReactQueryDevtools</name>
  <files>
    services/admin-frontend/src/main.tsx
  </files>
  <read_first>
    - .planning/phases/07-frontends-user-chat-admin-panel/07-PATTERNS.md §"main.tsx" lines 410-436 (QueryClientProvider + ThemeProvider + SidebarProvider wrap order)
    - services/admin-frontend/src/lib/queryClient.ts (07-06)
    - services/admin-frontend/src/context/SidebarContext.tsx + ThemeContext.tsx (07-06; verbatim TailAdmin)
    - CLAUDE.md "Conventions — `.env` is the only config source" (warning #9: ReactQueryDevtools must be DEV-gated, not unconditionally mounted; `import.meta.env.DEV` is Vite's build-time equivalent)
  </read_first>
  <action>
    1. Replace `services/admin-frontend/src/main.tsx` with the wrapper stack (07-PATTERNS lines 414-435 base; ReactQueryDevtools wrapped in `import.meta.env.DEV` per warning #9 fix):
       ```tsx
       import { StrictMode } from "react";
       import { createRoot } from "react-dom/client";
       import { QueryClientProvider } from "@tanstack/react-query";
       import { ReactQueryDevtools } from "@tanstack/react-query-devtools";
       import { queryClient } from "./lib/queryClient";
       import { ThemeProvider } from "./context/ThemeContext";
       import { SidebarProvider } from "./context/SidebarContext";
       import App from "./App";
       import "./index.css";

       createRoot(document.getElementById("root")!).render(
         &lt;StrictMode&gt;
           &lt;QueryClientProvider client={queryClient}&gt;
             &lt;ThemeProvider&gt;
               &lt;SidebarProvider&gt;
                 &lt;App /&gt;
               &lt;/SidebarProvider&gt;
             &lt;/ThemeProvider&gt;
             {/* CLAUDE.md `.env`-only config spirit: DEV-only devtools (warning #9 fix). */}
             {import.meta.env.DEV &amp;&amp; &lt;ReactQueryDevtools initialIsOpen={false} /&gt;}
           &lt;/QueryClientProvider&gt;
         &lt;/StrictMode&gt;,
       );
       ```
       The `ThemeContext` and `SidebarContext` exact provider component names depend on what TailAdmin upstream exports — verify in /tmp/tailadmin/src/context/. Adjust imports to match.
  </action>
  <verify>
    <automated>cd /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo &amp;&amp; grep -c "QueryClientProvider" services/admin-frontend/src/main.tsx &amp;&amp; grep -c "ThemeProvider" services/admin-frontend/src/main.tsx &amp;&amp; grep -c "SidebarProvider" services/admin-frontend/src/main.tsx &amp;&amp; grep -c "import.meta.env.DEV" services/admin-frontend/src/main.tsx &amp;&amp; grep -c "ReactQueryDevtools" services/admin-frontend/src/main.tsx</automated>
  </verify>
  <acceptance_criteria>
    - `services/admin-frontend/src/main.tsx` wraps `<App />` in `<QueryClientProvider>` → `<ThemeProvider>` → `<SidebarProvider>` → child.
    - `<ReactQueryDevtools initialIsOpen={false} />` is wrapped in `{import.meta.env.DEV && ...}` (warning #9 fix — production bundle excludes devtools render path).
    - `services/admin-frontend/src/main.tsx` contains the literal pattern `import.meta.env.DEV` (verified by grep).
  </acceptance_criteria>
  <done>
    main.tsx wired with the wrapper stack; ReactQueryDevtools is DEV-only.
  </done>
</task>

<task type="auto" tdd="true">
  <name>Task 2: SignInForm + ProtectedRoute + App.tsx route table; sanitize redirect; 11 RTL tests</name>
  <files>
    services/admin-frontend/src/App.tsx,
    services/admin-frontend/src/components/auth/SignInForm.tsx,
    services/admin-frontend/src/components/auth/ProtectedRoute.tsx,
    services/admin-frontend/src/components/auth/__tests__/SignInForm.test.tsx,
    services/admin-frontend/src/components/auth/__tests__/ProtectedRoute.test.tsx
  </files>
  <read_first>
    - .planning/phases/07-frontends-user-chat-admin-panel/07-RESEARCH.md §9 lines 1583-1620 (SignInForm shape + zod schema + 401 inline error) + §9 lines 1657-1675 (ProtectedRoute) + §"Security Domain" line 2197 (open-redirect mitigation: `redirect.startsWith("/") && !redirect.startsWith("//") ? redirect : "/dashboard"`)
    - .planning/phases/07-frontends-user-chat-admin-panel/07-PATTERNS.md §"SignInForm.tsx" lines 535-575 (canonical pattern with sanitization line 551 verbatim) + §"ProtectedRoute.tsx" lines 512-531
    - .planning/phases/07-frontends-user-chat-admin-panel/07-UI-SPEC.md §"Primary CTAs" line 185 ("Sign in") + §"Error states" lines 211-214 ("Wrong email or password." inline above Sign In; "We couldn't reach the server. Check your connection and try again." for network/5xx; "Session expired — please sign in." callout above the form when `redirect` query param is present) + §"Color → Admin FE" item 1 (Login Sign In button uses brand-500)
    - .planning/phases/07-frontends-user-chat-admin-panel/07-CONTEXT.md D-26 (route table) + D-33 (Login screen shape) + D-36 (react-hook-form + zod)
    - services/admin-frontend/src/lib/jwt.ts (07-06 — decodeJwt for ProtectedRoute)
    - services/admin-frontend/src/layout/AppLayout.tsx (07-07a — wrapped under ProtectedRoute)
    - services/backend/app/api/admin/auth.py (POST /login, /logout, /me — already shipped Phase 3)
  </read_first>
  <behavior>
    - SignInForm Test 1 ("rejects empty email"): submit with empty email, assert "Enter a valid email" inline error.
    - SignInForm Test 2 ("rejects empty password"): submit with valid email + empty password, assert "Password required" inline error.
    - SignInForm Test 3 ("renders 'Wrong email or password.' inline on 401"): mock fetch 401, submit valid form, assert text.
    - SignInForm Test 4 ("renders 'We couldn't reach the server' on network error"): mock fetch reject, submit, assert text.
    - SignInForm Test 5 ("stores JWT on 200 and navigates to redirect param"): mock fetch 200 with `access_token`, render with `?redirect=/conversations`, submit valid form, assert localStorage.jwt set AND useNavigate was called with "/conversations".
    - SignInForm Test 6 ("sanitizes `?redirect=//evil.com` to `/dashboard`"): render with `?redirect=//evil.com`, mock 200, submit, assert navigate called with "/dashboard" (NOT "//evil.com").
    - SignInForm Test 7 ("sanitizes `?redirect=javascript:alert(1)` to `/dashboard`"): same shape — assert navigate called with "/dashboard".
    - SignInForm Test 8 ("renders 'Session expired' callout when ?redirect is present"): render with `?redirect=/dashboard`, assert "Session expired — please sign in." text in document (BEFORE submit).
    - ProtectedRoute Test 1 ("redirects to /login when no JWT"): render without localStorage.jwt, assert Navigate to `/login?redirect=/dashboard` (mocked location.pathname).
    - ProtectedRoute Test 2 ("redirects when JWT exp is in the past"): seed JWT with `exp` 1 hour ago, assert Navigate to /login.
    - ProtectedRoute Test 3 ("renders children when JWT is valid"): seed JWT with future exp, assert children visible.
  </behavior>
  <action>
    1. Create `services/admin-frontend/src/components/auth/ProtectedRoute.tsx` (07-PATTERNS lines 520-531 verbatim):
       ```tsx
       import { Navigate, useLocation } from "react-router";
       import type { ReactNode } from "react";
       import { decodeJwt } from "../../lib/jwt";

       export default function ProtectedRoute({ children }: { children: ReactNode }) {
         const location = useLocation();
         const jwt = localStorage.getItem("jwt");
         if (!jwt) {
           return (
             &lt;Navigate
               to={`/login?redirect=${encodeURIComponent(location.pathname)}`}
               replace
             /&gt;
           );
         }
         // Defense-in-depth: check exp claim locally (server is authoritative)
         const payload = decodeJwt(jwt);
         if (payload &amp;&amp; payload.exp &amp;&amp; payload.exp * 1000 &lt; Date.now()) {
           localStorage.removeItem("jwt");
           return (
             &lt;Navigate
               to={`/login?redirect=${encodeURIComponent(location.pathname)}`}
               replace
             /&gt;
           );
         }
         return &lt;&gt;{children}&lt;/&gt;;
       }
       ```
    2. Create `services/admin-frontend/src/components/auth/SignInForm.tsx` (07-PATTERNS lines 540-571 with the sanitization line 551 verbatim and the UI-SPEC error copy):
       ```tsx
       import { zodResolver } from "@hookform/resolvers/zod";
       import { useState } from "react";
       import { useForm } from "react-hook-form";
       import { useNavigate, useSearchParams } from "react-router";
       import { z } from "zod";
       import type { LoginResponse } from "../../types/api";

       const schema = z.object({
         email: z.string().email("Enter a valid email"),
         password: z.string().min(1, "Password required"),
       });
       type FormData = z.infer&lt;typeof schema&gt;;

       function sanitizeRedirect(raw: string | null): string {
         if (!raw) return "/dashboard";
         // SECURITY: open-redirect mitigation (RESEARCH §"Security Domain" line 2197).
         // Reject anything that doesn't start with "/" or that starts with "//"
         // (protocol-relative URLs).
         if (!raw.startsWith("/") || raw.startsWith("//")) return "/dashboard";
         return raw;
       }

       export default function SignInForm() {
         const navigate = useNavigate();
         const [searchParams] = useSearchParams();
         const redirectRaw = searchParams.get("redirect");
         const redirect = sanitizeRedirect(redirectRaw);
         const showSessionExpired = redirectRaw !== null;

         const form = useForm&lt;FormData&gt;({ resolver: zodResolver(schema) });
         const [serverError, setServerError] = useState&lt;string | null&gt;(null);

         const onSubmit = async (data: FormData) =&gt; {
           setServerError(null);
           try {
             // PRE-AUTH: raw fetch is the documented exception to apiClient (07-06).
             const res = await fetch(
               `${import.meta.env.VITE_BACKEND_URL}/api/admin/auth/login`,
               {
                 method: "POST",
                 headers: { "Content-Type": "application/json" },
                 body: JSON.stringify(data),
               },
             );
             if (res.status === 401) {
               setServerError("Wrong email or password.");
               return;
             }
             if (!res.ok) {
               setServerError("We couldn't reach the server. Check your connection and try again.");
               return;
             }
             const body = (await res.json()) as LoginResponse;
             localStorage.setItem("jwt", body.access_token);
             navigate(redirect);
           } catch {
             setServerError("We couldn't reach the server. Check your connection and try again.");
           }
         };

         return (
           &lt;form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4 max-w-md w-full"&gt;
             {showSessionExpired &amp;&amp; (
               &lt;p className="text-sm text-gray-500 dark:text-gray-400 border-l-2 border-brand-500 pl-3"&gt;
                 Session expired — please sign in.
               &lt;/p&gt;
             )}
             &lt;div&gt;
               &lt;label htmlFor="email" className="block text-xs font-normal mb-1"&gt;Email&lt;/label&gt;
               &lt;input
                 id="email" type="email" autoComplete="email"
                 {...form.register("email")}
                 className="w-full rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-dark px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                 aria-invalid={!!form.formState.errors.email}
               /&gt;
               {form.formState.errors.email &amp;&amp; (
                 &lt;p role="alert" className="mt-1 text-sm text-error-500"&gt;{form.formState.errors.email.message}&lt;/p&gt;
               )}
             &lt;/div&gt;
             &lt;div&gt;
               &lt;label htmlFor="password" className="block text-xs font-normal mb-1"&gt;Password&lt;/label&gt;
               &lt;input
                 id="password" type="password" autoComplete="current-password"
                 {...form.register("password")}
                 className="w-full rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-dark px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                 aria-invalid={!!form.formState.errors.password}
               /&gt;
               {form.formState.errors.password &amp;&amp; (
                 &lt;p role="alert" className="mt-1 text-sm text-error-500"&gt;{form.formState.errors.password.message}&lt;/p&gt;
               )}
             &lt;/div&gt;
             {serverError &amp;&amp; (
               &lt;p role="alert" className="text-sm text-error-500"&gt;{serverError}&lt;/p&gt;
             )}
             &lt;button
               type="submit"
               disabled={form.formState.isSubmitting}
               className="w-full rounded-lg bg-brand-500 hover:bg-brand-600 disabled:bg-gray-200 dark:disabled:bg-gray-700 text-white font-semibold py-3 transition-colors"
             &gt;
               {form.formState.isSubmitting ? "Signing in…" : "Sign in"}
             &lt;/button&gt;
           &lt;/form&gt;
         );
       }
       ```
    3. Replace `services/admin-frontend/src/App.tsx` with the route table (07-PATTERNS lines 372-402):
       ```tsx
       import { BrowserRouter as Router, Routes, Route, Navigate } from "react-router";
       import AppLayout from "./layout/AppLayout";
       import ScrollToTop from "./components/common/ScrollToTop";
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
           &lt;Router&gt;
             &lt;ScrollToTop /&gt;
             &lt;Routes&gt;
               &lt;Route path="/login" element={&lt;SignIn /&gt;} /&gt;
               &lt;Route element={&lt;ProtectedRoute&gt;&lt;AppLayout /&gt;&lt;/ProtectedRoute&gt;}&gt;
                 &lt;Route path="/" element={&lt;Navigate to="/dashboard" replace /&gt;} /&gt;
                 &lt;Route path="/dashboard" element={&lt;Dashboard /&gt;} /&gt;
                 &lt;Route path="/conversations" element={&lt;ConversationsList /&gt;} /&gt;
                 &lt;Route path="/conversations/:id" element={&lt;ConversationDetail /&gt;} /&gt;
                 &lt;Route path="/agents" element={&lt;AgentsList /&gt;} /&gt;
                 &lt;Route path="/agents/:key" element={&lt;AgentEdit /&gt;} /&gt;
               &lt;/Route&gt;
               &lt;Route path="*" element={&lt;NotFound /&gt;} /&gt;
             &lt;/Routes&gt;
           &lt;/Router&gt;
         );
       }
       ```
       Imports come from `react-router` (NOT `react-router-dom`; v7 unified them — RESEARCH "State of the Art" line 2013).
    4. Create `services/admin-frontend/src/components/auth/__tests__/ProtectedRoute.test.tsx`:
       ```tsx
       import { describe, expect, it, beforeEach, afterEach } from "vitest";
       import { render, screen } from "@testing-library/react";
       import { MemoryRouter, Routes, Route } from "react-router";
       import ProtectedRoute from "../ProtectedRoute";

       function makeJwt(exp: number): string {
         const enc = (s: string) =&gt; btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
         return `${enc('{"alg":"HS256","typ":"JWT"}')}.${enc(JSON.stringify({ sub: "admin-1", exp }))}.sig`;
       }

       beforeEach(() =&gt; {
         try { window.localStorage.clear(); } catch { /* ignore */ }
       });
       afterEach(() =&gt; {
         try { window.localStorage.clear(); } catch { /* ignore */ }
       });

       describe("ProtectedRoute", () =&gt; {
         it("redirects to /login?redirect=&lt;path&gt; when no JWT", () =&gt; {
           render(
             &lt;MemoryRouter initialEntries={["/dashboard"]}&gt;
               &lt;Routes&gt;
                 &lt;Route path="/dashboard" element={
                   &lt;ProtectedRoute&gt;&lt;div data-testid="dash"&gt;dash&lt;/div&gt;&lt;/ProtectedRoute&gt;
                 } /&gt;
                 &lt;Route path="/login" element={&lt;div data-testid="login"&gt;login&lt;/div&gt;} /&gt;
               &lt;/Routes&gt;
             &lt;/MemoryRouter&gt;,
           );
           expect(screen.getByTestId("login")).toBeInTheDocument();
           expect(screen.queryByTestId("dash")).not.toBeInTheDocument();
         });

         it("redirects when JWT exp is in the past", () =&gt; {
           localStorage.setItem("jwt", makeJwt(Math.floor(Date.now() / 1000) - 3600));
           render(
             &lt;MemoryRouter initialEntries={["/dashboard"]}&gt;
               &lt;Routes&gt;
                 &lt;Route path="/dashboard" element={
                   &lt;ProtectedRoute&gt;&lt;div data-testid="dash"&gt;dash&lt;/div&gt;&lt;/ProtectedRoute&gt;
                 } /&gt;
                 &lt;Route path="/login" element={&lt;div data-testid="login"&gt;login&lt;/div&gt;} /&gt;
               &lt;/Routes&gt;
             &lt;/MemoryRouter&gt;,
           );
           expect(screen.getByTestId("login")).toBeInTheDocument();
           expect(localStorage.getItem("jwt")).toBeNull();
         });

         it("renders children when JWT is valid (future exp)", () =&gt; {
           localStorage.setItem("jwt", makeJwt(Math.floor(Date.now() / 1000) + 3600));
           render(
             &lt;MemoryRouter initialEntries={["/dashboard"]}&gt;
               &lt;Routes&gt;
                 &lt;Route path="/dashboard" element={
                   &lt;ProtectedRoute&gt;&lt;div data-testid="dash"&gt;dash&lt;/div&gt;&lt;/ProtectedRoute&gt;
                 } /&gt;
               &lt;/Routes&gt;
             &lt;/MemoryRouter&gt;,
           );
           expect(screen.getByTestId("dash")).toBeInTheDocument();
         });
       });
       ```
    5. Create `services/admin-frontend/src/components/auth/__tests__/SignInForm.test.tsx` — covers the 8 behaviours. Skeleton:
       ```tsx
       import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
       import { render, screen } from "@testing-library/react";
       import userEvent from "@testing-library/user-event";
       import { MemoryRouter, Routes, Route } from "react-router";
       import SignInForm from "../SignInForm";

       function renderForm(initialEntry = "/login") {
         return render(
           &lt;MemoryRouter initialEntries={[initialEntry]}&gt;
             &lt;Routes&gt;
               &lt;Route path="/login" element={&lt;SignInForm /&gt;} /&gt;
               &lt;Route path="/dashboard" element={&lt;div data-testid="route-dashboard" /&gt;} /&gt;
               &lt;Route path="/conversations" element={&lt;div data-testid="route-conversations" /&gt;} /&gt;
             &lt;/Routes&gt;
           &lt;/MemoryRouter&gt;,
         );
       }

       beforeEach(() =&gt; {
         vi.stubGlobal("fetch", vi.fn());
         vi.stubEnv("VITE_BACKEND_URL", "http://localhost:8000");
         try { window.localStorage.clear(); } catch { /* ignore */ }
       });
       afterEach(() =&gt; {
         vi.unstubAllGlobals();
         vi.unstubAllEnvs();
         try { window.localStorage.clear(); } catch { /* ignore */ }
       });

       describe("SignInForm", () =&gt; {
         // ... 8 tests per the &lt;behavior&gt; block above
       });
       ```
       Each test follows the standard pattern: render, drive userEvent input, mock fetch, assert state. For the sanitization tests (6 + 7), navigate is verified by the route swap (`screen.getByTestId("route-dashboard")` after submit) — sanitization renders /dashboard, NOT the malicious URL.
    6. Run all admin-FE tests: `docker compose exec -T admin-frontend npm run test`. Expect 9 (07-07a) + 11 (8 SignInForm + 3 ProtectedRoute) = 20 passed.
  </action>
  <verify>
    <automated>cd /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo &amp;&amp; grep -c 'sanitizeRedirect' services/admin-frontend/src/components/auth/SignInForm.tsx &amp;&amp; grep -c '!raw.startsWith("/") || raw.startsWith("//")' services/admin-frontend/src/components/auth/SignInForm.tsx &amp;&amp; grep -c "Wrong email or password" services/admin-frontend/src/components/auth/SignInForm.tsx &amp;&amp; grep -c "Session expired" services/admin-frontend/src/components/auth/SignInForm.tsx &amp;&amp; grep -c "decodeJwt" services/admin-frontend/src/components/auth/ProtectedRoute.tsx &amp;&amp; grep -c "ProtectedRoute" services/admin-frontend/src/App.tsx &amp;&amp; grep -c '"react-router"' services/admin-frontend/src/App.tsx &amp;&amp; ! grep '"react-router-dom"' services/admin-frontend/src/App.tsx &amp;&amp; docker compose exec -T admin-frontend npm run test 2>&amp;1 | tail -10</automated>
  </verify>
  <acceptance_criteria>
    - `services/admin-frontend/src/components/auth/SignInForm.tsx` declares `sanitizeRedirect` helper AND uses the rule `!raw.startsWith("/") || raw.startsWith("//")` to reject protocol-relative URLs (RESEARCH §"Security Domain" line 2197 verbatim).
    - SignInForm renders `"Wrong email or password."` for 401 AND `"We couldn't reach the server. Check your connection and try again."` for network/5xx (UI-SPEC verbatim).
    - SignInForm renders `"Session expired — please sign in."` callout when `?redirect` query param is present.
    - `services/admin-frontend/src/components/auth/ProtectedRoute.tsx` imports `decodeJwt` and uses `payload.exp * 1000 < Date.now()` for expiry check.
    - `services/admin-frontend/src/App.tsx` imports from `"react-router"` (NOT `"react-router-dom"`).
    - All 11 new tests pass + the 9 from 07-07a = 20 total green: `docker compose exec -T admin-frontend npm run test` exits 0 with `20 passed`.
  </acceptance_criteria>
  <done>
    Auth shell complete: ProtectedRoute guards every protected route; SignInForm validates + sanitizes; App.tsx routes wrap protected pages in `<AppLayout>`; AFE-02/06 advanced.
  </done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| `?redirect=&lt;raw&gt;` query param | UNTRUSTED until sanitized; must reject `//evil.com`, `javascript:`, `http://...` |
| Login form pre-auth POST | Documented exception to apiClient (no JWT yet); 401 surfaces inline, not in apiClient redirect |
| `localStorage.jwt` mutation in SignInForm | The legitimate set path |
| `import.meta.env.DEV` build-time flag | Vite injects at build; production bundle has DEV=false |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-07-07b-01 | T (Open redirect) | SignInForm `?redirect` | mitigate | `sanitizeRedirect` rejects anything not starting with `/` or starting with `//`. Test 6+7 verify against `//evil.com` and `javascript:alert(1)`. RESEARCH §"Security Domain" line 2197. |
| T-07-07b-02 | I (Info Disclosure — Login bypasses apiClient) | SignInForm pre-auth POST | accept | Documented exception — there's no JWT yet to send through apiClient. Lint enforcement deferred to Phase 8 polish. |
| T-07-07b-03 | I (Info Disclosure — JWT in URL) | SignInForm onSubmit | mitigate | JWT is stored in localStorage, NOT in any URL or query string. Login navigation uses `navigate(redirect)` which is path-only. RESEARCH §"Security Domain" line 2207. |
| T-07-07b-04 | T (Tampering — ProtectedRoute trust boundary inverted) | ProtectedRoute decode | mitigate | Local exp check is DEFENSE-IN-DEPTH ONLY. Even if attacker forges a JWT with future exp, every protected REST call hits `apiClient` → backend signature-verifies (Phase 3 D-09 + 03-11 hardening). The local check just prevents a forged token from rendering an empty admin shell. RESEARCH §"Security Domain" line 2174. |
| T-07-07b-05 | I (Info Disclosure — devtools leaking query state in production) | ReactQueryDevtools | mitigate | `import.meta.env.DEV` gate ensures Vite build excludes the devtools render path in `npm run build` output (warning #9 fix). |
</threat_model>

<verification>
- All 20 admin-FE tests green.
- `docker compose exec -T admin-frontend npm run build` exits 0 AND the production bundle does NOT include ReactQueryDevtools (verified by inspecting `dist/` HTML for the absence of devtools mount markers).
- Manual smoke (recorded in 07-16 wave-end UAT): visit `http://localhost:5174/`, redirected to `/login`; submit valid creds, land on `/dashboard` placeholder; click Conversations, Agents nav; toggle dark mode; logout returns to `/login`.
</verification>

<success_criteria>
- AFE-02 / AFE-06 advanced; routing shell + login + protected layout fully tested.
- ReactQueryDevtools is DEV-only (warning #9 closed).
- 07-08..07-14 can replace placeholder pages without modifying App.tsx, layout, or auth components.
</success_criteria>

<output>
After completion, create `.planning/phases/07-frontends-user-chat-admin-panel/07-07b-SUMMARY.md`. Capture:
- Final test count (20) + which tests are RTL-behaviour vs smoke.
- Note any TailAdmin upstream divergences encountered (e.g., specific ThemeProvider/SidebarProvider component names).
- Confirmation that `react-router` (NOT `react-router-dom`) is imported everywhere.
- Confirmation of `import.meta.env.DEV` gate on ReactQueryDevtools (grep verification + `npm run build` output check that devtools is tree-shaken).
</output>
