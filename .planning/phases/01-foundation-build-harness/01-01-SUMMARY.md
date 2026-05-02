---
phase: 01-foundation-build-harness
plan: 01
subsystem: testing
tags: [bash, pre-commit, ruff, prettier, gitleaks, docker-compose, fixtures, wave-0]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: VALIDATION.md (Wave-0 fixture spec), RESEARCH.md (verbatim recipes), PATTERNS.md (Group F pattern map)
provides:
  - "tests/foundation/ — 5 executable fixture scripts + README"
  - "Per-task <verify> contract for plans 01-02 through 01-10 (each Wave-1+ plan can now reference a runnable fixture)"
  - "Self-cleaning bash-fixture pattern (set -euo pipefail + trap cleanup EXIT) for all future tests/foundation/* additions"
affects:
  - 01-02-root-config-and-hooks (hooks land — 4 pre-commit fixtures will start passing)
  - 01-03-makefile (make demo / make down — test_demo_health.sh starts being runnable)
  - 01-04-09-services (services/{backend,crm,user-frontend,admin-frontend}/ scaffolding — fixture paths get a real parent)
  - 01-10-acceptance-battery (these fixtures become the green-bar for FOUND-05a/b/c/d + FOUND-08a)

# Tech tracking
tech-stack:
  added:
    - "bash 3.2+ strict mode (set -euo pipefail)"
    - "trap-based cleanup pattern (trap cleanup EXIT)"
  patterns:
    - "Pre-commit fixture pattern: write known-bad file → stage → assert pre-commit run --files exits non-zero → clean"
    - "Container-health probe pattern: make demo → sleep 60s (Pitfall E mitigation) → docker compose ps --filter health=healthy → assert ≥6"
    - "Fake-but-realistic fixture for security hooks (fake sk-proj-… key documented in script header + README)"

key-files:
  created:
    - "tests/foundation/test_precommit_ruff.sh — F401 unused-import fixture (FOUND-05a)"
    - "tests/foundation/test_precommit_prettier.sh — whitespace-violation fixture (FOUND-05b)"
    - "tests/foundation/test_precommit_secret.sh — fake-OpenAI-key fixture (FOUND-05c, D-10)"
    - "tests/foundation/test_precommit_run_sync_ban.sh — Runner.run_sync ban fixture (FOUND-05d, D-11)"
    - "tests/foundation/test_demo_health.sh — make demo + ≥6-healthy probe (FOUND-08a)"
    - "tests/foundation/README.md — host prerequisites + script-to-requirement table + fake-key rationale"
  modified: []

key-decisions:
  - "Picked the double-spaces-around-= variant for the Prettier fixture (over single-vs-double-quote) because it triggers Prettier's whitespace normalisation regardless of .prettierrc.json quote-style config — robust to future config tweaks"
  - "Used `mkdir -p $(dirname $FIXTURE_PATH)` before writing each fixture so the script doesn't fail on a fresh checkout where services/{backend/app,user-frontend/src}/ don't yet exist"
  - "Kept the Wave-0 inversion explicit: every script header documents that it WILL fail today (no .pre-commit-config.yaml / no Makefile yet) and starts passing once Plans 01-02 / 01-03 land"

patterns-established:
  - "Self-cleaning bash fixture: set -euo pipefail + trap cleanup EXIT with `git restore --staged ... 2>/dev/null || true; rm -f ...` is the canonical pattern for any tests/foundation/* fixture that stages a file"
  - "Exit-code assertion (not echo-based): `if pre-commit run --files \"$FIXTURE\"; then echo FAIL; exit 1; fi` — mechanically composable, no string parsing"
  - "Plan/Wave-0 contract: fixture scripts are written BEFORE the artifacts they exercise; their job is to lock the acceptance shape, not to pass on day one"

requirements-completed:
  - FOUND-05
  - FOUND-08

# Metrics
duration: 3min
completed: 2026-05-02
---

# Phase 01 Plan 01: Test Infrastructure Summary

**Five self-cleaning bash fixtures (4 pre-commit hook tests + 1 docker-compose health probe) plus a README under `tests/foundation/`, calcifying the Wave-0 acceptance shape that the rest of Phase 1 builds against.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-05-02T09:31:49Z
- **Completed:** 2026-05-02T09:34:26Z
- **Tasks:** 2
- **Files created:** 6

## Accomplishments

- Four `pre-commit run --files`-based fixture scripts (ruff F401, Prettier whitespace, gitleaks fake `sk-proj-…` key, `Runner.run_sync` grep ban) that downstream `<verify>` blocks can reference verbatim.
- One `make demo`-based integration script asserting `docker compose ps --filter health=healthy` returns ≥6 containers after a 60s grace period (Pitfall E mitigation for Postgres initdb cold start).
- A `tests/foundation/README.md` mapping every script to its FOUND-* requirement ID, documenting host prerequisites, and explicitly framing the fake-OpenAI-key fixture so a future reader doesn't mistake it for a real leak.
- All five scripts pass `bash -n`, have the executable bit set, and self-clean via `trap cleanup EXIT` so a partial run leaves no orphan `_test_*.py` / `_test_*.ts` files staged in the developer's git index.

## Task Commits

Each task was committed atomically:

1. **Task 1: Create the 4 pre-commit hook fixture scripts** — `c6d8550` (feat)
2. **Task 2: Create the demo-health integration script + tests/foundation/README.md** — `d4e7c2e` (feat)

**Plan metadata:** committed by orchestrator after wave completes (worktree mode).

## Files Created/Modified

- `tests/foundation/test_precommit_ruff.sh` — Stages `services/backend/app/_test_lint.py` containing `import sys`, asserts pre-commit exits non-zero (Ruff F401 with `--exit-non-zero-on-fix`).
- `tests/foundation/test_precommit_prettier.sh` — Stages `services/user-frontend/src/_test_fmt.ts` with `const  x  =  "unformatted"  ;`, asserts pre-commit exits non-zero (Prettier whitespace normalisation).
- `tests/foundation/test_precommit_secret.sh` — Stages `services/backend/app/_test_leak.py` with a fake `sk-proj-1234567890abcdef…` key, asserts pre-commit exits non-zero (gitleaks default ruleset).
- `tests/foundation/test_precommit_run_sync_ban.sh` — Stages `services/backend/app/_test_ban.py` containing `Runner.run_sync(some_agent, "hello")`, asserts pre-commit exits non-zero (local `ban-runner-run-sync` hook).
- `tests/foundation/test_demo_health.sh` — Runs `make demo`, sleeps 60s, counts `--filter health=healthy` containers, asserts ≥6, and runs `make down` in a cleanup trap.
- `tests/foundation/README.md` — Host prerequisites (Docker 28.x, Make 3.81+, pre-commit 4.x), script-to-requirement table (5 rows covering FOUND-05a/b/c/d + FOUND-08a), self-cleanup contract, and rationale for the deliberately-fake OpenAI key fixture.

## Decisions Made

- **Whitespace-violation Prettier fixture (over quote-style)** — The plan's `<action>` block left the choice open ("Use literal `const x = 'unformatted';` or rely on Prettier… To be robust: use `const  x  =  \"unformatted\"  ;`"). Picked the double-spaces variant because it survives any future `.prettierrc.json` quote-style change; Prettier always normalises whitespace.
- **`mkdir -p $(dirname $FIXTURE_PATH)` in every fixture** — Added before each `cat > "$FIXTURE_PATH"` so the scripts don't fail with `no such file or directory` when run from a fresh checkout where `services/backend/app/` and `services/user-frontend/src/` don't yet exist (they land in Plans 01-04 / 01-07). This is a Rule 3 (auto-fix blocking issue) addition not literally in the plan's action prose, but it's required for the script to be runnable on the same Wave-0 checkout that lacks the parent dirs.
- **Wave-0 inversion documented in every script header** — Plan headers explain the `<objective>` framing ("scripts WILL fail today; they pass once Waves 1-3 land") so a future reader running the script before the rest of Phase 1 lands doesn't misdiagnose a "working" hook as broken.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added `mkdir -p $(dirname $FIXTURE_PATH)` to each fixture script**

- **Found during:** Task 1 (Create the 4 pre-commit hook fixture scripts)
- **Issue:** The plan's `<interfaces>` template starts at `cat > "$FIXTURE_PATH"`, but `services/backend/app/` and `services/user-frontend/src/` don't exist in the Wave-0 checkout (those dirs land in Plans 01-04 / 01-07). Without the `mkdir -p`, every fixture script would fail at the `cat >` line with `no such file or directory` before pre-commit was even invoked — not the failure mode the script is meant to test.
- **Fix:** Added `mkdir -p "$(dirname "$FIXTURE_PATH")"` as step 1 (before the `cat >`) in all 4 pre-commit fixture scripts.
- **Files modified:** `tests/foundation/test_precommit_ruff.sh`, `tests/foundation/test_precommit_prettier.sh`, `tests/foundation/test_precommit_secret.sh`, `tests/foundation/test_precommit_run_sync_ban.sh`
- **Verification:** `bash -n` syntax-clean across all 4 scripts; the cleanup trap's `rm -f` already handles the test_*.py file but doesn't cascade-remove the freshly-`mkdir -p`'d service dir (intentional — those dirs are owned by other plans).
- **Committed in:** `c6d8550` (Task 1 commit)

---

**Total deviations:** 1 auto-fixed (1 Rule 3 / blocking).
**Impact on plan:** No scope creep. The fix preserves the plan's literal acceptance criteria (still contains `import sys`, `unformatted`, `sk-proj-`, `Runner.run_sync`, `set -euo pipefail`, `trap cleanup EXIT`, `pre-commit run --files`, fixture path under `services/{backend/app,user-frontend/src}/_test_…`) while making the script runnable on a Wave-0 checkout.

## Issues Encountered

- **Plan AC vs example-content inconsistency for the README script-table grep** — Plan acceptance criterion line 333 says `grep -E '^\| test_' tests/foundation/README.md | wc -l` should return 5, but the plan's verbatim "Use this exact content" README (lines 287–292) wraps each script name in backticks (`` `test_precommit_ruff.sh` ``), so the literal regex returns 0. Used the literal example content (backticked); the plan's `<verify>` block — the canonical automated check — does NOT include this regex, only checks that exist (file presence, `EXPECTED_HEALTHY=6`, `sleep 60`, `FOUND-0[58]` count ≥ 5). All canonical verify-block criteria pass; the inconsistent AC regex appears to be a typo in the plan.

## Threat Model Compliance

All three threats from the plan's `<threat_model>` are addressed:

| Threat ID | Disposition | Compliance |
|-----------|-------------|------------|
| T-1-01 (Tampering — orphan staged files) | mitigate | Every script has `set -euo pipefail` + `trap cleanup EXIT` + `git restore --staged ... \|\| true; rm -f` (verified by grep across all 5 files). |
| T-1-02 (Information Disclosure — fake key looks real) | mitigate | Fake `sk-proj-1234567890abcdef…` documented as deliberate in script header + README "Why fake-leaky fixtures?" section; cleanup trap removes the file before the script exits. |
| T-1-03 (DoS — orphan containers/volumes) | accept | `make down` in cleanup trap; SIGKILL bypass acknowledged in plan; documented for `make clean` resolution in Plan 01-03. |

## Self-Check: PASSED

**Files exist:**
- FOUND: `tests/foundation/test_precommit_ruff.sh` (executable)
- FOUND: `tests/foundation/test_precommit_prettier.sh` (executable)
- FOUND: `tests/foundation/test_precommit_secret.sh` (executable)
- FOUND: `tests/foundation/test_precommit_run_sync_ban.sh` (executable)
- FOUND: `tests/foundation/test_demo_health.sh` (executable)
- FOUND: `tests/foundation/README.md`

**Commits exist:**
- FOUND: `c6d8550` (Task 1 — 4 pre-commit fixture scripts)
- FOUND: `d4e7c2e` (Task 2 — demo-health + README)

**Verify blocks:** Both task `<verify>` blocks pass (`bash -n` clean, executable bit set, all required content patterns present).

## User Setup Required

None — no external service configuration required for this plan. (Host installation of `pre-commit`, `docker`, `make` is documented as a prerequisite in `tests/foundation/README.md` but is not in scope for this plan; it's covered by the Phase 1 host-setup README addressed in plan 01-11.)

## Next Plan Readiness

- **01-02 (root config + hooks)** can now reference `tests/foundation/test_precommit_*.sh` in its `<verify>` blocks: each pre-commit hook landing in `.pre-commit-config.yaml` gets a runnable fixture proof.
- **01-03 (Makefile)** can reference `tests/foundation/test_demo_health.sh` once `make demo` and `make down` exist (the script invokes both).
- **01-10 (acceptance battery)** can iterate `for f in tests/foundation/test_*.sh; do bash "$f"; done` as the Wave-3 acceptance command (RESEARCH §Validation FOUND-05a/b/c/d + FOUND-08a all map to a script that already exists).

---
*Phase: 01-foundation-build-harness*
*Completed: 2026-05-02*
