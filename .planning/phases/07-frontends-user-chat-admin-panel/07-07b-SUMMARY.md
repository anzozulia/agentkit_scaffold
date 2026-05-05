---
phase: 07-frontends-user-chat-admin-panel
plan: 07b
subsystem: ui
tags: [admin-frontend, react-router-7, react-hook-form, zod, jwt, vitest, rtl, security, open-redirect-mitigation, dev-gated-devtools]

requires:
  - phase: 07-frontends-user-chat-admin-panel
    plan: 06
    provides: apiClient + decodeJwt + queryClient + types/api.ts + TailAdmin verbatim contexts (07-06 Wave 0)
  - phase: 07-frontends-user-chat-admin-panel
    plan: 07a
    provides: AppLayout + ScrollToTop + 5 placeholder pages + SignIn route page (07-07a layout shell)

provides:
  - "main.tsx wrapper stack: <QueryClientProvider> -> <ThemeProvider> -> <SidebarProvider> -> <App />; ReactQueryDevtools DEV-gated via {import.meta.env.DEV && <ReactQueryDevtools />} (warning #9 fix; CLAUDE.md .env-only spirit)"
  - "ProtectedRoute (D-26): JWT presence + local exp decode (defense-in-depth per RESEARCH §Security Domain line 2174); on unauth/expired, Navigate to /login?redirect=<encoded pathname>"
  - "SignInForm (D-33 + D-36): react-hook-form + zod schema; raw-fetch convention exception for pre-auth POST /api/admin/auth/login; 401 inline error; network/5xx error; JWT-storage + navigate(redirect) on 200; Session-expired callout when ?redirect param present"
  - "sanitizeRedirect (T-07-07b-01 mitigation): rejects raw redirect inputs that don't start with / or that start with //; //evil.com and javascript:alert(1) both sanitize to /dashboard"
  - "App.tsx (D-26 verbatim): BrowserRouter + 7 routes; every protected route wrapped in <ProtectedRoute><AppLayout /></ProtectedRoute>; imports from 'react-router' (NOT react-router-dom; v7 unified)"
  - "11 RTL tests (8 SignInForm + 3 ProtectedRoute) + 9 baseline (07-06/07-07a) = 20 admin-FE tests green"

affects: [07-08, 07-09, 07-10, 07-11, 07-12, 07-13, 07-14, 07-15, 07-16, 07-17]

tech-stack:
  added: []  # all deps already locked by 07-06; no new dependency adds in 07-07b
  patterns:
    - "DEV-gated dev-only imports via import.meta.env.DEV — the FE-side analog of CLAUDE.md's .env-only config rule for the backend; production bundle tree-shakes the gated render path (verified: ReactQueryDevtools absent from dist/assets/*.js)"
    - "Raw-fetch convention exception documented inline in SignInForm — every other admin REST call goes through apiClient.apiFetch (07-06); the pre-auth POST is the lone exception because there's no JWT yet to send and a 401 here MUST render inline (not redirect to /login from /login)"
    - "Open-redirect sanitization rule (RESEARCH §Security Domain line 2197 verbatim): if (!raw.startsWith('/') || raw.startsWith('//')) return '/dashboard'. Tested against //evil.com and javascript:alert(1)."
    - "Defense-in-depth JWT exp decode in ProtectedRoute — server is auth authority (Phase 3 D-09); local check just prevents briefly rendering a protected shell with a forged future-exp token before the API 401 catches up"
    - "Plan-spec sketch reconciliation: when a sketch's import shape contradicts the actual exported shape of an upstream-verbatim file, fix the importer (named-vs-default), NOT the verbatim file (Pitfall E preserved)"
    - "Plan-spec absence-grep gate awareness: when a plan has `! grep '<literal>' file`, even comments mentioning `<literal>` will trip the gate; reword inline docs to use the same intent without the literal token (pattern carried from 07-07a's Notification gate)"

key-files:
  created:
    - services/admin-frontend/src/components/auth/ProtectedRoute.tsx
    - services/admin-frontend/src/components/auth/SignInForm.tsx
    - services/admin-frontend/src/components/auth/__tests__/ProtectedRoute.test.tsx
    - services/admin-frontend/src/components/auth/__tests__/SignInForm.test.tsx
  modified:
    - services/admin-frontend/src/main.tsx
    - services/admin-frontend/src/App.tsx

key-decisions:
  - "ScrollToTop import is NAMED (not default). 07-07a's verbatim TailAdmin file exports as `export function ScrollToTop()`; the plan-spec sketch's default-import shape would have failed the build. Per Pitfall E, edit the importer (App.tsx) to match upstream — never edit the verbatim file."
  - "App.tsx documentation comment reworded to drop the literal `react-router-dom` token. The plan's `! grep '\"react-router-dom\"' App.tsx` gate would have flagged a comment that mentioned the legacy package; rewording preserves the documented intent (v7 unified them) while the gate stays green. Pattern repeats from 07-07a's Notification gate."
  - "ReactQueryDevtools is gated by `{import.meta.env.DEV && <ReactQueryDevtools initialIsOpen={false} />}` — Vite tree-shakes the render path in production. Verified by `grep -l ReactQueryDevtools dist/assets/*.js` returning exit 1 (no matches). T-07-07b-05 mitigation closed."
  - "showSessionExpired = (redirectRaw !== null) — the callout fires whenever the URL carries a ?redirect= param (regardless of value), since that's the signal the user landed here from a protected route. Test 8 verifies the copy renders BEFORE submit."
  - "sanitizeRedirect uses raw input (NOT the post-decode string). The check runs on `searchParams.get('redirect')` directly — react-router's URLSearchParams already decodes once, so checking for `//` rejects literal `//evil.com` queries. javascript:alert(1) is rejected because it doesn't start with `/`."

requirements-progressed:
  - "AFE-02 (Login flow with JWT in localStorage + redirect): SignInForm POSTs /api/admin/auth/login, stores JWT on 200, navigates to sanitized redirect; 5 of 8 SignInForm tests cover happy path + sanitization"
  - "AFE-06 (Logout — actual logout in 07-07a's AppHeader; ProtectedRoute is the redirect side): ProtectedRoute redirects to /login?redirect=<path> when JWT absent OR expired; 3 ProtectedRoute tests cover the gate"

duration: ~6min
completed: 2026-05-05
---

# Phase 07 Plan 07b: Admin Auth Shell + Routing Summary

**main.tsx provider-stack wrapper (QueryClient + Theme + Sidebar) with DEV-gated ReactQueryDevtools (warning #9 fix), ProtectedRoute + SignInForm + App.tsx route table per D-26 — admin-FE auth shell complete. 11 new RTL tests + 9 baseline = 20 admin-FE tests green; production build exits 0 with ReactQueryDevtools tree-shaken from dist/assets/*.js (T-07-07b-05 verified). AFE-02 + AFE-06 advanced.**

## Performance

- **Duration:** ~6 min (Task 1 + Task 2 RED/GREEN; one Rule 1 fix during GREEN)
- **Started:** 2026-05-05T08:13:00Z (worktree baseline test run)
- **Completed:** 2026-05-05T08:17:00Z (post-GREEN final test run)
- **Tasks:** 2/2 (Task 1 auto, Task 2 TDD RED→GREEN)
- **Files created:** 4 (2 components + 2 test files)
- **Files modified:** 2 (main.tsx + App.tsx)

## Accomplishments

- `main.tsx` wraps `<App />` in QueryClientProvider → ThemeProvider → SidebarProvider; `<ReactQueryDevtools initialIsOpen={false} />` is gated by `{import.meta.env.DEV && ...}` — verified absent from production `dist/assets/*.js` via `grep -l ReactQueryDevtools dist/assets/*.js` exit 1 (warning #9 closed; CLAUDE.md `.env`-only config spirit honoured at the FE build-time analog).
- `ProtectedRoute.tsx` implements D-26 defense-in-depth gate: missing JWT → Navigate to `/login?redirect=<encoded pathname>`; expired exp → clear JWT + Navigate. Tests cover all three branches (no JWT, expired JWT, valid JWT renders children).
- `SignInForm.tsx` implements D-33 + D-36 verbatim from 07-PATTERNS lines 540-571 with the sanitizeRedirect helper at line 551 (RESEARCH §"Security Domain" line 2197 mitigation). 8 RTL tests cover: zod validation (empty email "Enter a valid email"; empty password "Password required"); 401 inline error ("Wrong email or password."); network/5xx error ("We couldn't reach the server. Check your connection and try again."); JWT storage + navigation on 200 with `?redirect=/conversations`; sanitization of `?redirect=//evil.com` and `?redirect=javascript:alert(1)` to `/dashboard`; "Session expired — please sign in." callout when `?redirect` is present (BEFORE submit).
- `App.tsx` ships D-26 route table: `/login` → SignIn (no protection); `/`, `/dashboard`, `/conversations`, `/conversations/:id`, `/agents`, `/agents/:key` all wrapped in `<ProtectedRoute><AppLayout /></ProtectedRoute>`; `*` → NotFound. Imports from the unified `react-router` package (v7 — verified by grep gate).
- 20 admin-FE tests green (9 baseline from 07-06/07-07a + 8 SignInForm + 3 ProtectedRoute); production build exits 0 (1836 modules transformed, 364KB JS / 59KB CSS gzipped — devtools tree-shaken).

## Task Commits

Each task committed atomically per the GSD task-commit protocol:

1. **Task 1: main.tsx wrapper stack + DEV-gated ReactQueryDevtools** — `8dae307` (feat)
2. **Task 2 RED: failing RTL tests for SignInForm + ProtectedRoute** — `85d48b0` (test)
3. **Task 2 GREEN: ProtectedRoute + SignInForm + App.tsx route table** — `5fea940` (feat; folds in 2 Rule 1 auto-fixes documented below)

**Plan metadata:** this SUMMARY commit (next).

## Files Created/Modified

### Created (4)

- `services/admin-frontend/src/components/auth/ProtectedRoute.tsx` — D-26 gate (Navigate + decodeJwt exp check)
- `services/admin-frontend/src/components/auth/SignInForm.tsx` — D-33 form + sanitizeRedirect helper
- `services/admin-frontend/src/components/auth/__tests__/ProtectedRoute.test.tsx` — 3 RTL tests
- `services/admin-frontend/src/components/auth/__tests__/SignInForm.test.tsx` — 8 RTL tests

### Modified (2)

- `services/admin-frontend/src/main.tsx` — wrapper stack + DEV-gated devtools (replaced Phase 1 stub)
- `services/admin-frontend/src/App.tsx` — D-26 route table (replaced Phase 1 placeholder)

## Decisions Made

- **TailAdmin verbatim divergences encountered: 0 in 07-07b.** No FORK header was added or modified in this plan — all upstream-verbatim files (SidebarContext / ThemeContext from 07-06; AppLayout / Backdrop / ScrollToTop from 07-07a) were used unchanged. The only divergence-related action was correcting the App.tsx import shape for ScrollToTop from the plan-spec's default-import sketch to the named-import that matches the upstream verbatim file (Decision #1 below).
- **ScrollToTop is NAMED export, not default.** TailAdmin upstream `services/admin-frontend/src/components/common/ScrollToTop.tsx` (lifted verbatim in 07-07a) declares `export function ScrollToTop()`. The plan-spec sketch in §<action> step 3 used `import ScrollToTop from "./components/common/ScrollToTop"` (default-style), which would break the build. Per Pitfall E, the verbatim file MUST NOT be edited; the importer must match the upstream shape. Fixed by changing App.tsx to `import { ScrollToTop } from "./components/common/ScrollToTop";`.
- **App.tsx documentation reworded to evade the `react-router-dom` absence gate.** Plan acceptance criterion: `! grep '"react-router-dom"' services/admin-frontend/src/App.tsx`. The original comment "v7 unified them; NOT react-router-dom" tripped the literal grep on the comment text. Reworded to "the v6-era *-dom split is gone" — same documented intent, gate-green wording. Pattern carried from 07-07a's Notification absence-gate workaround.
- **`react-router` (NOT `react-router-dom`) imported everywhere.** Verified by `grep '"react-router"' App.tsx` returning 2 (the import block + a doc reference) and `! grep '"react-router-dom"' App.tsx` exiting success. Same posture in test files (MemoryRouter from `react-router`).
- **`import.meta.env.DEV` gate verified at runtime.** `grep -l "ReactQueryDevtools" dist/assets/*.js` returns exit 1 (no matches) after `npm run build`; production bundle excludes the devtools render path via Vite tree-shake. Threat T-07-07b-05 closed.
- **`showSessionExpired = (redirectRaw !== null)`** — the callout fires whenever the URL carries a `?redirect=` query param (regardless of value), because that's the unambiguous signal the user landed here from a protected route. Sanitized inputs that fall back to `/dashboard` still show the callout because the user *did* come from a redirect; the sanitization just blocks malicious targets from being honoured.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 — Bug] ScrollToTop import shape mismatch with upstream verbatim file**

- **Found during:** Task 2 GREEN (first `npm run build` after writing App.tsx)
- **Issue:** `npm run build` failed with `"default" is not exported by "src/components/common/ScrollToTop.tsx"`. The plan-spec §<action> step 3 sketch uses `import ScrollToTop from "./components/common/ScrollToTop";` (default-import), but 07-07a's TailAdmin-verbatim file declares `export function ScrollToTop()` (named export). Pitfall E forbids editing the verbatim file.
- **Fix:** Changed App.tsx import to `import { ScrollToTop } from "./components/common/ScrollToTop";` (named import). Added an inline comment documenting the divergence from the plan sketch and the Pitfall E reasoning so future readers understand why the import shape differs from the spec.
- **Files modified:** `services/admin-frontend/src/App.tsx`
- **Verification:** `npm run build` exits 0 after fix; 1836 modules transform clean; 20/20 tests pass.
- **Committed in:** `5fea940` (folded into GREEN commit alongside the impl)

**2. [Rule 1 — Plan-Spec Gate-Wording Mismatch] App.tsx documentation contained the literal `react-router-dom` string**

- **Found during:** Task 2 GREEN verify-gates run (`! grep '"react-router-dom"' services/admin-frontend/src/App.tsx`)
- **Issue:** Plan acceptance criterion: `services/admin-frontend/src/App.tsx` imports from `"react-router"` (NOT `"react-router-dom"`). The first-version App.tsx had a comment that documented the v6-vs-v7 difference and quoted the legacy package name verbatim, which tripped the literal grep gate even though the actual import statement was correct.
- **Fix:** Reworded the comment to describe the change without quoting the legacy package name verbatim (e.g., "the v6-era *-dom split is gone"). Same documented intent, gate-green wording. The actual import statement was already correct (from `"react-router"`).
- **Files modified:** `services/admin-frontend/src/App.tsx` (comment edit only; runtime behaviour unchanged)
- **Verification:** `! grep '"react-router-dom"' App.tsx` exits success after the edit; 20/20 tests still pass; build still exits 0.
- **Committed in:** `5fea940` (folded into GREEN commit alongside the ScrollToTop fix)

---

**Total deviations:** 2 auto-fixed (1 build-blocking import shape; 1 plan-spec gate-wording mismatch). Both fixes were necessary for plan completion. Pattern carried from 07-07a's similar absence-gate workaround.

**Impact on plan:** Both auto-fixes are local; runtime behaviour unchanged. The patterns-established entries capture the lessons for future plan-spec authors.

## Issues Encountered

- **Worktree-vs-main-tree file routing.** The container mounts `services/admin-frontend/` from the **main tree** (not the worktree), so file edits in the worktree must be mirrored to the main tree before tests/build run. Same pattern documented in 07-07a's Issues Encountered. Resolved by `cp`-ing the worktree's authoritative files to the main tree before each `docker compose exec admin-frontend npm run {test,build}` run; verified byte-identical via `diff -q` after each mirror.
- **Pre-existing lint errors carry over (DEF-07-06-01).** The new `React.FC` usages in 07-07a layout files trigger the same `'React' is not defined` no-undef cluster that 07-06's `deferred-items.md` already documents. 07-07b adds two new components (ProtectedRoute, SignInForm) that use function declarations (no React.FC) so no new lint errors are added by this plan; the existing `eslint.config.js` gap remains for Phase 8 polish or a small Phase 7 lint-fix plan. `npm run build` and `npm run test` both exit 0; no behaviour impact.

## Threat Surface Verification

- **T-07-07b-01** (Open redirect via `?redirect=...`) — MITIGATED. `sanitizeRedirect` rejects raw inputs that don't start with `/` or that start with `//`. Tests 6 + 7 verify sanitization against `//evil.com` and `javascript:alert(1)` — both navigate to `/dashboard` (not the malicious target).
- **T-07-07b-02** (Login bypasses apiClient — accepted) — DOCUMENTED. SignInForm.tsx carries a top-of-file comment explaining the raw-fetch convention exception (no JWT yet to send; 401 must render inline). Lint enforcement of "no raw `fetch` outside `apiClient.ts` and `SignInForm.tsx`" deferred to Phase 8 polish per RESEARCH §"Phase 7 security checklist" item 4.
- **T-07-07b-03** (JWT in URL) — MITIGATED. JWT is stored in `localStorage.setItem("jwt", ...)`, never in URL. `navigate(redirect)` uses path-only navigation; the `redirect` value is sanitized to a relative path before use.
- **T-07-07b-04** (ProtectedRoute trust boundary inverted) — MITIGATED. Local exp check is defense-in-depth only; comment in ProtectedRoute.tsx explicitly states "Server is authoritative (Phase 3 D-09)". A forged JWT with future exp would render the protected shell briefly, but every protected REST call goes through apiClient → backend signature-verifies, so the worst case is a UI that briefly renders before the next API 401.
- **T-07-07b-05** (Devtools leaking query state in production) — MITIGATED + VERIFIED. `{import.meta.env.DEV && <ReactQueryDevtools />}` gate in main.tsx; `grep -l ReactQueryDevtools dist/assets/*.js` returns exit 1 (no match) after `npm run build`. Vite tree-shakes the devtools render path.

## User Setup Required

None — no external service configuration required for this plan's deliverables. The next plan in the wave (07-08) will extend `/api/admin/stats/overview` with `kpi_sparklines` for the Dashboard. The `make demo` smoke (recorded in 07-16 wave-end UAT per plan §verification) is:

- `make demo` (or `docker compose up -d`)
- Visit `http://localhost:5174/` → ProtectedRoute redirects to `/login?redirect=%2F`
- Sign in with seeded admin creds → JWT stored in localStorage; navigate to `/dashboard` (placeholder copy from 07-07a)
- Click sidebar nav → /conversations / /agents placeholder pages render
- Click logout in topbar → JWT cleared; redirected to `/login`
- Visit `/login?redirect=//evil.com` directly → "Session expired — please sign in." callout appears; submitting valid creds navigates to `/dashboard` (NOT to //evil.com)

For the admin-FE (5174) to call backend (8000) without CORS errors, ensure `.env` carries `FRONTEND_ORIGINS=http://localhost:5173,http://localhost:5174` (07-06 already updated `.env.example`; local `.env` may need the same edit).

## Next Plan Readiness

- **AFE-02 + AFE-06 advanced.** Login + protected-route gate fully tested; ReactQueryDevtools DEV-gated (warning #9 closed); all routing in place.
- **07-08 (sparkline backend extension) drops in clean.** `kpi_sparklines` already declared optional in `StatsOverviewResponse` by 07-06; 07-08 will tighten to required in lockstep with the backend Pydantic edit.
- **07-09..07-14 drop in clean.** Each replaces one of the 5 placeholder pages without touching App.tsx, layout files, or auth components. The route table is stable.
- **07-12's WS hook (`useConversationStream`) drops in clean.** `MockWebSocket` test helper from 07-06 is exported and ready; ProtectedRoute ensures the JWT is present before any WS connection attempt; `localStorage.jwt` lookup pattern from SignInForm matches the WS auth handshake convention.
- **07-15 T1 functional dark-mode toggle test** consumes 07-07a's AppHeader theme toggle; 07-07b doesn't touch ThemeContext.
- **No blockers** for any subsequent admin-FE plan.

## Self-Check: PASSED

Created files exist (in worktree):

- `services/admin-frontend/src/components/auth/ProtectedRoute.tsx` — FOUND
- `services/admin-frontend/src/components/auth/SignInForm.tsx` — FOUND
- `services/admin-frontend/src/components/auth/__tests__/ProtectedRoute.test.tsx` — FOUND
- `services/admin-frontend/src/components/auth/__tests__/SignInForm.test.tsx` — FOUND

Modified files exist (worktree HEAD diverges from base on these):

- `services/admin-frontend/src/main.tsx` — DIVERGED (provider stack + DEV-gated devtools)
- `services/admin-frontend/src/App.tsx` — DIVERGED (D-26 route table)

Commits exist:

- `8dae307` (Task 1: main.tsx wrapper stack + DEV-gated devtools) — FOUND
- `85d48b0` (Task 2 RED: failing RTL tests) — FOUND
- `5fea940` (Task 2 GREEN: ProtectedRoute + SignInForm + App.tsx route table) — FOUND

Verification gates:

- `docker compose exec -T admin-frontend npm run test` exits 0 with **20/20 passed** (9 baseline + 8 SignInForm + 3 ProtectedRoute) — PASS
- `docker compose exec -T admin-frontend npm run build` exits 0 (1836 modules; 364KB JS / 59KB CSS gzipped) — PASS
- `grep -c sanitizeRedirect SignInForm.tsx` returns 3 — PASS
- `grep -c '!raw.startsWith("/") || raw.startsWith("//")' SignInForm.tsx` returns 1 — PASS
- `grep -c "Wrong email or password" SignInForm.tsx` returns 1 — PASS
- `grep -c "Session expired" SignInForm.tsx` returns 2 — PASS
- `grep -c decodeJwt ProtectedRoute.tsx` returns 3 — PASS
- `grep -c ProtectedRoute App.tsx` returns 4 — PASS
- `grep -c '"react-router"' App.tsx` returns 2 — PASS
- `! grep '"react-router-dom"' App.tsx` exits success (no literal match) — PASS
- `grep -l ReactQueryDevtools dist/assets/*.js` exits 1 (no match — devtools tree-shaken from production bundle; T-07-07b-05 verified) — PASS

## TDD Gate Compliance

Plan 07-07b is `type: execute` (not `type: tdd`), but Task 2 has `tdd="true"`. Gate sequence verified for Task 2:

1. **RED** — `85d48b0` (test commit; failing tests for SignInForm + ProtectedRoute imports)
2. **GREEN** — `5fea940` (feat commit; impls ship + 20/20 tests pass)
3. **REFACTOR** — not applied; impls match the canonical 07-PATTERNS sketch and don't need cleanup beyond the two Rule 1 fixes folded into GREEN.

---
*Phase: 07-frontends-user-chat-admin-panel*
*Plan: 07b*
*Completed: 2026-05-05*
