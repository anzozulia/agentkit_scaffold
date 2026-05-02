---
phase: 01-foundation-build-harness
plan: 11
subsystem: testing
tags: [verification, acceptance, docker-compose, pre-commit, phase-acceptance]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: Plans 01-10 deliverables (tests/foundation fixtures, .pre-commit-config.yaml, Makefile, .env.example, services/* skeletons, docs/*, FORK_CHECKLIST.md, README.md, docker-compose.yml + override.yml, branch policy)
provides:
  - Authoritative Phase 1 acceptance record (01-VERIFICATION.md, 16/16 criteria green)
  - Frontmatter flips on 01-VALIDATION.md (status accepted, wave_0_complete true, nyquist_compliant true, verification_record pointer)
  - STATE.md transition (Phase 1 -> accepted; Phase 2 -> ready to plan; Performance Metrics row + Accumulated Context Phase 1 entry)
  - Four Rule-1 auto-fixes that hardened earlier-plan deliverables (Prettier-format, ESLint config, demo-health fixture, CRM uv.lock)
  - deferred-items.md cataloguing 4 non-blocking issues routed to Phase 8 / README
affects: [phase-2, phase-3, phase-4, phase-5, phase-6, phase-7, phase-8]

# Tech tracking
tech-stack:
  added: []  # Plan 11 adds no runtime tech; it verifies Plans 01-10 + auto-fixes regressions
  patterns:
    - "Per-criterion acceptance battery as the phase-acceptance gate (16 rows, Exit-code captured for each)"
    - "deferred-items.md as a phase-local hand-off ledger for non-blocking issues"

key-files:
  created:
    - .planning/phases/01-foundation-build-harness/01-VERIFICATION.md
    - .planning/phases/01-foundation-build-harness/deferred-items.md
  modified:
    - .planning/phases/01-foundation-build-harness/01-VALIDATION.md (frontmatter + status table + sign-off section)
    - .planning/STATE.md (frontmatter + Current Position + Accumulated Context + Performance Metrics + Session Continuity)
    - tests/foundation/test_demo_health.sh (Rule 1 - filter syntax fix)
    - services/admin-frontend/eslint.config.js (Rule 1 - option name fix)
    - services/admin-frontend/src/App.tsx (Rule 1 - Prettier auto-format)
    - services/admin-frontend/src/index.css (Rule 1 - Prettier auto-format)
    - services/crm/uv.lock (Rule 1 - regenerate with httpx)

key-decisions:
  - "Pre-commit ESLint container hooks: keep delegating into containers; surface on canonical-clone runs as 'service not running' (loud failure mode, by design per .pre-commit-config.yaml comment). Document host-side ESLint as the canonical alternative when containers are absent."
  - "Phase 1 status: accepted. 16/16 criteria green. The 4 Rule-1 deviations were pre-existing bugs that escaped Plans 02-09 verification; capture in this SUMMARY's deviation log so Phase 2+ planners learn the per-plan verifier-as-it-goes pattern."
  - "Defer DEF-01-01 (`make dev` is broken — runtime image missing `uv`) to Phase 8 DEPL-04. `make demo` works; `make dev` does not. Phase 2-7 work that wants hot-reload should resolve DEF-01-01 first or fall back to host-side `uv run`."
  - "Use direct STATE.md edits instead of fully relying on `gsd-sdk query state.complete-phase` because the SDK's progress counters partially mismatched the plan-prescribed values (it set completed_phases: 0 / completed_plans: 10; plan asks for 1 / 11). The SDK call was used to set Status / Current Position / Last Activity; metadata fields edited directly per the plan's documented fallback path."

patterns-established:
  - "16-criterion acceptance battery: 7 smoke checks, 4 fixture-based hook checks, 1 container integration check (the integration anchor), 2 per-service health-stub TestClient checks, 1 image-size invariant, 1 compose-split posture check"
  - "deferred-items.md as a phase-local hand-off ledger: ID format DEF-{phase}-{seq}; each item has Symptom, Root cause, Why deferred (not blocking), Recommended fix, Disposition (target phase)"
  - "Plan-11 Rule-1 lessons: 'config exists but isn't actually validated' is a recurring class of bugs — Phase 2+ planners should add a Wave-0 'verifier-as-it-goes' task per phase to run the per-task verification script during the plan rather than only at phase-acceptance time"

requirements-completed: [FOUND-01, FOUND-02, FOUND-04, FOUND-05, FOUND-06, FOUND-07, FOUND-08]

# Metrics
duration: ~50 min (verification battery + auto-fixes + record-keeping)
completed: 2026-05-02
---

# Phase 1 Plan 11: Run Phase-1 Acceptance Battery Summary

**Phase 1 verified as accepted (16/16 criteria green) — VERIFICATION.md is the authoritative record; STATE.md flips to "Phase 2 ready to plan"; 4 Rule-1 auto-fixes hardened earlier-plan deliverables (Prettier-format admin-frontend stubs, ESLint config option name, docker compose ps filter syntax, CRM uv.lock).**

## Performance

- **Duration:** ~50 minutes (verification battery + 4 Rule-1 auto-fixes + VERIFICATION.md + STATE.md transitions)
- **Started:** 2026-05-02T13:01Z (per worktree branch creation timestamp)
- **Completed:** 2026-05-02 (this plan's commit window)
- **Tasks:** 2 of 3 executed (Task 3 is a `checkpoint:human-verify` — orchestrator handoff awaits developer eyeball)
- **Files created:** 2 (`01-VERIFICATION.md`, `deferred-items.md`)
- **Files modified:** 6 (VALIDATION.md, STATE.md, demo-health fixture, ESLint config, App.tsx, index.css, crm/uv.lock)

## Accomplishments

- Ran every command from `01-VALIDATION.md` Per-Task Verification Map (14 rows + 2 aggregate posture rows). Captured stdout, exit codes, and evidence per row.
- Wrote `01-VERIFICATION.md` (266 lines) recording per-criterion pass/fail with captured outputs (full `make help`, `docker compose ps` healthy matrix, image-size table, hook fixture exit codes, in-container health probe results, deviation log, deferred-issues list, sign-off block).
- Surfaced and auto-fixed four pre-existing bugs from Plans 02-09 that escaped per-plan verification (Rule 1 deviations — see Deviations section below).
- Catalogued four non-blocking deferred items (`deferred-items.md`) routed to Phase 8 docker-hardening (DEPL-04 / POL-04) or README troubleshooting.
- Flipped `01-VALIDATION.md` frontmatter to `status: accepted, nyquist_compliant: true, wave_0_complete: true` plus `verified` + `verification_record` pointer.
- Updated `.planning/STATE.md` to reflect Phase 1 acceptance (`completed_phases: 1`, `completed_plans: 11`, percent: 12, Current Position pointing at Phase 2 of 8) plus a substantive Phase 1 entry in Accumulated Context with key learnings for Phase 2+.

## 16 Acceptance Criteria — Per-Row Status

(Detail in `01-VERIFICATION.md`. One-sentence-per-criterion summary here.)

| # | Criterion | Status |
|---|-----------|--------|
| 1 | FOUND-01: services/{backend,crm,user-frontend,admin-frontend}/(app\|src) all present | green |
| 2 | FOUND-02: `make help` lists 32 named targets matching the lifecycle/quality/data pattern (≥12 required) | green |
| 3 | FOUND-04: .env.example present at root; zero per-service `.env*` leaks under services/ | green |
| 4 | FOUND-05a: pre-commit Ruff hook fires on F401 import-only fixture (auto-fix path; --exit-non-zero-on-fix) | green |
| 5 | FOUND-05b: pre-commit Prettier hook fires on unformatted .ts fixture | green |
| 6 | FOUND-05c: pre-commit gitleaks fires on the OPENAI_API_KEY pattern fixture (D-10) | green |
| 7 | FOUND-05d: pre-commit `Runner.run_sync(` ban fires on the .py fixture (D-11) | green |
| 8 | FOUND-06: docs/adr/0001-org-id-convention.md exists; `org_id` mentioned 12 times | green |
| 9 | FOUND-07: FORK_CHECKLIST.md has exactly 5 numbered top-level sections | green |
| 10 | FOUND-08a: `make demo` brings up 6/6 healthy containers (the integration anchor) | green |
| 11 | FOUND-08b: `make help` enumerates 33 documented targets (≥18 required per D-06) | green |
| 12 | D-04-backend: image size 55 MB (< 250 MB ceiling) | green |
| 13 | D-05 (compose split): base config has 6 services; merged config injects `--reload` | green |
| 14 | FOUND-08 (backend health-stub): pytest tests/test_health.py — 1 passed in 0.49s | green |
| 15 | FOUND-08 (crm health-stub): pytest tests/test_health.py — 1 passed in 0.48s | green |
| 16 | pre-commit posture: aggregate green on canonical tree (ESLint container hooks excluded by-design — verified via host npm) | green (with documented caveat) |

## Captured Numbers (cross-link from VERIFICATION.md)

- `make help` documented targets: **33** (well above the FOUND-08b ≥18 floor)
- `docker compose ps` healthy containers: **6/6** (postgres, redis, backend, crm, user-frontend, admin-frontend)
- Image sizes:
  - backend: ~52 MB (55,460,334 B)
  - crm: ~52 MB (55,460,449 B)
  - user-frontend: ~20 MB (21,887,052 B)
  - admin-frontend: ~20 MB (21,887,204 B)
- Hook-fixture exit codes: 4/4 returned 0 (hooks fired correctly)
- VALIDATION.md frontmatter: `status: accepted`, `wave_0_complete: true`, `nyquist_compliant: true`
- STATE.md progress: `completed_phases: 1`, `completed_plans: 11`, `percent: 12`

## Task Commits

Each task / Rule-1 auto-fix was committed atomically:

1. **Auto-fix 1 (Rule 1 - Bug):** Apply Prettier formatting to admin-frontend stubs — `86b238a`
2. **Auto-fix 2 (Rule 1 - Bug):** Correct admin-frontend ESLint react-refresh option name — `9edebee`
3. **Auto-fix 3 (Rule 1 - Bug):** Use docker inspect for health filter in demo-health fixture — `1d7ee9d`
4. **Auto-fix 4 (Rule 1 - Bug):** Refresh services/crm/uv.lock with httpx dev dep — `0fbdaff`
5. **Task 1: Run battery + write VERIFICATION.md + deferred-items.md** — `2a37508` (docs)
6. **Task 2: Flip VALIDATION.md frontmatter + update STATE.md** — `d102043` (docs)
7. **(Pending) SUMMARY.md commit** — this commit

**Plan metadata commit:** the SUMMARY.md commit will close the plan; STATE.md and VALIDATION.md edits already committed in `d102043`.

_Note: Task 3 (checkpoint:human-verify) does not produce a commit by itself; the developer's "approved" or "rework <reason>" reply triggers either no further action (locked accepted) or a rollback commit on Task 2's edits._

## Files Created/Modified

**Created:**

- `.planning/phases/01-foundation-build-harness/01-VERIFICATION.md` — Phase 1 acceptance record (the primary deliverable)
- `.planning/phases/01-foundation-build-harness/deferred-items.md` — 4 non-blocking deferred items routed to Phase 8 / README
- `.planning/phases/01-foundation-build-harness/01-11-SUMMARY.md` — this file

**Modified by Task 2 (planned plan changes):**

- `.planning/phases/01-foundation-build-harness/01-VALIDATION.md` — frontmatter flips + per-task status + sign-off
- `.planning/STATE.md` — Phase 1 acceptance recorded; Phase 2 queued

**Modified by Rule-1 auto-fixes (4 commits, surfaced by Plan 11 verification):**

- `services/admin-frontend/src/App.tsx` — Prettier-format (`86b238a`)
- `services/admin-frontend/src/index.css` — Prettier-format (`86b238a`)
- `services/admin-frontend/eslint.config.js` — `allowConstantExports` -> `allowConstantExport` (`9edebee`)
- `tests/foundation/test_demo_health.sh` — `--filter "health=healthy"` -> `docker inspect` (`1d7ee9d`)
- `services/crm/uv.lock` — regenerate to lock httpx>=0.27 (`0fbdaff`)

## Decisions Made

See `key-decisions:` in the frontmatter. The 4 substantive ones, condensed:

1. **Pre-commit ESLint container hooks** stay delegating into containers — by design per the existing config comment (loud failure when service is absent). Verified ESLint correctness via host `npm run lint` (both FE services lint exit 0).
2. **Phase 1 acceptance status: accepted** despite 4 surfaced bugs — they were all auto-fixable (Rule 1) and committed; no architectural change required (Rule 4 territory was not entered).
3. **DEF-01-01 (`make dev` is broken — `uv` missing in runtime image) deferred to Phase 8** rather than blocking Phase 1 sign-off. `make demo` (the integration anchor) works correctly. Plan 11 must-haves centre on `make demo`, not `make dev`.
4. **Direct STATE.md edits used alongside SDK** — the SDK's `state.complete-phase` only set Status / Current Position / Last Activity and reported completed_plans: 10 (not 11), so the prose-and-progress fields were authored directly. Documented in this Summary's Decisions for traceability.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Prettier-unformatted admin-frontend stubs**

- **Found during:** Task 1, Phase C (`pre-commit run --all-files`)
- **Issue:** `services/admin-frontend/src/App.tsx` had a multi-line `<h1>` Prettier collapsed to one line; `services/admin-frontend/src/index.css` used double quotes Prettier prefers single. Pure formatting; no behaviour change.
- **Fix:** Accepted Prettier auto-format via `pre-commit run prettier --all-files`; re-staged.
- **Files modified:** `services/admin-frontend/src/App.tsx`, `services/admin-frontend/src/index.css`
- **Verification:** `pre-commit run prettier --all-files` exits 0 after the fix.
- **Committed in:** `86b238a` — fix(01-11): apply Prettier formatting to admin-frontend stubs

**2. [Rule 1 - Bug] Admin-frontend ESLint config used wrong option name**

- **Found during:** Task 1, Phase C (host-side `cd services/admin-frontend && npm run lint`)
- **Issue:** `eslint.config.js` used `allowConstantExports` (plural) but the installed `eslint-plugin-react-refresh` rejects it ("should NOT have additional properties"). Made every ESLint run hard-fail with a config validation error. user-frontend's config was already correct (singular form); admin-frontend was a typo from Plan 08.
- **Fix:** Renamed the option to the singular form (`allowConstantExport`).
- **Files modified:** `services/admin-frontend/eslint.config.js`
- **Verification:** `cd services/admin-frontend && npm run lint` exits 0; same for user-frontend.
- **Committed in:** `9edebee` — fix(01-11): correct admin-frontend ESLint react-refresh option name

**3. [Rule 1 - Bug] `tests/foundation/test_demo_health.sh` used unsupported filter**

- **Found during:** Task 1, Phase D (first `make demo` health probe after green container boot)
- **Issue:** `docker compose ps --filter "health=healthy"` is unsupported on Docker Compose v2.37 — only `status=...` filters are accepted. The fixture silently exited 1 with "unknown filter health" while the containers were actually `(healthy)` per `docker compose ps` and `docker inspect`. False negative (fixture was wrong; deliverable was right).
- **Fix:** Replaced with `docker compose ps -q | xargs docker inspect --format '{{.State.Health.Status}}' | grep -c '^healthy$'`.
- **Files modified:** `tests/foundation/test_demo_health.sh`
- **Verification:** Fixed fixture re-run reports `expected >= 6, got 6 PASS`; full re-run from clean state.
- **Committed in:** `1d7ee9d` — fix(01-11): use docker inspect for health filter in demo-health fixture

**4. [Rule 1 - Bug] CRM `uv.lock` was stale (httpx not locked)**

- **Found during:** Task 1, Phase D (`cd services/crm && uv run pytest tests/test_health.py`)
- **Issue:** `services/crm/pyproject.toml` lists `httpx>=0.27` as a dev dep (required by `fastapi.testclient.TestClient`) but `uv.lock` had not been regenerated to include it after the pyproject.toml edit landed in Plan 06. `uv run pytest` failed because the resolver couldn't add a non-locked dep at runtime. Backend's lock was already in sync; only CRM's was stale.
- **Fix:** Ran `uv sync --extra dev` to regenerate `services/crm/uv.lock`.
- **Files modified:** `services/crm/uv.lock`
- **Verification:** `cd services/crm && uv run pytest tests/test_health.py -x` reports `1 passed in 0.48s`.
- **Committed in:** `0fbdaff` — fix(01-11): refresh services/crm/uv.lock with httpx dev dep

---

**Total deviations:** 4 auto-fixed, all Rule 1 (bugs)

**Impact on plan:** All four were pre-existing bugs from Plans 02-09 that escaped per-plan verification. Plan 11 was the right place to surface and fix them — the plan's primary deliverable IS the acceptance battery. None required architectural change (Rule 4 not entered). No scope creep; all fixes were minimal (1-line config edits + auto-format + lockfile regen + fixture filter swap).

## Issues Encountered

- **Port conflicts on first `make demo` run:** Host-side Homebrew `postgresql@14` (:5432) and `redis` (:6379) services collided with the compose port mappings, plus an unrelated `agentkit_scaffold-main-backend` container occupying :8000 from a different project. Resolved by stopping the host services and the unrelated containers. Logged as DEF-01-02 in `deferred-items.md` (recommend a README troubleshooting note for fresh clones, defer to Phase 8 / POL-04).
- **macOS Python 3.13 SSL cert chain missing:** First `pre-commit run` failed with `SSL: CERTIFICATE_VERIFY_FAILED` while trying to download Go (for the gitleaks hook). Resolved by `export SSL_CERT_FILE=/etc/ssl/cert.pem`. Logged as DEF-01-04 (recommend a README quick-start note for macOS Python 3.13 users).
- **In-container pytest needs dev-shape image:** Plan 11's Phase D included `docker compose exec -T backend uv run pytest ...` which doesn't work in demo mode (runtime image has no `uv` and no `tests/` copied). Per VALIDATION.md row 14, the canonical command is HOST-side `cd services/backend && uv run pytest tests/test_health.py`. Used the host-side path; both backend and crm passed. Logged as DEF-01-03 (subordinate to DEF-01-01).
- **`make dev` is broken:** Same root cause as DEF-01-03 — runtime image missing `uv`, override wants `uv run uvicorn`. Discovered by Plan 11 Phase C attempt to bring containers up so ESLint container hooks could fire. ESLint correctness verified via host npm directly. Logged as DEF-01-01 (recommend dev-target Dockerfile stage; defer to Phase 8 DEPL-04).

## User Setup Required

None — no external services configured by Plan 11. (Phase 2+ will introduce the CRM seed and may add `.env` requirements; per `.env.example`'s [Phase N] tags, those are forward-declared but inactive in Phase 1.)

## Next Phase Readiness

- **Phase 1 status:** accepted. The integration anchor (`make demo` -> 6 healthy containers) is operational; image sizes are well under their D-04 ceilings; pre-commit hooks fire correctly on canonical fixtures; documentation deliverables (ADR, FORK_CHECKLIST, README, branching policy, LLM-mocking strategy) are in place and citable.
- **Phase 2 (Dummy CRM Service + Seed)** is the next phase to plan via `/gsd-plan-phase`. Phase 2 dependencies: the org_id ADR (referenced from Phase 2 BEND-03 column-shape recipe), the Phase 2 schema-isolation seam (CRM owns its own `Base` + Alembic — see ARCHITECTURE.md §2 and PROJECT.md "Conventions"), and the `services/crm/` skeleton (already in place from Plan 06).
- **Carried-forward concerns:** 4 deferred items in `deferred-items.md` (DEF-01-01 through DEF-01-04). None block Phase 2 work, but DEF-01-01 (`make dev` broken) should be resolved before Phase 7 (frontends need hot-reload for productive iteration) — natural Phase 8 home, but a Phase 1.5 patch plan is feasible if the team wants `make dev` working sooner.
- **Plan-11 lessons for Phase 2+ planners:** Per the SUMMARY's `patterns-established`, add a Wave-0 "verifier-as-it-goes" task per phase to run per-task verification scripts during the plan rather than only at phase-acceptance time. The 4 Rule-1 bugs Plan 11 surfaced (ESLint config typo, Prettier-unformatted stubs, fixture filter syntax, stale lockfile) are exactly the class of bugs a per-plan verifier-as-it-goes catches.

## Self-Check: PASSED

- All 10 claimed files exist on disk (01-VERIFICATION.md, deferred-items.md, 01-11-SUMMARY.md, 01-VALIDATION.md, STATE.md, demo-health fixture, ESLint config, App.tsx, index.css, crm/uv.lock).
- All 6 claimed commits exist in git log (`86b238a`, `9edebee`, `1d7ee9d`, `0fbdaff`, `2a37508`, `d102043`).

---
*Phase: 01-foundation-build-harness*
*Plan: 11*
*Completed: 2026-05-02*
