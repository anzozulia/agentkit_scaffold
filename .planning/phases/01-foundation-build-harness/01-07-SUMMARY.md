---
phase: 01-foundation-build-harness
plan: 07
subsystem: infra
tags: [vite, react-19, typescript, tailwindcss-v3, eslint, prettier, docker, nginx]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: per-service Docker pattern (Plan 06 backend Dockerfile precedent for multi-stage builds)
  - phase: 01-foundation-build-harness
    provides: root .gitignore Node/Vite exclusions (Plan 02) — keeps node_modules out of commits
provides:
  - services/user-frontend/ subtree skeleton (18 files) — blank Vite + React 19 + TS + Tailwind v3.4 shell
  - Per-FE-service shape (vite.config.ts, tsconfig pair, tailwind.config.js, postcss.config.js, eslint.config.js, .prettierrc.json, index.html)
  - Multi-stage Dockerfile (node:22-alpine builder → nginx:1.27-alpine runtime) with wget healthcheck
  - nginx.conf with SPA fallback + commented Phase-7 proxy block
  - Tailwind v3.4 pin calcified at four interlocking files (Pitfall #24 mitigation)
  - "AgentKit — User" placeholder page proving the build pipeline produces a serveable asset
affects: [01-08-admin-frontend (sister plan, Tailwind v4 swap), 01-09-compose-stack (compose service entry), 01-10-makefile (lint-user-frontend, fmt-user-frontend, dev-user-frontend), 01-11-build-harness (make build target), 07-user-frontend (real ChatKit fork lands on top of this shell)]

# Tech tracking
tech-stack:
  added:
    - "react ^19.2.0 + react-dom ^19.2.0"
    - "vite ^7.1.9 + @vitejs/plugin-react-swc ^4.3.0"
    - "tailwindcss ^3.4.13 + autoprefixer ^10.4.20 + postcss ^8.4.47 (v3 PostCSS pipeline — diverges from admin-frontend's v4)"
    - "typescript ^5.6.3"
    - "eslint ^9 (flat config) + @eslint/js + @typescript-eslint/{eslint-plugin,parser} ^8 + eslint-plugin-react-hooks ^5 + eslint-plugin-react-refresh ^0.4 + globals ^15"
    - "prettier ^3.3"
  patterns:
    - "Per-FE-service file shape (identical-but-duplicated between user-frontend and admin-frontend; only Tailwind major + PostCSS plugin diverges per Pitfall #24)"
    - "Multi-stage FE Dockerfile (Vite build in node:22-alpine, serve dist/ from nginx:1.27-alpine, no curl install — wget --quiet --spider from busybox)"
    - "ESLint flat config v9 with @eslint/js + tseslint + react-hooks + react-refresh recommended rules"
    - "Cross-service formatter parity: Prettier printWidth=100 + singleQuote + trailingComma=all aligns with backend Ruff defaults"

key-files:
  created:
    - "services/user-frontend/package.json (Tailwind v3.4 pin, no @openai/chatkit)"
    - "services/user-frontend/package-lock.json (275 packages — required by Dockerfile npm ci)"
    - "services/user-frontend/Dockerfile (multi-stage Vite → nginx, wget healthcheck)"
    - "services/user-frontend/nginx.conf (SPA fallback, commented Phase-7 proxy block)"
    - "services/user-frontend/.dockerignore"
    - "services/user-frontend/README.md (Tailwind v3.4 + Phase 7 deferral note)"
    - "services/user-frontend/vite.config.ts (host=0.0.0.0:5173 strictPort)"
    - "services/user-frontend/tsconfig.json (strict React 19 + bundler resolution)"
    - "services/user-frontend/tsconfig.node.json (Vite split for node-context configs)"
    - "services/user-frontend/tailwind.config.js (v3 JS config — admin-frontend has no analog file)"
    - "services/user-frontend/postcss.config.js (tailwindcss + autoprefixer — v3 pipeline)"
    - "services/user-frontend/eslint.config.js (flat config v9)"
    - "services/user-frontend/.prettierrc.json"
    - "services/user-frontend/index.html ('AgentKit — User' title)"
    - "services/user-frontend/src/main.tsx (StrictMode root render)"
    - "services/user-frontend/src/App.tsx ('AgentKit — User' placeholder + Phase 7 deferral pointer)"
    - "services/user-frontend/src/index.css (Tailwind v3 directives — @tailwind base/components/utilities)"
    - "services/user-frontend/src/vite-env.d.ts (vite/client ambient types)"
  modified: []

key-decisions:
  - "Pre-include @eslint/js and globals in package.json devDependencies upfront (Rule 3 — required by eslint.config.js imports). Avoids a follow-up `npm install -D` round-trip the plan would otherwise require."
  - "Use `allowConstantExport` (singular) in eslint-plugin-react-refresh rule options. The plan's snippet used `allowConstantExports` (plural) which is the legacy name — v0.4.x renamed it and the schema validator hard-fails on the old name."

patterns-established:
  - "Tailwind v3.4 pin at 4 interlocking files: package.json (deps + autoprefixer), tailwind.config.js (v3 JS config), postcss.config.js (tailwindcss + autoprefixer plugins), src/index.css (@tailwind base/components/utilities directives). Plan 08 (admin-frontend) is identical-but-duplicated except these 4 files swap to v4."
  - "FE Dockerfile multi-stage with wget healthcheck (no curl install): COPY package.json package-lock.json → npm ci with cache mount → npm run build → COPY --from=builder /app/dist /usr/share/nginx/html → COPY nginx.conf /etc/nginx/conf.d/default.conf"
  - "nginx SPA fallback + commented Phase-7 proxy block: `try_files $uri $uri/ /index.html;` + dormant `location /api/` block ready to be uncommented in Phase 7 UFE-04"

requirements-completed: [FOUND-01, FOUND-08]

# Metrics
duration: 5min
completed: 2026-05-02
---

# Phase 01 Plan 07: services/user-frontend/ Skeleton Summary

**Vite + React 19 + TypeScript + Tailwind v3.4 blank shell with multi-stage nginx Dockerfile, rendering an "AgentKit — User" placeholder page that survives `npm run build` and is ready for Phase 7 customer-support fork.**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-05-02T09:41:51Z
- **Completed:** 2026-05-02T09:46:26Z
- **Tasks:** 3 (plus 1 fix-up commit)
- **Files modified:** 18 created, 1 fix-up edit
- **Commits:** 4 (3 task commits + 1 Rule 1 fix)

## Accomplishments

- 18-file `services/user-frontend/` subtree shipped with the canonical Vite + React 19 + TS + Tailwind v3.4 shape
- Multi-stage `Dockerfile` (node:22-alpine → nginx:1.27-alpine) with `wget --quiet --spider` healthcheck — no `apt-get install curl` bloat per RESEARCH §Don't Hand-Roll
- `nginx.conf` with SPA fallback (`try_files $uri $uri/ /index.html`) and a commented Phase-7 backend reverse-proxy block ready to be uncommented
- Tailwind v3.4 pin calcified at four interlocking files: `package.json` (`tailwindcss` + `autoprefixer`), `tailwind.config.js` (v3 JS config), `postcss.config.js` (`tailwindcss` + `autoprefixer` plugins), `src/index.css` (v3 `@tailwind` directives) — none of these mention `@tailwindcss/postcss` or `@import "tailwindcss"` (v4 markers; Pitfall #24)
- `package-lock.json` generated via `npm install` (275 packages) so the Dockerfile's `npm ci` works without out-of-band lockfile generation
- Smoke verified end-to-end: `npm run build` produces `dist/index.html` containing the "AgentKit — User" placeholder copy and `dist/assets/index-*.css` with v3-emitted Tailwind utilities (`min-h-screen`, `bg-slate-50`, `text-3xl`, etc.)
- Smoke verified `npm run lint` returns clean against the placeholder src after the Rule 1 fix
- No `@openai/chatkit*` dependencies — D-03 deferral to Phase 7 (UFE-01..UFE-07) honoured

## Task Commits

Each task was committed atomically with file-level staging (no `git add .` / `git add -A`):

1. **Task 1: package.json + Dockerfile + nginx.conf + .dockerignore + README.md + npm install** — `68bd3d7` (feat)
2. **Task 2: vite/ts/tailwind/postcss/eslint/prettier configs + index.html + vite-env.d.ts** — `da358cd` (feat)
3. **Task 3: src/main.tsx + src/App.tsx + src/index.css** — `65a3a7f` (feat)
4. **Fix-up: rename `allowConstantExports` → `allowConstantExport` in eslint.config.js** — `cbbb811` (fix; Rule 1 deviation, see below)

(Plan metadata commit happens via the orchestrator after all worktree agents in the wave complete — this worktree does not modify STATE.md / ROADMAP.md.)

## Files Created/Modified

### Root Files (services/user-frontend/)

- `package.json` — npm manifest with Tailwind v3.4 pin, autoprefixer ^10, vite ^7, react ^19, eslint ^9 flat config plugins; lint + fmt scripts
- `package-lock.json` — generated by `npm install`, locks 275 packages so Dockerfile `npm ci` is reproducible
- `Dockerfile` — multi-stage `node:22-alpine AS builder` → `nginx:1.27-alpine AS runtime`, with `--mount=type=cache,target=/root/.npm` and `wget --quiet --spider http://127.0.0.1/` healthcheck
- `nginx.conf` — `listen 80`, SPA fallback `try_files $uri $uri/ /index.html`, dormant Phase-7 `location /api/` proxy_pass block kept commented
- `.dockerignore` — excludes `.git/`, `node_modules/`, `dist/`, `.vite/`, `*.log`, `.env`, `.env.*`, `.dockerignore`, `Dockerfile`, `README.md`, `.eslintcache`, `*.tsbuildinfo` from build context
- `README.md` — 10-line per-service stub explaining Tailwind v3.4 pin and Phase 7 (UFE-01..UFE-07) deferral
- `vite.config.ts` — `@vitejs/plugin-react-swc`, `host: '0.0.0.0'`, `port: 5173`, `strictPort: true` for both `server` and `preview`
- `tsconfig.json` — `target: ES2022`, `lib: [ES2022, DOM, DOM.Iterable]`, `moduleResolution: bundler`, `jsx: react-jsx`, strict + noUnusedLocals + noUnusedParameters + noFallthroughCasesInSwitch; `references: [tsconfig.node.json]`
- `tsconfig.node.json` — Vite-canonical split for node-context configs (`composite: true`, `include: [vite.config.ts]`)
- `tailwind.config.js` — v3 JS config, `content: ['./index.html', './src/**/*.{ts,tsx}']` (admin-frontend has no analog file — v4 is CSS-first)
- `postcss.config.js` — v3 pipeline: `plugins: { tailwindcss: {}, autoprefixer: {} }` (admin-frontend uses `@tailwindcss/postcss` instead)
- `eslint.config.js` — flat-config v9: `@eslint/js` + `@typescript-eslint/eslint-plugin` + `eslint-plugin-react-hooks` + `eslint-plugin-react-refresh` recommended rules, `globals.browser`, ignores `dist/` and `node_modules/`
- `.prettierrc.json` — `singleQuote: true`, `trailingComma: 'all'`, `printWidth: 100`, `tabWidth: 2`, `semi: true`, `arrowParens: 'always'`
- `index.html` — Vite-canonical entry with `<title>AgentKit — User</title>` and `<script type="module" src="/src/main.tsx">`

### Source Files (services/user-frontend/src/)

- `main.tsx` — React 19 `StrictMode` root render via `createRoot(document.getElementById('root')!)`, imports `./App` and `./index.css`
- `App.tsx` — single placeholder page: `<main className="min-h-screen flex items-center justify-center bg-slate-50">` with `<h1>AgentKit — User</h1>` and `<p>Phase 1 stub. ChatKit panel lands in Phase 7 (UFE-01).</p>`
- `index.css` — Tailwind v3 directives: `@tailwind base; @tailwind components; @tailwind utilities;` (NOT `@import "tailwindcss"` — that's v4 syntax, see Pitfall #24)
- `vite-env.d.ts` — `/// <reference types="vite/client" />` ambient types

## Decisions Made

1. **Pre-include `@eslint/js` and `globals` in package.json devDependencies upfront.** The plan's eslint.config.js imports `@eslint/js` and `globals` at the top, but the plan only mentions adding `globals` "after writing this file." Pre-staging both deps avoids a second `npm install -D` round-trip. Tracked as Rule 3 deviation.
2. **Use `allowConstantExport` (singular)**. The plan's eslint.config.js snippet ends with `'react-refresh/only-export-components': ['warn', { allowConstantExports: true }]` (plural). The installed `eslint-plugin-react-refresh` v0.4.x renamed this option to `allowConstantExport` (singular); the legacy name is rejected by the rule's option schema validator. Discovered via `npm run lint` smoke test — Rule 1 fix.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 — Blocking] Pre-included `@eslint/js` in package.json devDependencies**

- **Found during:** Task 1 (writing package.json)
- **Issue:** The plan-prescribed `eslint.config.js` (Task 2) imports `@eslint/js` directly: `import js from '@eslint/js';`. The plan's package.json snippet does not list `@eslint/js`. Without it, `npm run lint` fails at module-resolve time before evaluating any rules.
- **Fix:** Added `"@eslint/js": "^9.0.0"` to `devDependencies` alongside the other eslint plugins, matching the plan's `eslint: ^9` major.
- **Files modified:** `services/user-frontend/package.json`
- **Verification:** Single `npm install` run resolves all eslint.config.js imports; subsequent `npm run lint` only failed on the rule-option name (separate Rule 1 below), proving `@eslint/js` itself loaded fine.
- **Committed in:** `68bd3d7` (Task 1 commit)

**2. [Rule 3 — Blocking] Pre-included `globals` in package.json devDependencies**

- **Found during:** Task 1 (writing package.json)
- **Issue:** The plan's `eslint.config.js` (Task 2) imports `globals`: `import globals from 'globals';`. The plan calls out adding this dep after writing eslint.config.js: "The `globals` package needs to be added to package.json devDependencies (`"globals": "^15.0.0"`) — add it via `npm install -D globals` after writing this file." Pre-staging it avoids a second install round-trip.
- **Fix:** Added `"globals": "^15.0.0"` to `devDependencies` in the initial Task 1 package.json write so the lockfile is generated correctly the first time.
- **Files modified:** `services/user-frontend/package.json`
- **Verification:** `npm install` succeeded with 275 packages; `import globals from 'globals'` resolves; `npm run lint` does not fail on `globals` resolution.
- **Committed in:** `68bd3d7` (Task 1 commit)

**3. [Rule 1 — Bug] Renamed `allowConstantExports` → `allowConstantExport` in eslint.config.js**

- **Found during:** Task 3 smoke test (running `npm run lint` to satisfy plan success criterion "ESLint config is functional")
- **Issue:** The plan's eslint.config.js snippet (line 452) sets `'react-refresh/only-export-components': ['warn', { allowConstantExports: true }]`. The installed `eslint-plugin-react-refresh` v0.4.x renamed this option to `allowConstantExport` (singular). The plural form crashes ESLint at config-load time with `ESLint: Key "rules": Key "react-refresh/only-export-components": Value {"allowConstantExports":true} should NOT have additional properties. Unexpected property "allowConstantExports". Expected properties: "allowExportNames", "allowConstantExport", "customHOCs", "checkJS".`
- **Fix:** Edited the single character in eslint.config.js: `allowConstantExports` → `allowConstantExport`.
- **Files modified:** `services/user-frontend/eslint.config.js`
- **Verification:** Re-ran `npm run lint` → exits 0 with no warnings. Plan success criterion "ESLint config is functional" now satisfied.
- **Committed in:** `cbbb811` (separate fix-up commit; eslint.config.js was already shipped in `da358cd` Task 2 commit, so a follow-up fix commit was the correct path per the no-amend convention).

---

**Total deviations:** 3 auto-fixed (2 Rule 3 — Blocking, 1 Rule 1 — Bug)
**Impact on plan:** All three were necessary to satisfy the plan's own success criterion that `npm run lint` returns clean. No scope creep; no architectural changes; no Rule 4 escalations needed.

## Issues Encountered

- None during planned work. The eslint.config.js issues above were caught proactively by running the plan's success-criterion smoke tests (`npm run build` and `npm run lint`) before SUMMARY creation.

## Tailwind v3.4 Pin Map (Pitfall #24)

The plan's must-have invariant is that v3 lives at **four** interlocking files, none of which leak v4 markers:

| File | v3 marker (present) | v4 marker (absent — confirmed by negative grep) |
| --- | --- | --- |
| `services/user-frontend/package.json` | `"tailwindcss": "^3.4.13"`, `"autoprefixer": "^10.4.20"` | `"@tailwindcss/postcss"` |
| `services/user-frontend/tailwind.config.js` | v3 JS config (`export default { content: [...], theme: { extend: {} }, plugins: [] }`) | n/a (admin-frontend has no analog file in v4) |
| `services/user-frontend/postcss.config.js` | `plugins: { tailwindcss: {}, autoprefixer: {} }` | `@tailwindcss/postcss` |
| `services/user-frontend/src/index.css` | `@tailwind base; @tailwind components; @tailwind utilities;` | `@import "tailwindcss";` |

Plan 08 (admin-frontend, sister plan in the same wave) is **identical-but-duplicated** except these four files swap to v4 (no autoprefixer, no tailwind.config.js JS config, postcss.config.js uses `@tailwindcss/postcss`, src/index.css uses `@import "tailwindcss";`).

## Phase 7 Deferral List

Per CONTEXT D-03, this plan **does NOT** pre-fork OpenAI's `customer-support` ChatKit sample. Items deferred to Phase 7 (UFE-01..UFE-07):

- `@openai/chatkit-react` + `@openai/chatkit` package dependencies
- ChatKit `<Chat />` panel mount inside `App.tsx`
- Pre-chat name-input screen
- `nginx.conf` `location /api/ { proxy_pass http://backend:8000/; ... }` block (currently commented in nginx.conf, ready to uncomment)
- `vitest` + `@testing-library/react` test setup (Phase 7 testing concern)
- Playwright E2E configs

## User Setup Required

None — no external service configuration required for this plan. (Phase 7 will add `VITE_CHATKIT_*` env vars when the upstream sample is forked.)

## Next Phase Readiness

- ✅ `services/user-frontend/` subtree exists; FOUND-01 ("monorepo with services/* subdirs") contribution made
- ✅ `npm run build` produces `dist/` — Plan 11 (`make build`) can now invoke it
- ✅ `npm run lint` exits clean — Plan 10 (`make lint-user-frontend`) wiring will work
- ✅ Dockerfile multi-stage builds without external deps — Plan 09 (`docker-compose`) can add the `user-frontend` service now
- ✅ Tailwind v3.4 pin locked at 4 files — Plan 08 (admin-frontend) can be developed in parallel without v3/v4 cross-contamination
- 📌 Phase 7 fork target: replace `src/App.tsx` placeholder with the customer-support sample fork; add ChatKit deps; uncomment the nginx `/api/` proxy block

## Self-Check: PASSED

**Files created (18 of 18 verified present):**

- ✅ FOUND: services/user-frontend/package.json
- ✅ FOUND: services/user-frontend/package-lock.json
- ✅ FOUND: services/user-frontend/Dockerfile
- ✅ FOUND: services/user-frontend/nginx.conf
- ✅ FOUND: services/user-frontend/.dockerignore
- ✅ FOUND: services/user-frontend/README.md
- ✅ FOUND: services/user-frontend/vite.config.ts
- ✅ FOUND: services/user-frontend/tsconfig.json
- ✅ FOUND: services/user-frontend/tsconfig.node.json
- ✅ FOUND: services/user-frontend/tailwind.config.js
- ✅ FOUND: services/user-frontend/postcss.config.js
- ✅ FOUND: services/user-frontend/eslint.config.js
- ✅ FOUND: services/user-frontend/.prettierrc.json
- ✅ FOUND: services/user-frontend/index.html
- ✅ FOUND: services/user-frontend/src/main.tsx
- ✅ FOUND: services/user-frontend/src/App.tsx
- ✅ FOUND: services/user-frontend/src/index.css
- ✅ FOUND: services/user-frontend/src/vite-env.d.ts

**Commits (4 of 4 verified present):**

- ✅ FOUND: 68bd3d7 (Task 1)
- ✅ FOUND: da358cd (Task 2)
- ✅ FOUND: 65a3a7f (Task 3)
- ✅ FOUND: cbbb811 (Rule 1 fix)

---
*Phase: 01-foundation-build-harness*
*Plan: 07*
*Completed: 2026-05-02*
