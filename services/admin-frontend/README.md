# AgentKit — Admin Frontend (Vite + React 19 + Tailwind v4 + TailAdmin)

Forked from
[TailAdmin/free-react-tailwind-admin-dashboard](https://github.com/TailAdmin/free-react-tailwind-admin-dashboard)
(free MIT only — Pitfall #25 / D-39 / Assumption A5; SHA pinned at fork
time in `07-06-SUMMARY.md`). Carries TailAdmin's `AppLayout`,
`SidebarContext`, `ThemeContext`, `Backdrop`, and the `@theme` block
verbatim with the trims documented in
`.planning/phases/07-frontends-user-chat-admin-panel/07-RESEARCH.md` §2.

## Pages

- **`/login`** — `SignInForm` (react-hook-form + zod; AFE-02)
- **`/dashboard`** — KPI tiles + 4 Recharts charts + range/granularity dropdown (DASH-01..06)
- **`/conversations`** — TanStack Table + filter chips + URL state (CONV-01..03)
- **`/conversations/:id`** — Two-card detail with right-pane swap (D-09) + Live mode WS (CONV-04..10)
- **`/agents`** — TanStack Table of 4 agents (AGNT-01)
- **`/agents/:key`** — Edit page with CodeMirror + dirty guard + nav-away confirm (AGNT-02..04)

## Environment

Before running `make dev-admin-frontend`, copy the example file:

```sh
cd services/admin-frontend && cp .env.example .env
```

Vite reads `VITE_*` from the per-service `.env` (NOT the repo-root `.env`,
which only feeds docker-compose). Without this step, `VITE_BACKEND_URL`
is `undefined` and admin login posts to `/undefined/api/admin/auth/login`
— the form hangs forever on "Signing in..." (Phase 7.1 Gap 1).

| Name | Where it points |
|------|-----------------|
| `VITE_BACKEND_URL` | Backend origin. **Default `` (empty)** routes through Vite's `/api` proxy (recommended in dev — see "Why the Vite proxy?" below). Set to `http://localhost:8000` for explicit-URL mode (production-style); same value as user FE. |

The backend's `FRONTEND_ORIGINS` must include `http://localhost:5174`
when running in explicit-URL mode (added in `.env.example` Phase 7).
Pitfall G — without this, the Login flow hits a CORS preflight failure.
The default Vite-proxy mode (empty `VITE_BACKEND_URL`) sidesteps CORS
entirely because the browser sees a same-origin `/api/*` request.

### Why the Vite proxy?

`vite.config.ts` ships a `/api` proxy (`target: http://backend:8000`).
Setting `VITE_BACKEND_URL=` (empty) makes the browser hit
`localhost:5174/api/*` same-origin, and Vite forwards via the docker
bridge — sidestepping (a) Docker Desktop's intermittent host-port
forwarding bug on macOS for POST traffic and (b) CORS preflights in
dev. Phase 8 will retire this dance with a production nginx reverse
proxy (`make demo` profile).

## Make targets (run from repo root)

| Target | What it does |
|--------|--------------|
| `make dev-admin-frontend` | Bring up only this service with hot-reload |
| `make build-admin-frontend` | Production Vite build inside the container |
| `make lint-admin-frontend` | ESLint (max-warnings 0) |
| `make fmt-admin-frontend` | Prettier write |
| `make test-admin-frontend` | Vitest run (full suite; ~30s; D-03 / D-42) |

Per Phase 1 D-08, all targets execute via `docker compose exec -T
admin-frontend …` — the container is the canonical environment.

## What's intentionally NOT here

- **No Pro components** from TailAdmin (D-39 / Pitfall #25 — free MIT only).
- **No shared design tokens / no shared component library** with the
  user FE (D-08).
- **No dropping out of TanStack Query into local state** for cache-driven
  pages — `useConversationStream` writes only via `setQueryData`
  (Pitfall #15 mitigation; encoded in `useConversationStream.test.tsx`).
- **No Live / Reconnecting badge** during WS reconnect (D-11 — silent).
- **No 'Notifications' / 'Search' / 'SignUp'** entries from upstream
  TailAdmin (FORK comments document the trims; Pitfall E mitigation).

## Tests

- `apiClient.test.ts` — Bearer header, 401 redirect
- `jwt.test.ts` — payload decode (no signature)
- `SignInForm.test.tsx` — validation, 401, redirect sanitization
- `ProtectedRoute.test.tsx` — JWT presence + exp decode
- `AppLayout.test.tsx` — sidebar nav links + responsive
- `KpiTile.test.tsx` — D-25 colour rule
- `RangeGranularityDropdown.test.tsx` — preset selection + onChange
- `DashboardPage.test.tsx` — query + range + error states
- `useFiltersUrl.test.tsx` — URL state hook
- `FilterChip.test.tsx` — chip dismiss aria-label
- `ConversationsListPage.test.tsx` — filter / chip / pagination / row click
- `ToolCallCard.test.tsx` — D-12 collapsible + XSS guard
- `ConversationDetailPage.test.tsx` — two-card + right-pane swap
- `useConversationStream.test.tsx` — Pitfall #15 mitigation (5 invariants)
- `AgentsListPage.test.tsx` — list + click → edit
- `AgentEditPage.test.tsx` — dirty guard + 422 + toast + nav-away
- `suite-shape.test.ts` — regression guard for the test-file inventory

Total: 90+ tests covering 28 of the 34 Phase 7 admin requirements (the
remaining 6 — UFE-* and AGNT-05 manual — are owned by the user FE wave
and the manual UAT step in 07-15).
