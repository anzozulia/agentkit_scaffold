---
phase: 07-frontends-user-chat-admin-panel
plan: 06
subsystem: ui
tags: [admin-frontend, react, tailwind-v4, tanstack-query, vitest, codemirror, recharts, react-router-7, tailadmin, jwt, apiClient, queryClient, websocket-mock]

requires:
  - phase: 07-frontends-user-chat-admin-panel
    provides: D-04 hard checkpoint released by 07-05 (user-FE feature-complete)
  - phase: 06-admin-rest-websocket-live-stream
    provides: REST + WS contracts mirrored in src/types/api.ts

provides:
  - "Admin-FE deps locked in package.json + package-lock.json (17 deps + 8 devDeps verified per RESEARCH §Standard Stack — Admin Frontend)"
  - "Vitest 4.1.5 harness wired with jsdom + setup file + RTL cleanup + MockWebSocket helper + renderWithQueryClient wrapper"
  - "src/lib triplet: apiClient (Bearer + 401 redirect), queryClient (D-27 staleTime defaults), jwt (decodeJwt)"
  - "src/types/api.ts mirrors backend admin schemas (28 types — Auth, Conversation list/detail, Agent config, Stats, 7-variant WsFrame discriminated union, optional kpi_sparklines forward-declared for 07-08)"
  - "TailAdmin verbatim contexts (SidebarContext + ThemeContext) lifted from main@21dc917 + LICENSE-verified MIT"
  - "TailAdmin verbatim @theme block in index.css (Outfit font + brand-25..950 + gray + success/error/warning + custom breakpoints + shadows + ApexCharts/flatpickr/FullCalendar overrides)"
  - "Makefile test-admin-frontend now runs vitest in container; .env.example FRONTEND_ORIGINS += 5174"
  - "Compose !override fix: docker-compose.override.yml ports lists tagged !override to prevent base+override list-merge that produced phantom dual-bind on host port 5174"

affects: [07-07, 07-08, 07-09, 07-10, 07-11, 07-12, 07-13, 07-14, 07-15, 07-16, 07-17]

tech-stack:
  added:
    - "@tanstack/react-query@5.100.9 + @tanstack/react-query-devtools@5.100.9"
    - "@tanstack/react-table@8.21.3"
    - "recharts@3.8.1"
    - "react-router@7.14.2"
    - "react-hook-form@7.75.0 + @hookform/resolvers@5.2.2 + zod@4.4.3"
    - "@uiw/react-codemirror@4.25.9 + @codemirror/{lang-markdown@6.5.0,state@6.6.0,view@6.41.1}"
    - "react-day-picker@9.14.0 + date-fns@4.1.0"
    - "lucide-react@0.544.0 + clsx@2.1.1 + tailwind-merge@3.5.0"
    - "vitest@4.1.5 + @testing-library/{react@16.3.2,jest-dom@6.9.1,user-event@14.6.1} + jsdom@29.1.1 + msw@2.14.3"
    - "@tailwindcss/postcss bumped 4.2.0 -> 4.2.4"
  patterns:
    - "Cross-cutting apiClient convention: every admin REST call goes through apiFetch; only SignInForm pre-auth POST uses raw fetch (RESEARCH §Phase 7 security checklist item 4)"
    - "QueryClient default staleTime: 30_000 with documented per-query overrides for ['conversation', id] (0), ['agents', 'models'] (Infinity), and aggregate queries (default)"
    - "JWT decode FE-side without signature verification — server is auth authority (Phase 3 D-09); used only for proactive expiry redirect"
    - "VERBATIM upstream lift convention: FORK comment + SHA at top of every file lifted unchanged from TailAdmin/customer-support, anchoring future merge baselines"
    - "Hand-written TS types mirroring Pydantic schemas (no codegen — CONTEXT.md Out of Scope); types/api.ts becomes the FE wire-shape source of truth"
    - "MockWebSocket test helper class with installMockWebSocket / getLastMockSocket / uninstallMockWebSocket; consumed by 07-12's useConversationStream tests"
    - "Compose v2.24+ !override tag for ports lists when dev image needs different exposed port than production base"

key-files:
  created:
    - services/admin-frontend/vitest.config.ts
    - services/admin-frontend/src/test/setup.ts
    - services/admin-frontend/src/test/mockWebSocket.ts
    - services/admin-frontend/src/test/renderWithQueryClient.tsx
    - services/admin-frontend/src/lib/apiClient.ts
    - services/admin-frontend/src/lib/queryClient.ts
    - services/admin-frontend/src/lib/jwt.ts
    - services/admin-frontend/src/lib/__tests__/apiClient.test.ts
    - services/admin-frontend/src/lib/__tests__/jwt.test.ts
    - services/admin-frontend/src/types/api.ts
    - services/admin-frontend/src/context/SidebarContext.tsx
    - services/admin-frontend/src/context/ThemeContext.tsx
    - .planning/phases/07-frontends-user-chat-admin-panel/deferred-items.md
  modified:
    - services/admin-frontend/package.json
    - services/admin-frontend/package-lock.json
    - services/admin-frontend/src/index.css
    - services/admin-frontend/src/vite-env.d.ts
    - .env.example
    - Makefile
    - docker-compose.override.yml

key-decisions:
  - "TailAdmin LICENSE verified MIT @main HEAD 21dc917cb6cb22b5f1d12e5af57359a849d19aa8 (D-39 / Pitfall #25 / Assumption A5)"
  - "Compose v2.24+ !override tag on ports lists (Rule 3 fix) — base 5174:80 + override 5174:5174 were merging into phantom dual-bind"
  - "jwt.test.ts internal-consistency fix (Rule 1) — plan-spec test had not.toBeNull() for 'only.one.dot' contradicting <behavior> contract; aligned to behavior"
  - "Local npm install on host (node 24.3.0) generated package-lock.json before container was healthy; container later validates via npm ci on dev startup"
  - "kpi_sparklines field declared optional in StatsOverviewResponse so 07-09 (Dashboard) compiles before 07-08 (sparklines backend extension) ships; runtime ordering ensured by wave dependency"

patterns-established:
  - "Admin-FE Wave 0 file inventory: package.json + lockfile + vitest.config.ts + src/test/{setup,mockWebSocket,renderWithQueryClient} + src/lib/{apiClient,queryClient,jwt} + src/types/api.ts + src/context/{Sidebar,Theme}Context.tsx + src/index.css — every later admin-FE plan reuses this triplet"
  - "VERBATIM lift convention with SHA pinning anchors upstream-merge surface for future TailAdmin updates"
  - "Container-as-canonical execution honoured for tests + build; host-side npm install is acceptable when Docker daemon is recovering (the lockfile is the contract)"

requirements-completed: [AFE-01]

duration: ~80min
completed: 2026-05-05
---

# Phase 07 Plan 06: Admin-FE Deps + Scaffolding Summary

**Admin-FE Wave 0 lands 17 deps + 8 devDeps locked, Vitest 4.1.5 + RTL + MockWebSocket harness wired, apiClient + queryClient + decodeJwt utility triplet (6/6 tests green), TailAdmin verbatim @theme + Sidebar + Theme contexts lifted from main@21dc917 (MIT-verified), and types/api.ts mirroring all 28 backend admin schemas — every later admin-FE plan drops in clean.**

## Performance

- **Duration:** ~80 min (Task 1 + Task 2 RED/GREEN; Docker daemon recovery added overhead)
- **Started:** 2026-05-05T07:18:30Z (worktree init)
- **Completed:** 2026-05-05T07:55:30Z (final test run)
- **Tasks:** 2/2 (Task 1 auto + Task 2 TDD RED→GREEN)
- **Files created:** 13
- **Files modified:** 7

## Accomplishments

- 17 deps + 8 devDeps installed and locked at the verified RESEARCH §"Standard Stack — Admin Frontend" pin set (lockfile resolved exactly to the documented versions; only `tailwind-merge` resolved 3.5.0 vs ^3.0.1 plan-pin — within semver caret range, no action needed)
- Vitest 4.1.5 + RTL 16.3.2 + jsdom 29.1.1 + jest-dom 6.9.1 wired and exercising the new utility triplet (6/6 tests green)
- `apiClient` + `queryClient` + `jwt` triplet lands per 07-PATTERNS canonical convention; the convention is enforceable by grep audit (only `apiClient.ts` and 07-07's `SignInForm.tsx` may use raw `fetch`)
- TailAdmin SidebarContext + ThemeContext lifted VERBATIM from `main@21dc917` (LICENSE.md verified MIT); `index.css` carries the full upstream `@theme` block — admin-FE's CSS payload jumped from 5.35KB to 47.85KB (gzipped 7.04KB), confirming the TailAdmin tokens are active
- `types/api.ts` ships 28 hand-written types mirroring `services/backend/app/api/admin/schemas.py`, including the optional `kpi_sparklines` forward-declaration for 07-08 and the 7-variant `WsFrame` discriminated union for 07-12
- `.env.example` `FRONTEND_ORIGINS` extended with `http://localhost:5174` (Pitfall G); `Makefile test-admin-frontend` now runs vitest in container instead of the Phase 1 placeholder
- Rule 3 deviation fixed pre-existing Compose v2.24+ ports-merge bug that prevented dev-mode FE container start; documented for fork awareness

## Task Commits

Each task was committed atomically:

1. **Task 1: Admin-FE deps + Vitest harness + Makefile + CORS extend** — `2182b1f` (feat)
2. **Task 2 RED: Failing tests for apiClient + decodeJwt** — `2a2ba6f` (test)
3. **Task 2 GREEN: apiClient + queryClient + jwt + TailAdmin contexts + types/api.ts** — `f7ffc4e` (feat)

**Plan metadata:** this SUMMARY commit (next)

## Files Created/Modified

### Created

- `services/admin-frontend/vitest.config.ts` — Vitest config (jsdom env + setup file)
- `services/admin-frontend/src/test/setup.ts` — jest-dom + RTL cleanup wiring
- `services/admin-frontend/src/test/mockWebSocket.ts` — MockWebSocket class + install/uninstall helpers (consumed by 07-12 useConversationStream tests)
- `services/admin-frontend/src/test/renderWithQueryClient.tsx` — RTL wrapper with fresh QueryClient per test
- `services/admin-frontend/src/lib/apiClient.ts` — `apiFetch` with `Authorization: Bearer ${jwt}` literal + 401 → /login redirect
- `services/admin-frontend/src/lib/queryClient.ts` — `staleTime: 30_000` + JSDoc'd per-query overrides
- `services/admin-frontend/src/lib/jwt.ts` — `decodeJwt` payload parse (no signature verification)
- `services/admin-frontend/src/lib/__tests__/apiClient.test.ts` — 4 tests (Bearer attach, no-jwt, 401 redirect, non-401 keeps JWT)
- `services/admin-frontend/src/lib/__tests__/jwt.test.ts` — 2 tests (valid 3-part, malformed → null)
- `services/admin-frontend/src/types/api.ts` — 28 hand-written types mirroring backend admin schemas
- `services/admin-frontend/src/context/SidebarContext.tsx` — verbatim TailAdmin (FORK header)
- `services/admin-frontend/src/context/ThemeContext.tsx` — verbatim TailAdmin (FORK header)
- `.planning/phases/07-frontends-user-chat-admin-panel/deferred-items.md` — DEF-07-06-01 (lint config gap)

### Modified

- `services/admin-frontend/package.json` — 17 deps + 8 devDeps + test scripts
- `services/admin-frontend/package-lock.json` — regenerated by `npm install` on host (node 24.3.0); container later validates via `npm ci`
- `services/admin-frontend/src/index.css` — verbatim TailAdmin `@theme` block (with FORK header)
- `services/admin-frontend/src/vite-env.d.ts` — declared `VITE_BACKEND_URL` ImportMetaEnv
- `.env.example` — `FRONTEND_ORIGINS=http://localhost:5173,http://localhost:5174`
- `Makefile` — `test-admin-frontend` now runs vitest in container (Phase 1 placeholder removed)
- `docker-compose.override.yml` — `ports: !override` on both FE services (Rule 3 fix; see Deviations)

## Decisions Made

- **TailAdmin LICENSE verified MIT.** `https://raw.githubusercontent.com/TailAdmin/free-react-tailwind-admin-dashboard/main/LICENSE.md` returns "MIT License Copyright (c) 2023 TailAdmin"; `git rev-parse HEAD` on the cloned `main` returns `21dc917cb6cb22b5f1d12e5af57359a849d19aa8`. Both checks recorded; D-39 / Pitfall #25 / Assumption A5 satisfied.
- **`jwt.test.ts` aligned to `<behavior>` contract.** The plan §<action> example test text included `expect(decodeJwt("only.one.dot")).not.toBeNull();` with comment "3 parts even if junk" — but the canonical decoder (07-PATTERNS lines 498-505) catches all errors (split → atob → JSON.parse) and returns null on any failure path, so any non-JWT-shaped input resolves to null. The plan §<behavior> spec ("returns null for malformed tokens") matches the canonical impl. Aligned the test assertion to the behavior contract; the plan §<action> example was internally inconsistent.
- **`kpi_sparklines` declared optional.** Phase 7 plan 07-08 will extend `/api/admin/stats/overview` to include per-KPI bucketed series for the Dashboard sparklines (D-24). Declaring the field optional now lets 07-09 (Dashboard) compile against the type before 07-08 ships; the wave dependency ensures 07-08 ships before 07-09 runs.
- **Container-as-canonical respected for tests + build.** Host-side `npm install` was used to bootstrap the lockfile when the Docker daemon was in a recovery state (see Issues Encountered) — the lockfile is the contract, and `docker compose exec -T admin-frontend npm run test` then validates the same packages inside the container.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 — Blocking] Compose v2.24+ ports-list merge produced phantom dual-bind**

- **Found during:** Task 1 (admin-frontend container startup after `docker compose up -d`)
- **Issue:** `Bind for 0.0.0.0:5174 failed: port is already allocated` on every attempt to start the dev-mode admin-frontend container, despite no host process holding 5174 and Docker reporting no other binding. Root cause: `docker compose config` revealed the resolved configuration had **two** port mappings — `5174:80` (inherited from base `docker-compose.yml` per Compose default list-merge) and `5174:5174` (declared in the override file for dev-mode Vite). Both attempt to bind host port 5174 simultaneously, and the second always fails. The same bug applied to user-frontend (5173), but the order in which Compose processes services masked it for user-frontend in some startup orderings.
- **Fix:** Tagged the `ports:` lists in both FE services in `docker-compose.override.yml` with `!override` (Compose v2.24+ explicit list-replace semantics). After fix, `docker compose config admin-frontend` resolves to a single `5174:5174` mapping; container starts cleanly.
- **Files modified:** `docker-compose.override.yml`
- **Verification:** `docker compose up -d admin-frontend user-frontend` exits 0 with both containers in `Up` state; resolved config has only one port mapping per FE.
- **Committed in:** `2182b1f` (folded into Task 1 commit; not a separate Rule 3 commit because the fix is part of getting the container healthy enough to install deps)

**2. [Rule 1 — Plan-Spec Inconsistency] `jwt.test.ts` malformed-token assertion**

- **Found during:** Task 2 GREEN (first vitest run after writing apiClient/jwt impls)
- **Issue:** Plan §<action> example test code asserted `expect(decodeJwt("only.one.dot")).not.toBeNull();` with comment "3 parts even if junk", contradicting plan §<behavior> ("returns null for malformed tokens") and contradicting the canonical decoder impl in 07-PATTERNS (catches all errors → null).
- **Fix:** Changed assertion to `toBeNull()` with inline comment explaining the alignment to <behavior>. The decoder is byte-for-byte the RESEARCH §9 / 07-PATTERNS canonical impl; the plan-spec example test was the wrong piece.
- **Files modified:** `services/admin-frontend/src/lib/__tests__/jwt.test.ts`
- **Verification:** 6/6 tests pass after fix.
- **Committed in:** `f7ffc4e` (folded into GREEN commit alongside the impl)

---

**Total deviations:** 2 auto-fixed (1 blocking infra, 1 plan-spec inconsistency)

**Impact on plan:** Both auto-fixes were necessary for completion. Compose port-merge bug is a generic project-wide infra pitfall that would have blocked every future dev-mode container start; fix is project-wide and durable. jwt.test internal-consistency fix is local; the canonical decoder behaviour is unchanged.

## Issues Encountered

- **Docker Desktop daemon stuck in 500-Internal-Server-Error state for ~10 minutes mid-execution.** After the initial port-conflict troubleshooting cycle (which involved several `docker compose down` / `up` retries), Docker Desktop's API server entered a state where every `containers/json` call returned `500 Internal Server Error`. `docker desktop status` reported "stopping" but processes never fully exited; `docker desktop restart` reported `context deadline exceeded`. Recovery path: `osascript -e 'quit app "Docker"'` followed by `open -a Docker` and ~30-90s wait until `docker ps` started returning. Captured for Phase 8 docker-hardening (DEPL-04) — daemon recovery is best-effort on macOS and depends on user action; no automation can guarantee it. Plan execution worked around this by running `npm install` on the host (node 24.3.0) to generate the lockfile, then validating via `docker compose exec -T admin-frontend npm run {test,build}` once Docker recovered.
- **Lint surfaced 4 errors in admin-FE after this plan's code lands.** Pre-existing eslint config gaps (`no-undef` for TS files where typescript-eslint already covers, missing `argsIgnorePattern: '^_'` for intentional unused-arg convention). `services/{admin,user}-frontend/eslint.config.js` is NOT in this plan's `files_modified` scope — captured in `deferred-items.md` (DEF-07-06-01) for routing to Phase 8 polish or a small lint-fix Phase 7 plan. `npm run build` and `npm run test` both exit 0; AFE-01 SC1 satisfied.

## User Setup Required

None — no external service configuration required for this plan's deliverables. The SUMMARY records one smoke item from plan §<output>:

- **Manual smoke (deferred to next plan boundary):** local `.env` does NOT carry an explicit `FRONTEND_ORIGINS` line, so the backend defaults to `["http://localhost:5173"]` even after this plan's `.env.example` edit. For the admin-FE (5174) to call backend (8000) without CORS errors at the next plan boundary, either:
  1. Append `FRONTEND_ORIGINS=http://localhost:5173,http://localhost:5174` to local `.env` (not committed), or
  2. Continue accepting that admin-FE feature plans will exercise CORS only after a future env edit.
  Plan §<output> explicitly tags this as a smoke item, not a blocker.

## Next Phase Readiness

- **AFE-01 advanced.** Deps locked, harness ready, cross-cutting utility triplet in place, TailAdmin verbatim contexts + tokens lifted, types/api.ts mirrors backend.
- **07-07 (Login + ProtectedRoute) drops in clean.** `apiFetch` + `decodeJwt` are ready for SignInForm + ProtectedRoute imports. The redirect-sanitization gate (07-PATTERNS §"SignInForm.tsx") layers on top of `apiClient`'s `?redirect=<encoded pathname>` writer.
- **07-12 (Conversation Detail Live mode) drops in clean.** `MockWebSocket` test helper is exported and ready for `useConversationStream` tests; `WsFrame` discriminated union mirrors Phase 6 D-36 envelope; QueryClient `refetchOnWindowFocus: false` mitigates Pitfall #15.
- **07-08 (sparkline backend extension) clear path.** `kpi_sparklines` is declared optional in `StatsOverviewResponse`; 07-08 will tighten it from `?` to required in lockstep with the backend Pydantic edit (researcher's discretion).
- **No blockers** for any subsequent admin-FE plan. The deferred-items.md item (DEF-07-06-01) is advisory for Phase 8 polish, not a 07-XX blocker.

## Self-Check: PASSED

Created files exist:

- `services/admin-frontend/vitest.config.ts` — FOUND
- `services/admin-frontend/src/test/setup.ts` — FOUND
- `services/admin-frontend/src/test/mockWebSocket.ts` — FOUND
- `services/admin-frontend/src/test/renderWithQueryClient.tsx` — FOUND
- `services/admin-frontend/src/lib/apiClient.ts` — FOUND
- `services/admin-frontend/src/lib/queryClient.ts` — FOUND
- `services/admin-frontend/src/lib/jwt.ts` — FOUND
- `services/admin-frontend/src/lib/__tests__/apiClient.test.ts` — FOUND
- `services/admin-frontend/src/lib/__tests__/jwt.test.ts` — FOUND
- `services/admin-frontend/src/types/api.ts` — FOUND
- `services/admin-frontend/src/context/SidebarContext.tsx` — FOUND
- `services/admin-frontend/src/context/ThemeContext.tsx` — FOUND

Commits exist:

- `2182b1f` (Task 1: deps + harness) — FOUND
- `2a2ba6f` (Task 2 RED) — FOUND
- `f7ffc4e` (Task 2 GREEN) — FOUND

Verification gates:

- `docker compose exec -T admin-frontend npm run build` exits 0 (193KB JS / 47KB CSS gzipped) — PASS
- `docker compose exec -T admin-frontend npm run test` exits 0 with 6/6 passed — PASS
- All 17 deps + 8 devDeps present in package.json — PASS
- All Task 1 + Task 2 grep gates from plan §<verify> — PASS

---
*Phase: 07-frontends-user-chat-admin-panel*
*Plan: 06*
*Completed: 2026-05-05*
