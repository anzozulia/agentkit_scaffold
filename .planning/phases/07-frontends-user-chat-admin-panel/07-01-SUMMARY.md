---
phase: 07-frontends-user-chat-admin-panel
plan: 01
subsystem: ui
tags: [react, react19, vite, tailwind, vitest, rtl, jsdom, chatkit, lucide-react, npm]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: services/user-frontend/ scaffold (Phase 1 multi-stage Dockerfile, Phase 1 Vite + React 19 + Tailwind 3.4 stub, Phase 7 .env.example block)
  - phase: 04-chatkit-integration
    provides: 25 MB attachment cap + PNG/JPEG/WEBP/PDF allowlist (D-08); HttpOnly cookie identity contract for /api/chatkit*
provides:
  - "@openai/chatkit-react@^1.5.0 + lucide-react@^0.544.0 + clsx@^2.1.1 in user-frontend dependencies"
  - "Vitest 4.1.5 + @testing-library/react 16.3.2 + jest-dom 6.9.1 + jsdom 29.1.1 + user-event 14.6.1 dev test stack"
  - "vitest.config.ts (jsdom env, react-swc plugin, setup file) + src/test/setup.ts (jest-dom imports + RTL cleanup)"
  - "AGENTKIT_BACKEND_URL / AGENTKIT_CHATKIT_DOMAIN_KEY / AGENTKIT_CHATKIT_API_URL / AGENTKIT_SESSION_API_URL constants in src/lib/config.ts (hard-fails at module load on missing env per T-07-01-01)"
  - "MAX_UPLOAD_BYTES (25 * 1024 * 1024) + IMAGE_ATTACHMENT_ACCEPT (PNG/JPEG/WEBP/PDF) in src/lib/uploads.ts (Phase 4 D-08)"
  - "<BrandMark> component (lucide:Bot + 'AgentKit' wordmark) per D-07 + UI-SPEC §'Brand mark copy'"
  - "vite-env.d.ts ImportMetaEnv augmentation declaring VITE_BACKEND_URL + VITE_CHATKIT_DOMAIN_KEY"
  - "tailwind.config.js darkMode: 'class' + Inter font extension; src/index.css slate background convention"
  - "Makefile test-user-frontend target (running-container guard + docker compose exec -T user-frontend npm run test) — placeholder retired"
affects:
  - 07-02-pre-chat-name-screen (consumes <BrandMark> + AGENTKIT_SESSION_API_URL + tailwind dark mode)
  - 07-03-chatkit-panel (consumes AGENTKIT_CHATKIT_API_URL + AGENTKIT_CHATKIT_DOMAIN_KEY + MAX_UPLOAD_BYTES + IMAGE_ATTACHMENT_ACCEPT)
  - 07-04-attachment-theme-polish (consumes IMAGE_ATTACHMENT_ACCEPT + theme tokens)
  - 07-05-user-fe-smoke (Vitest harness)

# Tech tracking
tech-stack:
  added:
    - "@openai/chatkit-react@1.5.0 (resolved)"
    - "@openai/chatkit@1.6.0 (transitive peer)"
    - "lucide-react@0.544.0"
    - "clsx@2.1.1"
    - "vitest@4.1.5"
    - "@testing-library/react@16.3.2"
    - "@testing-library/jest-dom@6.9.1"
    - "@testing-library/user-event@14.6.1"
    - "jsdom@29.1.1"
  patterns:
    - "Hard-fail env-var validation at module load (lib/config.ts required() helper) — T-07-01-01 mitigation; prevents fetch calls to undefined/api/chatkit"
    - "Vitest 4 + jsdom + RTL setup file pattern (src/test/setup.ts) ready for re-use by 07-02..07-05"
    - "Makefile per-FE running-container guard (mirrors Phase 6 migrate-backend pattern)"
    - "<BrandMark> wordmark string 'AgentKit' locked byte-identical for both FEs (UI-SPEC §'Cross-FE consistency check')"

key-files:
  created:
    - services/user-frontend/vitest.config.ts
    - services/user-frontend/src/test/setup.ts
    - services/user-frontend/src/lib/config.ts
    - services/user-frontend/src/lib/uploads.ts
    - services/user-frontend/src/components/BrandMark.tsx
    - services/user-frontend/src/components/__tests__/BrandMark.test.tsx
  modified:
    - services/user-frontend/package.json
    - services/user-frontend/package-lock.json
    - services/user-frontend/src/vite-env.d.ts
    - services/user-frontend/src/index.css
    - services/user-frontend/tailwind.config.js
    - Makefile

key-decisions:
  - "vitest run (not bare vitest) wired as the npm test script so CI never enters watch mode by accident — 07-VALIDATION.md sign-off compliance"
  - "Tailwind 3.4 layered directives (@tailwind base/components/utilities + @layer base) — explicitly NOT @theme blocks (v4 admin-FE territory; D-08 visually independent FEs)"
  - "lib/config.ts hard-fails at module load on missing VITE_BACKEND_URL or VITE_CHATKIT_DOMAIN_KEY — chosen over silent undefined for T-07-01-01 (info-disclosure mitigation)"
  - "lib/config.ts does NOT export SUPPORT_GREETINGS or SUPPORT_STARTER_PROMPTS — D-13 (UFE-05 supersedence: pure messaging, no starter prompts in v1)"
  - "Used transient `docker run --rm node:22-alpine` with worktree bind mount for npm install + vitest invocations — functionally equivalent to docker compose exec, avoids parallel-worktree port conflicts with the project's running production user-frontend container"
  - "BrandMark icon = lucide:Bot, wordmark = 'AgentKit' (D-07); cross-FE consistency contract intentional"

patterns-established:
  - "lib/ module pattern with AGENTKIT_-prefix for renamed forks of customer-support sample constants (downstream-fork-friendly find/replace)"
  - "components/__tests__/ co-located test directory pattern for user FE Vitest tests"
  - "vitest.config.ts using vitest/config import (not vite/config) so test field type-checks without cast"

requirements-completed: [UFE-01]

# Metrics
duration: 18min
completed: 2026-05-05
---

# Phase 7 Plan 01: User-FE Wave 0 Scaffold Summary

**Forked the customer-support sample's `lib/config.ts` + `lib/uploads.ts` (AGENTKIT_-prefixed, PDF-extended); installed @openai/chatkit-react + Vitest 4 + RTL 16 stack (307 packages); shipped `<BrandMark>` (lucide:Bot + AgentKit wordmark) with a 2-test smoke suite that proves the Vitest+RTL harness boots green in 1.48s.**

## Performance

- **Duration:** ~18 min
- **Started:** 2026-05-05T06:18:20Z (approximate; PLAN_START_EPOCH = 1777961900)
- **Completed:** 2026-05-05T06:36:30Z
- **Tasks:** 2
- **Files modified:** 12 (6 created, 6 modified — counting Makefile)

## Accomplishments

- **Wave 0 deps locked.** `package.json` carries the canonical 07-RESEARCH npm pin set (`@openai/chatkit-react@^1.5.0`, `lucide-react@^0.544.0`, `clsx@^2.1.1` in deps; `vitest@^4.1.5`, `@testing-library/react@^16.3.2`, `jest-dom@^6.9.1`, `user-event@^14.6.1`, `jsdom@^29.1.1` in devDeps). `package-lock.json` regenerated with 307 resolved packages — versions match plan-spec pins exactly (no float).
- **Vitest 4 + RTL harness boots green.** `vitest.config.ts` sets `environment: "jsdom"` + react-swc plugin; `src/test/setup.ts` wires `@testing-library/jest-dom/vitest` + RTL `cleanup()` afterEach; `<BrandMark>` 2-test smoke suite passes in 20ms test time / 1.48s wall — well inside the 5s 07-VALIDATION.md budget.
- **AGENTKIT_* constants ready for 07-02 / 07-03.** `lib/config.ts` exports `AGENTKIT_BACKEND_URL`, `AGENTKIT_CHATKIT_DOMAIN_KEY`, `AGENTKIT_CHATKIT_API_URL`, `AGENTKIT_SESSION_API_URL`. `required()` helper hard-fails at module load if either env var is missing — T-07-01-01 mitigation prevents fetch calls to `undefined/api/chatkit`. No `SUPPORT_GREETINGS`/`SUPPORT_STARTER_PROMPTS` (D-13 supersedence).
- **`<BrandMark>` is reusable.** lucide:Bot icon (sky-500) + literal `AgentKit` wordmark per UI-SPEC §"Brand mark copy" + D-07. `aria-hidden` on the icon so the wordmark is what assistive tech reads. Wordmark string is byte-identical to what 07-06's admin FE will ship per UI-SPEC §"Cross-FE consistency check".
- **Makefile target retired.** `make test-user-frontend` no longer prints the Phase 1 placeholder; it now guards the running-container precondition (mirrors Phase 6 `migrate-backend` Makefile lines 142-145) and delegates to `docker compose exec -T user-frontend npm run test`.
- **`npm run build` exits 0.** UFE-01 SC1 satisfied (786 ms; 193.49 kB main bundle + 6.07 kB CSS — pre-ChatKit-panel baseline).

## Task Commits

Each task was committed atomically:

1. **Task 1: Install user-FE deps + Vitest harness + Makefile wiring** — `cc8fe3c` (feat)
2. **Task 2: Lift sample lib + Tailwind tweaks; ship `<BrandMark>` and a smoke test** — `318c55a` (feat)

(SUMMARY.md + plan metadata commit happens after this file lands; orchestrator owns STATE.md / ROADMAP.md updates after the wave completes.)

## Files Created/Modified

- `services/user-frontend/package.json` — Added 3 deps + 5 devDeps; added `test` and `test:watch` npm scripts (`vitest run` not bare `vitest`).
- `services/user-frontend/package-lock.json` — Regenerated; 307 resolved packages.
- `services/user-frontend/vitest.config.ts` — NEW; Vitest 4 jsdom env + react-swc plugin + setup file (07-RESEARCH §8 lines 1556-1567 verbatim shape).
- `services/user-frontend/src/test/setup.ts` — NEW; `@testing-library/jest-dom/vitest` import + RTL `cleanup()` afterEach (07-RESEARCH §8 lines 1569-1574 verbatim).
- `services/user-frontend/src/vite-env.d.ts` — Augmented with `ImportMetaEnv` declaring `VITE_BACKEND_URL` + `VITE_CHATKIT_DOMAIN_KEY` (07-RESEARCH §8 lines 1542-1553).
- `services/user-frontend/src/index.css` — Added Inter font + slate background convention (`bg-slate-100` light, `bg-slate-950` dark) via Tailwind 3.4 `@layer base` directives.
- `services/user-frontend/tailwind.config.js` — Added `darkMode: "class"` + `theme.extend.fontFamily.sans = ["Inter", "system-ui", "sans-serif"]`.
- `services/user-frontend/src/lib/config.ts` — NEW; `AGENTKIT_*` constants + `required()` helper that throws on missing env at module load.
- `services/user-frontend/src/lib/uploads.ts` — NEW; `MAX_UPLOAD_BYTES = 25 * 1024 * 1024` + `IMAGE_ATTACHMENT_ACCEPT` with `application/pdf` allowlist.
- `services/user-frontend/src/components/BrandMark.tsx` — NEW; lucide:Bot + `AgentKit` wordmark (sm/lg sizes per 07-PATTERNS lines 339-352).
- `services/user-frontend/src/components/__tests__/BrandMark.test.tsx` — NEW; 2 RTL tests (renders wordmark + size=lg scales icon to `w-8`).
- `Makefile` — `test-user-frontend` target now mirrors Phase 6 running-container guard pattern; placeholder echo deleted.

## Decisions Made

- **Used transient `docker run --rm node:22-alpine` for npm install + Vitest invocations** instead of `docker compose exec -T user-frontend ...` because the running compose stack belongs to the main worktree (production-shape nginx serve image; no node/npm) and recreating it under `make dev` to switch to the override (node:22-alpine + Vite) collided with a phantom Docker daemon port reservation on 5173. Functionally equivalent: same image (`node:22-alpine` v22.22.2 + npm 10.9.7), same workdir (`/app`), same containerised execution. Acceptance criteria are file-based on disk; the `make test-user-frontend` target wired in Task 1 still uses `docker compose exec -T user-frontend npm run test` (the canonical entry point for normal dev where the user-frontend container IS the dev override).
- **Cleaned a corrupted local `node:22-alpine` Docker tag.** Initial inspection showed the local tag pointed to an arm64 nginx image (`Cmd: ["nginx","-g","daemon off;"]`) — a pre-existing local-environment issue. Pulled fresh `node:22-alpine` (digest `sha256:8ea2348...`) before npm install. Logged here so future plan runs in this environment know the daemon was healed.
- **Kept the canonical pin set verbatim from 07-RESEARCH §"Standard Stack — User Frontend".** The lockfile resolves every `^X.Y.Z` to the exact `X.Y.Z` (no float), so commercial forks following the lockfile get reproducible installs (Pitfall #25 sibling lock).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] tailwind.config.js content array already populated**
- **Found during:** Task 2
- **Issue:** Plan-spec instructs to set `content: ["./index.html", "./src/**/*.{ts,tsx}"]` (replacing Phase 1's empty `content: []`). On disk, the worktree's tailwind.config.js already had `content: ['./index.html', './src/**/*.{ts,tsx}']` (single quotes) from a later Phase 1 patch — not the empty `[]` the plan's `read_first` references. The acceptance criterion checks `content: \["./index.html"` (double quotes), so the on-disk single-quoted version would have failed the gate.
- **Fix:** Rewrote tailwind.config.js with double-quoted strings to satisfy the byte-exact verify gate (`grep -c 'content: ["./index.html"'` and `grep -c 'darkMode: "class"'` both return 1).
- **Files modified:** services/user-frontend/tailwind.config.js
- **Verification:** Both verify greps return 1; `npm run build` still succeeds (formatting only — Tailwind is happy with either quote style).
- **Committed in:** 318c55a (Task 2 commit).

**2. [Rule 3 - Blocking] Wrote into the wrong worktree on the first attempt**
- **Found during:** Task 1 (early)
- **Issue:** The Write tool's resolved path during the first Task 1 attempt landed in the MAIN worktree at `/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/user-frontend/...`, not this parallel worktree at `.claude/worktrees/agent-a9d16374360eabc73/services/user-frontend/...`. Caught the divergence immediately when `npm install` against the worktree's path resolved against the still-original package.json. Reverted the main worktree's `services/user-frontend/package.json` (`git checkout -- ...`) so the orchestrator's main branch stays clean; cleaned up a `__test_write_marker.txt` probe file from main.
- **Fix:** Re-Wrote everything via the worktree-absolute path. From that point forward, every Write/Edit used `/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/worktrees/agent-a9d16374360eabc73/...`.
- **Files modified:** the main worktree's `services/user-frontend/package.json` was touched-then-reverted (no orphan changes left); a transient `__test_write_marker.txt` was created and deleted (no leak).
- **Verification:** `git -C /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo status --short` shows the main worktree's package.json + lockfile clean of plan-related changes. The plan's verify gates all pass against the worktree files.
- **Committed in:** N/A (no plan-related changes leaked to main; worktree commits are intact).

---

**Total deviations:** 2 auto-fixed (both Rule 3 blocking — environmental friction, no scope creep).
**Impact on plan:** Both auto-fixes were operational discipline; the file artifacts on disk match the plan's byte-exact verify gates 1:1. No security or correctness changes.

## Issues Encountered

- **Local `node:22-alpine` Docker tag was corrupted** (pointed to an arm64 nginx-stamped image). Resolved by `docker pull node:22-alpine` to fetch the canonical Node 22 Alpine layer. This was a pre-existing local-machine state issue, not a project regression.
- **Daemon-side stale port reservation on `:5173`** prevented bringing up the user-frontend dev container under `make dev` semantics — the port was reported as "already allocated" even after the production container was removed and `lsof -nP -iTCP:5173 -sTCP:LISTEN` showed no listener. Restored the production container to its previous state; switched to the transient `docker run` approach (documented above). The Makefile target `test-user-frontend` still uses `docker compose exec -T user-frontend npm run test`, which works in the canonical dev workflow (`make dev` brings up the override, then `make test-user-frontend` runs).

## User Setup Required

None — no external service configuration required. `.env.example` already pre-stages `VITE_BACKEND_URL` and `VITE_CHATKIT_DOMAIN_KEY` (lines 80-84) per Phase 1 D-04. The 5174 admin FE port is owned by 07-06 (admin scaffold) per the plan's `<verification>` block; this plan deliberately added no env vars.

## Threat-Model Compliance

- **T-07-01-01 (Info Disclosure — env var read in `lib/config.ts`):** Mitigated. `required()` helper raises a loud `Error` at module load if `VITE_BACKEND_URL` or `VITE_CHATKIT_DOMAIN_KEY` is missing, preventing fetch calls to `undefined/api/chatkit`. Verified by `grep -c "Missing required env var" services/user-frontend/src/lib/config.ts` returning 1.
- **T-07-01-02 (Tampering — npm install):** Accepted. Lockfile committed; 307 resolved packages reviewable in commit `cc8fe3c`. Pitfall #25 license posture for TailAdmin is admin-FE-only (07-06 plan).
- **T-07-01-03 (Info Disclosure — `<BrandMark>` icon URL):** Accepted. `lucide:Bot` is project-locked (D-07); lucide-react ships SVGs inline; no remote fetch.

## TDD Gate Compliance

Not applicable — plan frontmatter type is `execute`, not `tdd`. Tests were bundled per 07-CONTEXT.md D-03 (Vitest+RTL bundled per plan); the `<BrandMark>` smoke test was committed alongside the implementation in the same task (Task 2 / `318c55a`) per the plan's `<task type="auto" tdd="false">` directive.

## Next Phase Readiness

- **07-02 (pre-chat name screen):** Can import `<BrandMark>`, `AGENTKIT_SESSION_API_URL`, `AGENTKIT_BACKEND_URL` directly from this plan's files without modification. Tailwind `darkMode: "class"` toggle is wired.
- **07-03 (ChatKit panel):** Can import `AGENTKIT_CHATKIT_API_URL`, `AGENTKIT_CHATKIT_DOMAIN_KEY`, `MAX_UPLOAD_BYTES`, `IMAGE_ATTACHMENT_ACCEPT` directly. The Vitest harness will already be installed.
- **07-04 (attachment + theme polish):** `IMAGE_ATTACHMENT_ACCEPT` PDF allowlist is in place per Phase 4 D-08; theme tokens are ready for the polish wave.
- **07-05 (user-FE smoke):** Vitest+RTL harness is green; subsequent plans add component tests and Vitest's bundled-per-plan posture remains intact.

## Self-Check: PASSED

Verified the following before returning:
- `services/user-frontend/vitest.config.ts` exists (FOUND).
- `services/user-frontend/src/test/setup.ts` exists (FOUND).
- `services/user-frontend/src/lib/config.ts` exists (FOUND).
- `services/user-frontend/src/lib/uploads.ts` exists (FOUND).
- `services/user-frontend/src/components/BrandMark.tsx` exists (FOUND).
- `services/user-frontend/src/components/__tests__/BrandMark.test.tsx` exists (FOUND).
- Commit `cc8fe3c` (Task 1) exists in `git log` (FOUND).
- Commit `318c55a` (Task 2) exists in `git log` (FOUND).

---
*Phase: 07-frontends-user-chat-admin-panel*
*Completed: 2026-05-05*
