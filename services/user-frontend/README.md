# AgentKit — User Frontend (Vite + React 19 + Tailwind 3.4 + ChatKit)

Forked from
[openai/openai-chatkit-advanced-samples/examples/customer-support](https://github.com/openai/openai-chatkit-advanced-samples/tree/main/examples/customer-support)
(pinned at fork time — see `07-01-SUMMARY.md` for the exact SHA). Carries the
customer-support sample's `<ChatKitPanel>`, `useColorScheme`, and `ThemeToggle`
verbatim with the trims documented in
`.planning/phases/07-frontends-user-chat-admin-panel/07-RESEARCH.md` §1.

Tailwind major pinned to **v3.4** (Pitfall #24 — admin-frontend uses v4; do not
mix these in one app).

## What's here

- **`src/App.tsx`** — switches between the pre-chat name screen and the ChatKit
  panel based on `useChatSession.name` (UFE-04 401 → re-prompt).
- **`src/components/PreChatNameScreen.tsx`** — D-20 centered card; D-21 trim
  1-50 chars Unicode-safe validation; UI-SPEC greeting copy.
- **`src/components/ChatKitPanel.tsx`** — `useChatKit` self-hosted mount; Phase
  4 D-08 attachment allowlist (PNG / JPEG / WEBP / PDF, 25 MB cap).
- **`src/components/BrandMark.tsx`** — `lucide:Bot` + "AgentKit" wordmark
  (D-07; commercial forks swap via simple find-replace per FORK_CHECKLIST).
- **`src/components/ChatKitErrorFallback.tsx`** — UI-SPEC §"Error states"
  polished `onError` notice (POL-04 grounding for Phase 8 polish).

## Environment

Before running `make dev-user-frontend`, copy the example file:

```sh
cd services/user-frontend && cp .env.example .env
```

Vite reads `VITE_*` from the per-service `.env` (NOT the repo-root `.env`,
which only feeds docker-compose). Without this step, `VITE_BACKEND_URL`
is `undefined` and the ChatKit panel never mounts (Phase 7.1 Gap 1).

| Name | Where it points |
|------|-----------------|
| `VITE_BACKEND_URL` | Backend origin. **Default `` (empty)** routes through Vite's `/api` proxy (recommended in dev — see "Why the Vite proxy?" below). Set to `http://localhost:8000` for explicit-URL mode (production-style; backend's `FRONTEND_ORIGINS` must allow `http://localhost:5173`). |
| `VITE_CHATKIT_DOMAIN_KEY` | Self-hosted ChatKit domain key (`domain_pk_local_dev` in dev only — Pitfall #11; rotate in production per `FORK_CHECKLIST.md`). |

### Why the Vite proxy?

`vite.config.ts` ships a `/api` proxy (`target: http://backend:8000`).
Setting `VITE_BACKEND_URL=` (empty) makes the browser hit
`localhost:5173/api/*` same-origin, and Vite forwards via the docker
bridge — sidestepping (a) Docker Desktop's intermittent host-port
forwarding bug on macOS for POST traffic and (b) CORS preflights in
dev. Phase 8 will retire this dance with a production nginx reverse
proxy (`make demo` profile).

## Make targets (run from repo root)

| Target | What it does |
|--------|--------------|
| `make dev-user-frontend` | Bring up only this service with Vite hot-reload |
| `docker compose exec -T user-frontend npm run build` | Production Vite build inside the container (no dedicated Make target in v1) |
| `make lint-user-frontend` | ESLint (`--max-warnings 0`) |
| `make fmt-user-frontend` | Prettier write |
| `make test-user-frontend` | Vitest run (full suite; ~30s; D-03 / D-42) |

Per Phase 1 D-08, all targets execute via `docker compose exec -T user-frontend
…` — the container is the canonical environment.

## D-08 / D-13 / D-21 / D-39 / D-40 — what's intentionally NOT here

- No shared design tokens / no shared component library with the admin FE
  (D-08).
- No agent metadata, no handoff banner, no starter prompts (D-13 — supersedes
  REQUIREMENTS.md UFE-05; the admin FE shows agent identity, not the user FE).
- No `sessionStorage` cache of the user's name — every page reload starts a
  fresh conversation (D-21; fresh-chat-per-reload is a feature for demo
  purposes).
- No Tailwind v4 migration — pinned to 3.4 to match the customer-support
  sample's upstream (Pitfall #24 / D-39 — admin FE owns the v4 surface).

## Tests

- `BrandMark.test.tsx` (smoke + size variant)
- `PreChatNameScreen.test.tsx` (validation, submit, error)
- `useChatSession.test.ts` (POST shape, 4xx, 5xx, sessionStorage absence)
- `ChatKitPanel.test.tsx` (self-hosted mount, allowlist, 401 relay, fallback)
- `ChatKitErrorFallback.test.tsx` (copy verbatim, role, retry)
- `App.test.tsx` (state machine pre-chat ↔ chat)
- `suite-shape.test.ts` (regression guard for the test-file inventory)

Total: 32 tests (BrandMark 2 + PreChatNameScreen 9 + useChatSession 5 +
ChatKitPanel 4 + ChatKitErrorFallback 3 + App 3 + suite-shape 6) — see
`.planning/phases/07-frontends-user-chat-admin-panel/07-VALIDATION.md` for the
requirement-to-test map.
