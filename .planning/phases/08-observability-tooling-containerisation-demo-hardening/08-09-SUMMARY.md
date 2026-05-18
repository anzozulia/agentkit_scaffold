---
phase: 08-observability-tooling-containerisation-demo-hardening
plan: 09
subsystem: containerisation
tags: [phase-8, gap-closure, BL-02, sc1, sc5, pol-05, depl-03, foundation-test, env-interpolation]

# Dependency graph
requires:
  - phase: 08-02
    provides: "docker-compose.yml prometheus service block with command list (the file edited by this plan)."
  - phase: 08-07
    provides: ".env.example PROMETHEUS_RETENTION=7d declaration + FORK_CHECKLIST §6 instruction that this plan restores to truth-by-construction."
  - phase: 08-08
    provides: "_ComposeLoader + _strip_unknown_tag + _find_repo_root pattern from test_compose_override_alembic_mount.py (reused verbatim); docker-compose.override.yml self-mount precedent for the new bind-mounts."
provides:
  - "docker-compose.yml line 106 — '--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}' (was hardcoded '7d'); FORK_CHECKLIST §6 instruction is now true-by-construction."
  - "services/backend/tests/foundation/test_prometheus_retention_env.py — 3-test PyYAML regression pinning the env-interpolation contract + the :-7d default fallback + .env.example variable declaration."
  - "docker-compose.override.yml — two additional bind-mounts (docker-compose.yml + .env.example into /app:ro) so the new foundation test can parse the files from inside the backend container."
affects:
  - "08-VERIFICATION.md BL-02 gap closed (SC#1/POL-05 truth #1)."
  - "/gsd-verify-work 8 re-verification gate — Phase 8 acceptance is now fully green at the code-artifact level."

# Tech tracking
tech-stack:
  added: []  # No new deps; reuses PyYAML (already in services/backend dev extra)
  patterns:
    - "Compose env-interpolation with default fallback: ${VAR:-default} keeps demo profile booting without an .env entry while letting fork operators override via .env. Documented in FORK_CHECKLIST §6; this plan restores that documented behaviour."
    - "Foundation-test bind-mount extension: the docker-compose.override.yml `volumes:` list for the backend service now mounts THREE repo-root config files (docker-compose.override.yml + docker-compose.yml + .env.example). Same pattern Plan 08-08 introduced for the override.yml self-mount. Any future foundation test that needs to parse a repo-root artifact follows the same idiom."

key-files:
  created:
    - "services/backend/tests/foundation/test_prometheus_retention_env.py — 3 pytest assertions: test_prometheus_command_uses_env_interpolation, test_default_fallback_is_7d, test_env_example_still_declares_retention. Uses _ComposeLoader from Plan 08-08."
    - ".planning/phases/08-observability-tooling-containerisation-demo-hardening/08-09-SUMMARY.md — this file."
  modified:
    - "docker-compose.yml — line 106 only: '--storage.tsdb.retention.time=7d' → '--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}'. One insertion, one deletion."
    - "docker-compose.override.yml — backend service `volumes:` list adds two bind-mounts (docker-compose.yml + .env.example) so the new foundation test can parse both files from inside the test container."

key-decisions:
  - "Auto-fixed Rule 3 dep-visibility issue at Task 1: the new foundation test needs to parse docker-compose.yml AND .env.example from inside the backend container. Neither file was previously bind-mounted at /app. Added two `:ro` mounts in docker-compose.override.yml, mirroring Plan 08-08's docker-compose.override.yml self-mount pattern. Symmetric, idiomatic, no scope creep — these mounts are essential for the test's automated verify gate to run inside the container per the plan's contract."
  - "Did NOT touch FORK_CHECKLIST.md prose: the §6 instruction (set PROMETHEUS_RETENTION in .env) was correct in intent and is now correct by construction. Editing the prose would be redundant and risk diff churn on the FORK_CHECKLIST that the verifier scans for TODO markers."
  - "Did NOT touch .env.example: PROMETHEUS_RETENTION=7d was already declared (line 75). The interpolation default fallback :-7d in docker-compose.yml is the additional belt-and-braces guard so the demo profile boots even when .env is absent (e.g., fresh clone)."

patterns-established:
  - "Three-mount idiom for foundation tests that parse repo-root config artifacts: when a test under tests/foundation/ needs to parse a file from the repo root (docker-compose.yml, docker-compose.override.yml, .env.example, etc.), the backend service in docker-compose.override.yml mounts that file `:ro` into /app. The test's _find_repo_root() walks up from __file__ and finds the file in /app inside the container or at the repo root on the host."

requirements-completed: []
# Note: This is a GAP-CLOSURE plan. The requirements POL-05 and DEPL-03 listed in the
# plan frontmatter were already CLOSED by Plans 08-07 and 08-08 respectively. This plan
# does NOT newly close them — it restores the FORK_CHECKLIST §6 instruction to
# truth-by-construction (POL-05 was VERIFIED at the prose level; this fix removes the
# lie-by-omission so the prose is also accurate at the runtime-behaviour level).

# Metrics
duration: 5min
completed: 2026-05-18
---

# Phase 8 Plan 09: PROMETHEUS_RETENTION env interpolation (BL-02 gap closure) Summary

**BL-02 closed in ~5min: docker-compose.yml line 106 now interpolates `${PROMETHEUS_RETENTION:-7d}` and a 3-test PyYAML foundation regression pins the contract. FORK_CHECKLIST §6 is now true-by-construction.**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-05-18T12:37:03Z
- **Completed:** 2026-05-18T12:42:06Z
- **Tasks:** 2 / 2
- **Files modified:** 3 (1 new test + docker-compose.yml + docker-compose.override.yml bind-mount additions)

## Accomplishments

- BL-02 verifier gap CLOSED. `docker-compose.yml` line 106 now reads `--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}`. FORK_CHECKLIST §6 instruction ("set a matching PROMETHEUS_RETENTION in .env to adjust retention") is now accurate at the runtime-behaviour level, not just the prose level.
- Foundation regression test (`services/backend/tests/foundation/test_prometheus_retention_env.py`) pins three contracts:
  1. `test_prometheus_command_uses_env_interpolation` — `${PROMETHEUS_RETENTION` substring appears exactly once in `prometheus.command`.
  2. `test_default_fallback_is_7d` — `:-7d` default-fallback substring appears exactly once (so a future refactor that drops the default and breaks the demo profile is caught).
  3. `test_env_example_still_declares_retention` — `.env.example` continues to declare `PROMETHEUS_RETENTION=7d` (so FORK_CHECKLIST §6 stays accurate).
- End-to-end verification of the env-override path: `PROMETHEUS_RETENTION=30d docker compose -f docker-compose.yml config | grep -c 'retention.time=30d'` returns `1`, proving operator overrides flow through to the rendered Prometheus command.
- RED→GREEN flip cleanly evidenced: with hardcoded `7d`, 2/3 tests fail (PyYAML parse confirmed: matching=[], len=0); after the one-line edit, 3/3 tests pass.

## Task Commits

1. **Task 1: RED — Foundation test + dep-visibility bind-mounts** — `d3ff121` (test)
2. **Task 2: GREEN — docker-compose.yml env interpolation** — `5353298` (fix)

## Files Created/Modified

### Created (2)

- `services/backend/tests/foundation/test_prometheus_retention_env.py` — 94 lines; 3 pytest functions; reuses `_ComposeLoader` + `_strip_unknown_tag` + `_find_repo_root` verbatim from `test_compose_override_alembic_mount.py`.
- `.planning/phases/08-observability-tooling-containerisation-demo-hardening/08-09-SUMMARY.md` — this file.

### Modified (2)

- `docker-compose.yml` — line 106 only. One insertion + one deletion. Changes the literal `'--storage.tsdb.retention.time=7d'` to `'--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}'`. Compose env-interpolation with default fallback; .env (when present) automatically feeds the value.
- `docker-compose.override.yml` — backend service `volumes:` list adds two new `:ro` mounts:
  - `./docker-compose.yml:/app/docker-compose.yml:ro`
  - `./.env.example:/app/.env.example:ro`
  Both annotated with the plan-08-09 origin comment. The mounts are essential for the new foundation test to find both files inside the backend container per the plan's automated verify gate (same root cause Plan 08-08 hit with the override.yml self-mount).

## Decisions Made

- **One-line compose edit, no FORK_CHECKLIST prose change:** The FORK_CHECKLIST §6 instruction was correct in intent; only the compose interpolation was missing. Touching the FORK_CHECKLIST prose would risk diff churn on a finalised doc (the verifier explicitly checks `grep -c '<!-- TODO: Phase' FORK_CHECKLIST.md` returns 0). Fixing the lie-by-omission at the compose layer is the minimal correct change.
- **Two extra bind-mounts in docker-compose.override.yml:** This is a Rule 3 (blocking dep visibility) deviation, applied symmetrically to the existing override.yml self-mount that Plan 08-08 introduced. The new mounts only affect the dev (override) profile — the `make demo` profile uses `-f docker-compose.yml` and SKIPS the override, so the demo image is unchanged.
- **Did not touch .env.example:** `PROMETHEUS_RETENTION=7d` was already declared on line 75 (per Plan 08-07). The `:-7d` default fallback in docker-compose.yml is the additional guard so the demo profile boots even when `.env` is absent (e.g., fresh clone).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 — Blocking] New foundation test cannot find docker-compose.yml + .env.example inside backend container**

- **Found during:** Task 1 design (read of `docker-compose.override.yml` showed only `docker-compose.override.yml` self-mount, plus `infra/grafana` from Plan 08-02; no `docker-compose.yml` or `.env.example` bind-mount).
- **Issue:** The new test's `_find_repo_root()` walks up from `__file__` (located at `/app/tests/foundation/`) and looks for `docker-compose.yml`. Without a bind-mount the file is absent at `/app/docker-compose.yml`, so the test fails at collection (FileNotFoundError) when run inside the backend container per the plan's automated verify gate.
- **Fix:** Added two `:ro` bind-mounts to the backend service in `docker-compose.override.yml`:
  - `./docker-compose.yml:/app/docker-compose.yml:ro`
  - `./.env.example:/app/.env.example:ro`
  Mirrors Plan 08-08's docker-compose.override.yml self-mount idiom exactly. Both mounts annotated with the plan-08-09 origin comment.
- **Files modified:** `docker-compose.override.yml`
- **Verification:** After backend recreate (`docker compose up -d backend --wait`), `ls -la /app/docker-compose.yml /app/.env.example` inside the container returns both files. RED phase test run inside the container then confirmed 2 FAIL + 1 PASS as expected.
- **Committed in:** `d3ff121` (Task 1 commit; included in the same atomic change)

### Deferred (out-of-scope per SCOPE BOUNDARY)

None. The plan executed exactly as written modulo the Rule-3 fix above.

---

**Total deviations:** 1 auto-fixed (blocking dep visibility, symmetric with Plan 08-08 precedent).
**Impact on plan:** No scope creep. The Rule-3 fix was essential for the test's automated verify gate to function inside the backend container.

## Issues Encountered

None.

## BL-02 Closure Evidence

**Truth (from 08-09-PLAN frontmatter `must_haves.truths`):**

1. ✅ "Setting `PROMETHEUS_RETENTION=30d` in .env (then `docker compose up -d prometheus`) causes the Prometheus container's running command to include `--storage.tsdb.retention.time=30d`"
   - Evidence: `PROMETHEUS_RETENTION=30d docker compose -f docker-compose.yml config | grep -c 'retention.time=30d'` returns `1` (rendered command contains the override).
2. ✅ "FORK_CHECKLIST §6 instruction to set PROMETHEUS_RETENTION in .env actually changes the Prometheus retention window"
   - Evidence: Same as above. The env interpolation is now active; operator setting `PROMETHEUS_RETENTION=30d` in `.env` produces 30d retention. Previously a no-op.
3. ✅ "A foundation test asserts the `prometheus.command` list in docker-compose.yml contains the literal substring `${PROMETHEUS_RETENTION` so a future refactor cannot silently regress"
   - Evidence: `services/backend/tests/foundation/test_prometheus_retention_env.py::test_prometheus_command_uses_env_interpolation` parses the raw YAML and asserts `len(matching) == 1`. RED→GREEN transition confirmed.

**Artifacts (from 08-09-PLAN frontmatter `must_haves.artifacts`):**

1. ✅ `docker-compose.yml` — provides "Prometheus retention flag interpolated from env var with default fallback"; contains `--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}` (verified by `grep -c -- '--storage.tsdb.retention.time=\${PROMETHEUS_RETENTION:-7d}' docker-compose.yml` returning 1).
2. ✅ `services/backend/tests/foundation/test_prometheus_retention_env.py` — provides "YAML-parse regression that catches a future hardcoded-retention regression"; exports the 3 required test functions.

**Key link (from 08-09-PLAN frontmatter `must_haves.key_links`):**

- ✅ From `.env` (operator-edited) → `docker-compose.yml prometheus.command` via Compose env-interpolation (`${PROMETHEUS_RETENTION:-7d}`). Pattern `\$\{PROMETHEUS_RETENTION:-7d\}` matches.
- ✅ From `services/backend/tests/foundation/test_prometheus_retention_env.py` → `docker-compose.yml` via `PyYAML _ComposeLoader` (reused from `test_compose_override_alembic_mount.py`). Pattern `PROMETHEUS_RETENTION` matches.

**Verifier-blocking gap status:**

- BL-02 (PROMETHEUS_RETENTION silently ignored) — CLOSED.
- SC#1 (POL-05 truth #1 — `make demo` builds + FORK_CHECKLIST §6 is accurate) — was PARTIAL due to BL-02; now fully VERIFIED at the code-artifact level (per-task-hardware variance for the 30s cold-start ceiling remains a HUMAN-UAT concern documented in 08-VERIFICATION.md `human_verification` section 1, NOT a BL-02 concern).
- POL-05 stays VERIFIED. This fix restores FORK_CHECKLIST §6 to truth-by-construction; the doc itself was already correct in intent.

## User Setup Required

None for this plan. Operators who want to verify the fix end-to-end can run:

```bash
# Confirm the fix interpolates correctly (default fallback):
docker compose -f docker-compose.yml config | grep retention.time
# Expect: --storage.tsdb.retention.time=7d (from .env or :-7d default)

# Confirm the env override path works:
PROMETHEUS_RETENTION=30d docker compose -f docker-compose.yml config | grep retention.time
# Expect: --storage.tsdb.retention.time=30d

# Confirm the regression test catches a future hardcoding:
docker compose exec -T backend uv run pytest tests/foundation/test_prometheus_retention_env.py -v
# Expect: 3 passed
```

## Next Phase Readiness

- 08-VERIFICATION.md BL-02 gap is closed. Phase 8 can be re-verified by `/gsd-verify-work 8` to confirm SC#1 flips from PARTIAL to VERIFIED.
- The orchestrator (running `/gsd-execute-phase` for gap-closure plans 08-09..08-11) is responsible for STATE.md / ROADMAP.md / REQUIREMENTS.md updates. This SUMMARY only documents the plan-level work.

## Self-Check: PASSED

**Created files verified present:**

- FOUND: services/backend/tests/foundation/test_prometheus_retention_env.py
- FOUND: .planning/phases/08-observability-tooling-containerisation-demo-hardening/08-09-SUMMARY.md (this file)

**Modified files verified contain expected markers:**

- docker-compose.yml: `grep -c -- '--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}'` returns 1 (env-interpolation present)
- docker-compose.yml: standalone hardcoded `'--storage.tsdb.retention.time=7d'` line count = 0 (the interpolated form is the only retention entry)
- docker-compose.override.yml: `grep -c 'docker-compose.yml:/app/docker-compose.yml:ro'` returns 1; `grep -c '.env.example:/app/.env.example:ro'` returns 1 (both new bind-mounts present)

**Commits verified present in git log:**

- FOUND: d3ff121 (Task 1: test commit — RED foundation regression)
- FOUND: 5353298 (Task 2: fix commit — GREEN env-interpolation edit)

**Verification commands run (host-side PyYAML parse + docker compose config):**

- `python3 -c "...PyYAML parse..."` on RED state (line 106 hardcoded 7d) → 2/3 FAIL + 1 PASS as expected.
- `python3 -c "...PyYAML parse..."` on GREEN state (line 106 interpolated) → 3/3 PASS.
- `docker compose -f docker-compose.yml --env-file .env config --quiet` → exit 0 (compose still parses cleanly).
- `docker compose -f docker-compose.yml config | grep retention.time` → `--storage.tsdb.retention.time=7d` (Compose substituted from .env default).
- `PROMETHEUS_RETENTION=30d docker compose -f docker-compose.yml config | grep -c 'retention.time=30d'` → 1 (env-override path proven functional).

---
*Phase: 08-observability-tooling-containerisation-demo-hardening*
*Completed: 2026-05-18*
