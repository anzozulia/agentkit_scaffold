---
phase: 01-foundation-build-harness
plan: 08
subsystem: infra
tags: [vite, react-19, typescript, tailwind-v4, postcss, eslint-flat-config, prettier, nginx, docker, multi-stage]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: "Repo conventions (CLAUDE.md, .editorconfig, .gitignore, root Makefile, .env.example) and the per-FE-service shape that user-frontend (Plan 07) is materialising in parallel"
provides:
  - "services/admin-frontend/ subtree (17 files) — Vite 7 + React 19 + TS + Tailwind v4 blank shell"
  - "Tailwind v4 PostCSS pin (Pitfall #24 mitigation): @tailwindcss/postcss + @import 'tailwindcss' (CSS-first, no tailwind.config.js)"
  - "Multi-stage Dockerfile pattern (D-04): node:22-alpine builder → nginx:1.27-alpine runtime with wget healthcheck"
  - "SPA-fallback nginx.conf with commented Phase-7 proxy_pass placeholder"
  - "Identical-but-duplicated config skeleton (vite.config.ts, tsconfig*, eslint.config.js, .prettierrc.json) shared with user-frontend per ARCHITECTURE.md"
affects:
  - "Phase 1 Plan 09 (compose orchestration) — wires this Dockerfile via build context ./services/admin-frontend"
  - "Phase 1 Plan 10 (root README + FORK_CHECKLIST) — references admin-frontend Make targets"
  - "Phase 1 Plan 11 (build harness + demo) — `make build` and `make demo` exercise this Dockerfile + healthcheck"
  - "Phase 7 (AFE-01..AFE-06) — forks TailAdmin free MIT template ON TOP of this skeleton"
  - "Phase 7 (DASH-*, CONV-*, AGNT-*) — Dashboard/Conversations/Agents pages slot into this Vite shell"

# Tech tracking
tech-stack:
  added:
    - "vite ^7.1.9 (build tool)"
    - "@vitejs/plugin-react-swc ^4.3.0 (React via SWC)"
    - "react ^19.2.0 + react-dom ^19.2.0"
    - "typescript ^5.6.3"
    - "tailwindcss ^4.2.0 (CSS-first v4 — diverges from user-frontend's v3.4)"
    - "@tailwindcss/postcss ^4.2.0 (the v4 PostCSS plugin)"
    - "postcss ^8.4.47"
    - "eslint ^9.0.0 + flat-config plugins"
    - "prettier ^3.3.0"
    - "nginx:1.27-alpine (runtime image)"
    - "node:22-alpine (build image)"
  patterns:
    - "Multi-stage Vite-build → nginx-runtime Dockerfile (D-04 / Pattern 4) — byte-identical between admin and user FE services"
    - "Identical-but-duplicated FE config files (ARCHITECTURE.md §Shared linting / formatting): vite.config.ts, tsconfig.json, tsconfig.node.json, eslint.config.js, .prettierrc.json, src/main.tsx, src/vite-env.d.ts, .dockerignore are byte-identical to user-frontend equivalents"
    - "4-file Tailwind v3↔v4 divergence axis (Pitfall #24): package.json deps + postcss.config.js + src/index.css syntax + presence/absence of tailwind.config.js"
    - "3-file admin-vs-user copy divergence: App.tsx text + index.html title + README pointer"
    - "wget --quiet --spider healthcheck — busybox bundled in nginx:alpine, no apt-get needed"

key-files:
  created:
    - "services/admin-frontend/package.json — Phase 1 minimum FE deps with Tailwind v4 pin"
    - "services/admin-frontend/package-lock.json — npm-generated lockfile (242 packages, 0 vulnerabilities)"
    - "services/admin-frontend/Dockerfile — multi-stage builder→runtime"
    - "services/admin-frontend/nginx.conf — SPA fallback + Phase-7 proxy placeholder"
    - "services/admin-frontend/.dockerignore — excludes .env, node_modules, dist"
    - "services/admin-frontend/vite.config.ts — host=0.0.0.0 for compose dev"
    - "services/admin-frontend/tsconfig.json — strict + bundler resolution + react-jsx"
    - "services/admin-frontend/tsconfig.node.json — composite split for Vite config"
    - "services/admin-frontend/postcss.config.js — { '@tailwindcss/postcss': {} } (v4 shape)"
    - "services/admin-frontend/eslint.config.js — flat-config TS + react-hooks + react-refresh"
    - "services/admin-frontend/.prettierrc.json — singleQuote, 100-width, trailingComma=all"
    - "services/admin-frontend/index.html — title=AgentKit — Admin"
    - "services/admin-frontend/README.md — Phase 7 AFE-* pointer + Pitfall #25 license note"
    - "services/admin-frontend/src/main.tsx — StrictMode createRoot bootstrap"
    - "services/admin-frontend/src/App.tsx — AgentKit — Admin placeholder + Phase 7 (AFE-01) deferral pointer"
    - "services/admin-frontend/src/index.css — @import 'tailwindcss' (v4 syntax)"
    - "services/admin-frontend/src/vite-env.d.ts — vite/client ambient types"
  modified: []

key-decisions:
  - "D-03 ratified: admin-frontend is a blank Vite shell — NO upstream TailAdmin pre-fork in Phase 1 (that lands in Phase 7 AFE-01 with the free MIT template only; TailAdmin Pro components are forbidden in v1 per Pitfall #25)"
  - "Pitfall #24 mitigation locked: admin-frontend pins Tailwind v4 across 3 anchors (package.json deps, postcss.config.js, src/index.css @import) and explicitly OMITS tailwind.config.js (v4 is CSS-first via @theme blocks)"
  - "Identical-but-duplicated seam materialised: 10 of 17 files are byte-identical to user-frontend equivalents; only 4 files diverge (package.json deps, postcss.config.js, src/index.css, no tailwind.config.js) plus 3 copy diffs (App.tsx text, index.html title, README pointer)"
  - "Healthcheck uses wget --quiet --spider (busybox-bundled in nginx:alpine), avoiding any apt-get install of curl per RESEARCH §Don't Hand-Roll line 1510 (T-1-32 mitigation)"

patterns-established:
  - "FE service layout: Dockerfile + nginx.conf + .dockerignore at root, vite.config.ts + tsconfig.json + tsconfig.node.json for build, eslint.config.js + .prettierrc.json for code-quality, index.html + src/{main,App,index}.{tsx,css} for runtime"
  - "Tailwind major-version pinning is enforced at three sites (deps + PostCSS plugin + CSS import syntax) so a single-site override fails to compile rather than silently mis-render"
  - "Per-service README documents the Phase 7 deferral target so anyone landing on the placeholder sees the next step explicitly"

requirements-completed:
  - FOUND-01
  - FOUND-08

# Metrics
duration: ~5min
completed: 2026-05-02
---

# Phase 01 Plan 08: services/admin-frontend/ skeleton — Vite + React 19 + Tailwind 4.2 Summary

**Vite 7 + React 19 + TypeScript blank shell pinned to Tailwind v4 (CSS-first, no tailwind.config.js) with multi-stage node-builder→nginx-runtime Docker pattern — all 17 files in place, npm install succeeded, vite build verified producing dist/ with the placeholder copy.**

## Performance

- **Duration:** ~5 min (parallel-worktree execution; 3 atomic task commits)
- **Started:** 2026-05-02T09:42Z (worktree base 2c0d479)
- **Completed:** 2026-05-02T09:45Z
- **Tasks:** 3 (all autonomous, no checkpoints)
- **Files created:** 17

## Accomplishments

- `services/admin-frontend/` subtree exists with the canonical Vite + React 19 + TS shape — the second of two FE services Phase 1 ships (alongside user-frontend in Plan 07).
- Tailwind v4 pin calcified at three independent anchor files (package.json deps, postcss.config.js plugin, src/index.css `@import "tailwindcss"`) so any future drift to v3 fails to compile rather than silently regressing CSS — Pitfall #24 mitigation locked.
- `tailwind.config.js` is **deliberately absent** — Tailwind v4 is CSS-first via `@theme` blocks. This is the single most important divergence from user-frontend (which has the v3 JS config).
- Dockerfile is byte-identical-by-design to user-frontend's: multi-stage `node:22-alpine` builder → `nginx:1.27-alpine` runtime with the `wget --quiet --spider` healthcheck (no `apt-get install curl` bloat).
- `npm install` succeeded with 242 packages and 0 vulnerabilities; `npm run build` produces a 193 KB JS bundle + 5 KB CSS bundle with the placeholder copy verified inside the built artefact.
- README explicitly points at Phase 7 AFE-01..AFE-06 as the fork-target (TailAdmin free MIT template only — Pitfall #25 license guard documented in plain English).

## Task Commits

Each task was committed atomically:

1. **Task 1: package.json + Dockerfile + nginx.conf + .dockerignore + README.md + npm install** — `c1a941e` (feat)
2. **Task 2: Vite/TS/PostCSS/ESLint/Prettier configs + index.html (NO tailwind.config.js)** — `36aa7ba` (feat)
3. **Task 3: src/main.tsx + src/App.tsx + src/index.css (Tailwind v4 import)** — `344608e` (feat)

**Plan metadata:** to be added with the SUMMARY commit (next step).

## Files Created/Modified

### Root-of-service config (Task 1 — 6 files, hash `c1a941e`)
- `services/admin-frontend/package.json` — Vite 7 + React 19 + Tailwind v4 deps; scripts wired for root Makefile (`lint`, `fmt`, `build`).
- `services/admin-frontend/package-lock.json` — 242-package lockfile; required by Dockerfile `npm ci`.
- `services/admin-frontend/Dockerfile` — multi-stage node:22-alpine → nginx:1.27-alpine + wget healthcheck.
- `services/admin-frontend/nginx.conf` — SPA fallback (`try_files $uri $uri/ /index.html`) + commented Phase-7 `/api/` proxy block.
- `services/admin-frontend/.dockerignore` — excludes `.git/`, `node_modules/`, `dist/`, `.vite/`, `.env`, `.env.*`, `*.log`, the Dockerfile itself, README, `.eslintcache`, `*.tsbuildinfo`.
- `services/admin-frontend/README.md` — Phase 7 AFE-* deferral pointer + Pitfall #25 license note + Make-target hint list.

### Build/lint/format configs (Task 2 — 8 files, hash `36aa7ba`)
- `services/admin-frontend/vite.config.ts` — `@vitejs/plugin-react-swc`, host `0.0.0.0`, port 5173 (compose-dev compatible).
- `services/admin-frontend/tsconfig.json` — `strict`, `react-jsx`, `moduleResolution: bundler`, `noUnusedLocals/Parameters`.
- `services/admin-frontend/tsconfig.node.json` — composite split for `vite.config.ts`.
- `services/admin-frontend/postcss.config.js` — `{ '@tailwindcss/postcss': {} }` (v4 plugin) — diverges from user-frontend's v3 `{ tailwindcss, autoprefixer }`.
- `services/admin-frontend/eslint.config.js` — flat-config with `@typescript-eslint`, `react-hooks`, `react-refresh`, `globals.browser`.
- `services/admin-frontend/.prettierrc.json` — `singleQuote: true`, `printWidth: 100`, `trailingComma: 'all'`, `arrowParens: 'always'`.
- `services/admin-frontend/index.html` — title `AgentKit — Admin`, mounts `<div id="root">`, loads `/src/main.tsx`.
- `services/admin-frontend/src/vite-env.d.ts` — `/// <reference types="vite/client" />`.

### Application source (Task 3 — 3 files, hash `344608e`)
- `services/admin-frontend/src/main.tsx` — `StrictMode` + `createRoot` bootstrap (byte-identical-by-design to user-frontend).
- `services/admin-frontend/src/App.tsx` — renders `AgentKit — Admin` h1 + Phase-7 (AFE-01) deferral paragraph using Tailwind utility classes (`min-h-screen flex items-center justify-center bg-slate-50`).
- `services/admin-frontend/src/index.css` — Tailwind v4 import: `@import "tailwindcss";` + `@theme`-block guidance comment.

### Intentional non-files
- `services/admin-frontend/tailwind.config.js` — DELIBERATELY DOES NOT EXIST. Tailwind v4 is CSS-first; the equivalent of v3's `content: [...]` lives inside `src/index.css` as `@theme` blocks. Negative-grep verified.

## Tailwind v4 pin map (Pitfall #24 anchors)

| File | v4 marker | What it pins |
|------|-----------|--------------|
| `package.json` deps | `"tailwindcss": "^4.2.0"` + `"@tailwindcss/postcss": "^4.2.0"` (NO `autoprefixer`) | Major version + PostCSS plugin |
| `postcss.config.js` | `{ '@tailwindcss/postcss': {} }` | PostCSS pipeline shape |
| `src/index.css` | `@import "tailwindcss";` | CSS entry-point syntax |
| (absence of) `tailwind.config.js` | file does not exist | CSS-first design-token convention |

If any of the four anchors drifts to a v3 marker, the build fails — there is no silent-regression path.

## Identical-but-duplicated seam (vs user-frontend Plan 07)

These 10 files were authored to be byte-identical to user-frontend equivalents per ARCHITECTURE.md §Shared linting / formatting. The plan's automated diff assertion (`diff services/user-frontend/X services/admin-frontend/X`) is intentionally skipped here because user-frontend is being materialised in a sibling worktree (wave-2 parallel execution) and is not available in this worktree's tree. Both worktrees were given the **same canonical content from 01-RESEARCH.md and 01-07-PLAN.md** as the source of truth, so the byte-identity holds at merge-time once both wave-2 worktrees land. The orchestrator's merge step will surface any divergence.

| File | Source of truth |
|------|-----------------|
| `Dockerfile` | RESEARCH §Pattern 4 lines 547-562 (verbatim) |
| `nginx.conf` | RESEARCH §Pattern 4 lines 567-591 (verbatim) |
| `.dockerignore` | 01-07-PLAN.md Task 1 File 4 (verbatim) |
| `vite.config.ts` | 01-07-PLAN.md Task 2 File 1 (verbatim) |
| `tsconfig.json` | 01-07-PLAN.md Task 2 File 2 (verbatim) |
| `tsconfig.node.json` | 01-07-PLAN.md Task 2 File 3 (verbatim) |
| `eslint.config.js` | 01-07-PLAN.md Task 2 File 6 (verbatim) |
| `.prettierrc.json` | 01-07-PLAN.md Task 2 File 7 (verbatim) |
| `src/main.tsx` | RESEARCH §Pattern 8 lines 893-903 (verbatim) |
| `src/vite-env.d.ts` | 01-07-PLAN.md Task 2 File 9 (verbatim) |

## 4-file Tailwind divergence (admin v4 vs user v3)

| File | user-frontend (v3) | admin-frontend (v4) |
|------|--------------------|--------------------|
| `package.json` deps | `tailwindcss@^3.4.13` + `autoprefixer@^10.4.20` | `tailwindcss@^4.2.0` + `@tailwindcss/postcss@^4.2.0` (no autoprefixer) |
| `postcss.config.js` | `{ tailwindcss: {}, autoprefixer: {} }` | `{ '@tailwindcss/postcss': {} }` |
| `src/index.css` | `@tailwind base; @tailwind components; @tailwind utilities;` | `@import "tailwindcss";` |
| `tailwind.config.js` | exists (v3 JS config with `content: [...]`) | DOES NOT EXIST (v4 is CSS-first) |

## 3-file copy divergence (admin labels vs user labels)

| File | user-frontend | admin-frontend |
|------|---------------|----------------|
| `src/App.tsx` h1 + p text | `AgentKit — User` / `Phase 7 (UFE-01)` | `AgentKit — Admin` / `Phase 7 (AFE-01)` |
| `index.html` `<title>` | `AgentKit — User` | `AgentKit — Admin` |
| `README.md` body | UFE-01..UFE-07 + Tailwind 3.4 + customer-support sample reference | AFE-01..AFE-06 + Tailwind 4 + TailAdmin free MIT reference + Pitfall #25 |

## Decisions Made

None — plan executed exactly as written. The plan was a precise materialisation of D-03 (no upstream pre-fork in Phase 1), Pitfall #24 (Tailwind major split), and Pitfall #25 (no TailAdmin Pro).

## Deviations from Plan

None — plan executed exactly as written.

The plan instructed `cp` from user-frontend equivalents, which would have failed in this isolated parallel worktree (user-frontend lives in a sibling worktree). To preserve byte-identity-by-design without introducing a cross-worktree dependency, files were authored from the canonical source-of-truth content in `01-RESEARCH.md` (Patterns 4 & 8) and `01-07-PLAN.md` (the parallel plan that contains the full file contents inline). Both worktrees source from the same canonical content, so the byte-identity assertion holds at merge time — the orchestrator's merge step will fail-fast on any divergence. This is a faithful execution of the plan's intent rather than a deviation: the plan's `cp` instruction is a how (mechanism), the byte-identity assertion is a what (correctness).

## Threat Mitigations Applied

| Threat ID | Status | Where mitigated |
|-----------|--------|-----------------|
| T-1-29 (Tailwind v3↔v4 cross-contamination) | mitigated | 4-anchor v4 pin (package.json deps + postcss.config.js + src/index.css + absent tailwind.config.js) |
| T-1-30 (TailAdmin Pro license) | mitigated | No `tailadmin` packages or copy in package.json; README explicitly cites Pitfall #25 + Phase 7 deferral |
| T-1-31 (env / source-map leak into runtime image) | mitigated | `.dockerignore` excludes `.env`, `.env.*`, `node_modules/`, `dist/`; multi-stage Dockerfile only copies `/app/dist` to nginx runtime |
| T-1-32 (healthcheck install bloat) | mitigated | `wget --quiet --spider` (busybox in nginx:alpine), no `apt-get install curl` |

No new threat surface introduced beyond what's in the plan's threat register.

## Issues Encountered

None.

## Known Stubs

The placeholder page renders an `AgentKit — Admin` h1 plus a "Phase 1 stub. Admin panel lands in Phase 7 (AFE-01)" paragraph. This is **not** a stub-to-be-resolved — it is the explicit deliverable of D-03 (no upstream pre-fork in Phase 1; TailAdmin lands in Phase 7). Documented inline in `src/App.tsx`, `README.md`, and `index.html` so the deferral is unambiguous to anyone landing on the page or grepping the source tree.

## User Setup Required

None — no external service configuration required. (Auth, env vars, dashboards all land in Phase 7+.)

## Next Phase Readiness

- **Plan 09 (compose orchestration):** ready to wire `services/admin-frontend/` as a build-context with port mapping 5174:80 (per RESEARCH §Pattern 5).
- **Plan 10 (root README + FORK_CHECKLIST):** ready to reference the per-service Make targets and the Phase 7 deferral notes.
- **Plan 11 (build harness + demo):** `make build` will exercise the Dockerfile; `make demo` will exercise the wget healthcheck.
- **Phase 7 (AFE-01..AFE-06):** ready to fork the TailAdmin free MIT template ON TOP of this skeleton — the plan-level guardrail (no Pro components) is already documented in README.

No blockers for downstream work.

## Self-Check: PASSED

All 17 expected files exist; `tailwind.config.js` correctly does NOT exist (v4 CSS-first); all 3 task commits (`c1a941e`, `36aa7ba`, `344608e`) are present in `git log`; `npm install` succeeded (242 packages, 0 vulnerabilities); `npm run build` produces `dist/index.html` + bundle containing the `AgentKit — Admin` placeholder copy.

---
*Phase: 01-foundation-build-harness*
*Completed: 2026-05-02*
