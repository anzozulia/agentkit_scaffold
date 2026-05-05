---
phase: 07-frontends-user-chat-admin-panel
plan: 07a
type: execute
wave: 7
depends_on: [06]
files_modified:
  - services/admin-frontend/src/layout/AppLayout.tsx
  - services/admin-frontend/src/layout/AppHeader.tsx
  - services/admin-frontend/src/layout/AppSidebar.tsx
  - services/admin-frontend/src/layout/Backdrop.tsx
  - services/admin-frontend/src/components/common/ScrollToTop.tsx
  - services/admin-frontend/src/pages/AuthPages/SignIn.tsx
  - services/admin-frontend/src/pages/Dashboard/Home.tsx
  - services/admin-frontend/src/pages/Conversations/List.tsx
  - services/admin-frontend/src/pages/Conversations/Detail.tsx
  - services/admin-frontend/src/pages/Agents/List.tsx
  - services/admin-frontend/src/pages/Agents/Edit.tsx
  - services/admin-frontend/src/pages/OtherPage/NotFound.tsx
  - services/admin-frontend/src/layout/__tests__/AppLayout.test.tsx
autonomous: true
requirements: [AFE-03, AFE-04, AFE-05]
notes: |
  Split half (a) of original plan 07-07 — created during revision-iteration-1
  to address scope-sanity warning #6 (original plan touched 20 files; split into
  layout shell here + auth shell in 07-07b). Lifts TailAdmin's AppLayout +
  Backdrop + ScrollToTop verbatim per Pitfall E (SHA-pinned per 07-06 SUMMARY);
  rewrites AppHeader.tsx (drops Notifications + Search; keeps brand mark + dark
  mode toggle + admin email + logout) and AppSidebar.tsx (3 nav items only:
  Dashboard / Conversations / Agents). Ships 5 placeholder pages that
  07-09..07-14 replace one by one. Covers AFE-03 (sidebar links) + AFE-04
  (responsive collapse) + AFE-05 (dark-mode toggle markup; functional toggle
  test lives in 07-15 T1 per the revision blocker fix).
must_haves:
  truths:
    - "AppLayout renders sidebar + topbar + Outlet (TailAdmin verbatim shape)"
    - "AppSidebar renders exactly 3 nav items: Dashboard / Conversations / Agents (AFE-03)"
    - "Sidebar collapses to hamburger overlay below `md` (AFE-04 / Pitfall #23 — TailAdmin's SidebarContext handles this natively)"
    - "AppHeader contains a dark-mode toggle button + logout button + admin email display"
    - "5 placeholder pages exist with 'Coming in plan 07-NN' copy"
    - "AppLayout test (RTL smoke) passes — verifies the 3 nav items, AgentKit wordmark, hamburger present"
  artifacts:
    - path: "services/admin-frontend/src/layout/AppLayout.tsx"
      provides: "TailAdmin verbatim layout shell (sidebar + Outlet + Backdrop)"
      contains: "Outlet"
    - path: "services/admin-frontend/src/layout/AppHeader.tsx"
      provides: "Topbar with brand + dark-mode toggle + admin email + logout (D-34 / D-43)"
      contains: "best-effort"
    - path: "services/admin-frontend/src/layout/AppSidebar.tsx"
      provides: "3 nav items only (Dashboard / Conversations / Agents) + collapse"
      contains: "Dashboard"
    - path: "services/admin-frontend/src/layout/Backdrop.tsx"
      provides: "TailAdmin verbatim sidebar backdrop overlay"
    - path: "services/admin-frontend/src/components/common/ScrollToTop.tsx"
      provides: "TailAdmin verbatim — scroll to top on route change"
    - path: "services/admin-frontend/src/pages/Dashboard/Home.tsx"
      provides: "Placeholder; 07-10 (Dashboard) replaces with the production page"
    - path: "services/admin-frontend/src/layout/__tests__/AppLayout.test.tsx"
      provides: "RTL smoke: 3 nav items, AgentKit wordmark, hamburger"
  key_links:
    - from: "services/admin-frontend/src/layout/AppLayout.tsx"
      to: "services/admin-frontend/src/context/SidebarContext.tsx (07-06)"
      via: "useSidebar() consumer"
      pattern: "useSidebar"
    - from: "services/admin-frontend/src/layout/AppHeader.tsx"
      to: "services/admin-frontend/src/context/ThemeContext.tsx (07-06)"
      via: "useTheme() consumer"
      pattern: "useTheme"
---

<objective>
Lift TailAdmin's stock layout shell + 5 placeholder pages so 07-07b (auth shell)
can wire `<App>` routes inside `<ProtectedRoute><AppLayout /></ProtectedRoute>`
and 07-09..07-14 can replace placeholder pages one by one.

Purpose: AFE-03 (sidebar with 3 nav links — Dashboard / Conversations / Agents)
+ AFE-04 (responsive sidebar collapse below `md`) + AFE-05 (dark-mode toggle
present in topbar). The functional dark-mode toggle Vitest test (asserting
`ThemeContext.toggle()` adds/removes `dark` from `<html>`) lives in 07-15 T1
per the revision-iteration-1 blocker fix; this plan ships the markup.

Output:
- TailAdmin AppLayout / Backdrop / ScrollToTop verbatim (FORK comments)
- AppHeader / AppSidebar with documented edits (drops Notifications + Search;
  3 nav items only; SidebarWidget removed)
- 5 placeholder pages (Dashboard / Conversations List / Conversation Detail /
  Agents List / Agent Edit) each with "Coming in plan 07-NN" copy
- AppLayout test (3 RTL smoke assertions)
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
@.planning/phases/07-frontends-user-chat-admin-panel/07-06-SUMMARY.md

<interfaces>
<!-- From 07-06 -->
- TailAdmin verbatim contexts: `SidebarContext` (useSidebar) + `ThemeContext` (useTheme)
- TailAdmin upstream clone in /tmp/tailadmin/ (cloned during 07-06 LICENSE check, SHA pinned in 07-06 SUMMARY)

<!-- React Router 7 imports come from "react-router" (NOT react-router-dom; v7 unified them) -->
- `Outlet`, `NavLink`, `Link` (used by AppLayout/AppSidebar/AppHeader)

<!-- D-43 logout: best-effort POST; don't await before clearing -->
fetch(logout, {method: "POST", headers: {Authorization: `Bearer ${jwt}`}}).catch(() => {});
localStorage.removeItem("jwt");
window.location.href = "/login";
</interfaces>
</context>

<tasks>

<task type="auto" tdd="false">
  <name>Task 1: Lift TailAdmin layout + ScrollToTop verbatim; rewrite AppHeader/AppSidebar; 5 placeholder pages; AppLayout test</name>
  <files>
    services/admin-frontend/src/layout/AppLayout.tsx,
    services/admin-frontend/src/layout/AppHeader.tsx,
    services/admin-frontend/src/layout/AppSidebar.tsx,
    services/admin-frontend/src/layout/Backdrop.tsx,
    services/admin-frontend/src/components/common/ScrollToTop.tsx,
    services/admin-frontend/src/pages/AuthPages/SignIn.tsx,
    services/admin-frontend/src/pages/Dashboard/Home.tsx,
    services/admin-frontend/src/pages/Conversations/List.tsx,
    services/admin-frontend/src/pages/Conversations/Detail.tsx,
    services/admin-frontend/src/pages/Agents/List.tsx,
    services/admin-frontend/src/pages/Agents/Edit.tsx,
    services/admin-frontend/src/pages/OtherPage/NotFound.tsx,
    services/admin-frontend/src/layout/__tests__/AppLayout.test.tsx
  </files>
  <read_first>
    - .planning/phases/07-frontends-user-chat-admin-panel/07-RESEARCH.md §2 lines 706-783 (file-level guidance + AppHeader/AppSidebar edits)
    - .planning/phases/07-frontends-user-chat-admin-panel/07-PATTERNS.md (TailAdmin verbatim list lines 2002-2010 + AppHeader/AppSidebar trim list)
    - .planning/phases/07-frontends-user-chat-admin-panel/07-UI-SPEC.md §"Component Inventory → Admin FE" lines 274-313 (AppLayout/Sidebar/Topbar/DarkModeToggle requirements) + §"Color → Admin FE" + §"Responsive contract" (sm/md/lg sidebar collapse)
    - .planning/phases/07-frontends-user-chat-admin-panel/07-CONTEXT.md D-34 (TailAdmin's stock sidebar + topbar; 3 nav items; collapse below md) + D-43 (best-effort logout)
    - TailAdmin upstream (clone in /tmp/tailadmin/ from 07-06) — files to reference: `src/layout/AppLayout.tsx`, `src/layout/AppHeader.tsx`, `src/layout/AppSidebar.tsx`, `src/layout/Backdrop.tsx`, `src/components/common/ScrollToTop.tsx`, `src/pages/AuthPages/SignIn.tsx`, `src/pages/OtherPage/NotFound.tsx`
    - services/admin-frontend/src/context/SidebarContext.tsx + ThemeContext.tsx (07-06; verbatim TailAdmin)
  </read_first>
  <action>
    1. Lift VERBATIM from TailAdmin/free-react-tailwind-admin-dashboard@&lt;SHA from 07-06 SUMMARY&gt;:
       - `services/admin-frontend/src/layout/AppLayout.tsx`
       - `services/admin-frontend/src/layout/Backdrop.tsx`
       - `services/admin-frontend/src/components/common/ScrollToTop.tsx`
       - `services/admin-frontend/src/pages/OtherPage/NotFound.tsx`
       Add `// FORK: VERBATIM from TailAdmin@&lt;SHA&gt;` comment at top of each file.
    2. Lift `services/admin-frontend/src/layout/AppHeader.tsx` from upstream then EDIT (RESEARCH §2 line 779; comment edits with `// FORK: edited (Phase 7) — drop Notifications, drop Search, keep ThemeToggle + admin email + logout`):
       - REMOVE: any `<NotificationDropdown>`, `<SearchInput>`/`<HeaderSearch>` markup imports.
       - KEEP: hamburger button (mobile sidebar trigger), brand mark area (replace with `<Link to="/dashboard">` wrapping `lucide:Bot` + "AgentKit" wordmark — D-07 byte-identical wordmark).
       - ADD: dark-mode toggle button (lucide:Moon / lucide:Sun) wired to `useTheme()` from `ThemeContext`.
       - ADD: admin email display (decode JWT via `decodeJwt(localStorage.getItem("jwt") ?? "")?.sub` — fallback "—" if decode fails).
       - ADD: logout button per D-43:
         ```tsx
         const handleLogout = useCallback(() =&gt; {
           const jwt = localStorage.getItem("jwt");
           // Best-effort POST; don't await before clearing
           if (jwt) {
             fetch(`${import.meta.env.VITE_BACKEND_URL}/api/admin/auth/logout`, {
               method: "POST",
               headers: { Authorization: `Bearer ${jwt}` },
             }).catch(() =&gt; { /* ignore — best-effort */ });
           }
           localStorage.removeItem("jwt");
           window.location.href = "/login";
         }, []);
         ```
       - "Log out" button label is sentence-case per UI-SPEC §"Primary CTAs" line 191.
    3. Lift `services/admin-frontend/src/layout/AppSidebar.tsx` from upstream then EDIT to render 3 nav items only (RESEARCH §2 line 781). Use `lucide-react` icons (`LayoutDashboard`, `MessagesSquare`, `Bot` — match the brand mark icon for the Agents row):
       - Top: `<BrandMark>`-equivalent inline (lucide:Bot + "AgentKit" wordmark).
       - Three `<NavLink>` rows (`react-router` `NavLink` provides `isActive`):
         - `to="/dashboard"` — icon `LayoutDashboard`, label "Dashboard"
         - `to="/conversations"` — icon `MessagesSquare`, label "Conversations"
         - `to="/agents"` — icon `Bot`, label "Agents"
       - Active styling: `aria-[current=page]:bg-brand-50 aria-[current=page]:text-brand-500` + left border (UI-SPEC §"Color → Admin FE" item 5 — sidebar nav active route).
       - Drop the SidebarWidget CTA (RESEARCH §2 line 651 marks it OPTIONAL; for v1 we drop).
       - Comment edits with `// FORK: edited (Phase 7) — 3 nav items only; no SidebarWidget`.
    4. Lift `services/admin-frontend/src/pages/AuthPages/SignIn.tsx` from upstream then EDIT:
       - Replace any internal `SignUpForm` link / "Don't have an account?" text — drop entirely (single seeded admin per Phase 3 D-01; UI-SPEC §"Voice constraints" — no marketing copy).
       - Body imports `<SignInForm>` from `../../components/auth/SignInForm` (created by 07-07b).
    5. Create placeholder pages:
       - `services/admin-frontend/src/pages/Dashboard/Home.tsx`:
         ```tsx
         export default function DashboardPage() {
           return (
             &lt;div className="p-8"&gt;
               &lt;h1 className="text-lg font-semibold leading-tight mb-4"&gt;Dashboard&lt;/h1&gt;
               &lt;p className="text-sm text-gray-500 dark:text-gray-400"&gt;
                 Coming in plan 07-10 — KPI tiles, charts, range/granularity controls.
               &lt;/p&gt;
             &lt;/div&gt;
           );
         }
         ```
       - `services/admin-frontend/src/pages/Conversations/List.tsx` — same shape, "Coming in plan 07-11".
       - `services/admin-frontend/src/pages/Conversations/Detail.tsx` — "Coming in plan 07-12 / 07-13".
       - `services/admin-frontend/src/pages/Agents/List.tsx` — "Coming in plan 07-14".
       - `services/admin-frontend/src/pages/Agents/Edit.tsx` — "Coming in plan 07-14".
    6. Create `services/admin-frontend/src/layout/__tests__/AppLayout.test.tsx` (smoke + sidebar collapse responsive snapshot per AFE-04):
       ```tsx
       import { describe, expect, it } from "vitest";
       import { renderWithQueryClient } from "../../test/renderWithQueryClient";
       import { MemoryRouter } from "react-router";
       import { ThemeProvider } from "../../context/ThemeContext";
       import { SidebarProvider } from "../../context/SidebarContext";
       import AppLayout from "../AppLayout";

       function renderLayout(initialEntries = ["/dashboard"]) {
         return renderWithQueryClient(
           &lt;MemoryRouter initialEntries={initialEntries}&gt;
             &lt;ThemeProvider&gt;
               &lt;SidebarProvider&gt;
                 &lt;AppLayout /&gt;
               &lt;/SidebarProvider&gt;
             &lt;/ThemeProvider&gt;
           &lt;/MemoryRouter&gt;,
         );
       }

       describe("AppLayout", () =&gt; {
         it("renders the three nav links: Dashboard, Conversations, Agents", () =&gt; {
           const { getByText } = renderLayout();
           expect(getByText("Dashboard")).toBeInTheDocument();
           expect(getByText("Conversations")).toBeInTheDocument();
           expect(getByText("Agents")).toBeInTheDocument();
         });

         it("renders the AgentKit wordmark in the sidebar", () =&gt; {
           const { getAllByText } = renderLayout();
           // Wordmark may appear in sidebar header AND topbar — assert ≥1.
           expect(getAllByText("AgentKit").length).toBeGreaterThanOrEqual(1);
         });

         it("renders a hamburger button (mobile sidebar trigger)", () =&gt; {
           const { container } = renderLayout();
           // TailAdmin's hamburger has aria-label "Toggle sidebar" or similar — adjust to actual upstream label
           const hamburger = container.querySelector("button[aria-label*='sidebar' i]");
           expect(hamburger).not.toBeNull();
         });
       });
       ```
       The `aria-label*='sidebar'` selector is intentionally loose to tolerate TailAdmin's exact label string. If the upstream uses a different aria-label (e.g., "Open menu"), update the selector accordingly during execution.
    7. Run the suite: `docker compose exec -T admin-frontend npm run test`. Expect 6 (07-06 baseline) + 3 = 9 passed.
  </action>
  <verify>
    <automated>cd /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo &amp;&amp; grep -c '"Dashboard"' services/admin-frontend/src/layout/AppSidebar.tsx &amp;&amp; grep -c '"Conversations"' services/admin-frontend/src/layout/AppSidebar.tsx &amp;&amp; grep -c '"Agents"' services/admin-frontend/src/layout/AppSidebar.tsx &amp;&amp; ! grep -i "Notification" services/admin-frontend/src/layout/AppHeader.tsx &amp;&amp; grep -c "best-effort" services/admin-frontend/src/layout/AppHeader.tsx &amp;&amp; grep -c "FORK: VERBATIM" services/admin-frontend/src/layout/AppLayout.tsx &amp;&amp; grep -c "FORK: VERBATIM" services/admin-frontend/src/layout/Backdrop.tsx &amp;&amp; grep -c "FORK: VERBATIM" services/admin-frontend/src/components/common/ScrollToTop.tsx &amp;&amp; docker compose exec -T admin-frontend npm run test -- src/layout/__tests__/AppLayout.test.tsx 2>&amp;1 | tail -8</automated>
  </verify>
  <acceptance_criteria>
    - `services/admin-frontend/src/layout/AppLayout.tsx`, `Backdrop.tsx`, `ScrollToTop.tsx` start with `// FORK: VERBATIM from TailAdmin/...` comments (Pitfall E mitigation).
    - `services/admin-frontend/src/layout/AppSidebar.tsx` renders exactly 3 NavLink rows with text "Dashboard" / "Conversations" / "Agents".
    - `services/admin-frontend/src/layout/AppHeader.tsx` does NOT contain `Notification` (case-insensitive grep returns 0). Contains the literal `best-effort` comment for the logout flow.
    - All 5 placeholder pages exist with "Coming in plan 07-NN" copy.
    - AppLayout test exits 0 with 3 passed.
  </acceptance_criteria>
  <done>
    Layout shell + 5 placeholder pages ready; 07-07b can wire `App.tsx` route table referring to `<AppLayout>`; 07-10..07-14 can replace placeholder pages one by one without touching the layout.
  </done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| TailAdmin verbatim layout files | Diff reviewable; SHA-pinned per Pitfall E (07-06 SUMMARY) |
| `localStorage.jwt` mutation in AppHeader logout | The legitimate clear path per D-43 |
| `decodeJwt(localStorage.jwt)?.sub` rendered in topbar | UNTRUSTED string from JWT payload; rendered via React text content |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-07-07a-01 | T (Tampering — TailAdmin upstream code with malicious diff at fork time) | layout/* | mitigate | 07-06 verified LICENSE = MIT and pinned SHA at fork time. The verbatim diff is reviewable in this commit's PR. RESEARCH "Pitfall E" line 1959. |
| T-07-07a-02 | T (XSS via JWT payload `sub` field rendered in topbar) | AppHeader email display | mitigate | `decodeJwt(...)?.sub` returns a string from the JWT payload; rendered via React text content (NOT `dangerouslySetInnerHTML`). The JWT itself is server-issued (Phase 3 D-09 argon2-cffi + PyJWT) so a tampered token would fail the server-side decode on the next request. |
| T-07-07a-03 | I (Info Disclosure — logout doesn't invalidate token server-side) | AppHeader logout | accept | Best-effort POST per D-43; if it fails, token stays valid until natural expiry. Project-locked trade-off; commercial forks add denylist. RESEARCH §"Security Domain" line 2195. |
</threat_model>

<verification>
- 9 admin-FE tests green (6 from 07-06 baseline + 3 new AppLayout).
- `docker compose exec -T admin-frontend npm run build` exits 0.
- Manual smoke (recorded in 07-16 wave-end UAT): hit `http://localhost:5174/`, sidebar renders with 3 items, dark-mode toggle present, placeholder pages route correctly.
</verification>

<success_criteria>
- AFE-03 / AFE-04 / AFE-05 (markup) advanced; layout shell ready.
- 07-07b (auth shell) can wire `App.tsx` route table to wrap protected routes in `<AppLayout>`.
- 07-10..07-14 can replace placeholder pages without modifying layout files.
</success_criteria>

<output>
After completion, create `.planning/phases/07-frontends-user-chat-admin-panel/07-07a-SUMMARY.md`. Capture:
- TailAdmin SHA used for the verbatim lifts (already recorded in 07-06 SUMMARY; cross-reference here).
- Final test count (9; 6 from 07-06 baseline + 3 new).
- Note any TailAdmin upstream divergences encountered (e.g., specific aria-label strings used in AppLayout test selector).
- Confirmation that all 5 placeholder pages render with "Coming in plan 07-NN" copy.
</output>
