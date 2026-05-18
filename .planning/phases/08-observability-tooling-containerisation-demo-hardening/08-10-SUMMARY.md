---
phase: 08-observability-tooling-containerisation-demo-hardening
plan: 10
subsystem: infra
tags: [makefile, docker-compose, e2e, playwright, demo-deviations, foundation-tests, gap-closure]

# Dependency graph
requires:
  - phase: 08-observability-tooling-containerisation-demo-hardening
    provides: "make e2e target (08-04), docs/DEMO-DEVIATIONS.md (08-07), e2e/test_deviation_crm_down.py (08-04), verify-seam target (08-05)"
provides:
  - "make e2e: demo-shape stack (-f docker-compose.yml) + .env MOCK_LLM=1 precheck"
  - "make verify-seam: positive grep assertion that crm: block was actually stripped (no more false-greens)"
  - "docs/DEMO-DEVIATIONS.md: portable /etc/hosts deviation (replaces broken sudo route add)"
  - "e2e/test_deviation_crm_down.py: non-network console-error assertion (WR-01 dead-code fix)"
  - "services/backend/tests/foundation/test_make_targets_contract.py: 4-test regression pin for BL-01/BL-03/BL-04"
affects: [phase-09-+, fork-projects, demo-presentations]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Foundation regression tests for Make-target shape (text greps; offline; host-side when files aren't bind-mounted)"
    - "Auto-merged Compose override hazard documented via explicit -f docker-compose.yml in e2e recipe"
    - ".env precheck via grep -E anchor on Make target before docker compose up"

key-files:
  created:
    - "services/backend/tests/foundation/test_make_targets_contract.py"
  modified:
    - "Makefile"
    - "docs/DEMO-DEVIATIONS.md"
    - "e2e/test_deviation_crm_down.py"

key-decisions:
  - "make e2e gates on grep -E '^MOCK_LLM=1$' .env precheck — the prior 'MOCK_LLM=1 uv run pytest' shell prefix was misleading (set the var on the host pytest process, not the backend container which reads its own env_file)"
  - "make e2e uses explicit -f docker-compose.yml — the auto-merged dev override swaps nginx frontends for Vite dev-server, but E2E tests assert the production-shape nginx build"
  - "verify-seam keeps the existing sed pipeline (no regex rewrite) and adds a POST-sed positive grep -qE '^[[:space:]]+crm:[[:space:]]*$' assertion as a second gate — sed succeeded silently when the indentation was off-by-one"
  - "DEMO-DEVIATIONS.md OpenAI 5xx scenario uses /etc/hosts (works on macOS + Linux) — route(8) does not accept DNS hostnames; the prior 'sudo route add 127.0.0.1 api.openai.com' was both args-reversed AND would have failed with 'route: bad address'"
  - "crm-down test allowlists network-shaped console errors ('Failed to fetch', 'NetworkError', 'net::') since stopping the CRM container is the test's purpose; ANY other console error is the deviation crashing the UI"
  - "Foundation test runs HOST-SIDE not inside the backend container — Makefile + docs/DEMO-DEVIATIONS.md are not bind-mounted into ./services/backend:/app (B1 fix from plan-checker)"

patterns-established:
  - "Pattern: Make-target invariants live in services/backend/tests/foundation/ as text greps; counted-match assertions (e.g., 'BL-03 false-green' must appear exactly 2x) catch partial regressions"

requirements-completed: [TEST-04, DEPL-02, DEPL-03, POL-03]

# Metrics
duration: 8min
completed: 2026-05-18
---

# Phase 8 Plan 10: Gap-Closure for BL-01/BL-03/BL-04/WR-01 Summary

**Hardened `make e2e` (.env MOCK_LLM=1 precheck + demo-shape stack), positive grep assertion in `make verify-seam`, portable `/etc/hosts` deviation in DEMO-DEVIATIONS.md, non-network console-error assertion in crm-down e2e, plus a 4-test foundation regression pin.**

## Performance

- **Duration:** ~8 min (estimated)
- **Started:** 2026-05-18T12:38:00Z (approx)
- **Completed:** 2026-05-18T12:46:11Z
- **Tasks:** 3
- **Files modified:** 3 (Makefile, docs/DEMO-DEVIATIONS.md, e2e/test_deviation_crm_down.py)
- **Files created:** 1 (services/backend/tests/foundation/test_make_targets_contract.py)

## Accomplishments

- **BL-01 closed:** `make e2e` now (1) refuses to run unless `.env` declares `MOCK_LLM=1` (anchor-strict grep on the .env line), (2) brings up the stack with explicit `-f docker-compose.yml` so the auto-merged dev override does not swap nginx for Vite, and (3) no longer carries the misleading `MOCK_LLM=1 uv run pytest` shell prefix on the pytest invocation.
- **BL-03 closed:** `make verify-seam` adds a positive post-sed `grep -qE '^[[:space:]]+crm:[[:space:]]*$'` assertion on both `docker-compose.yml` and `docker-compose.override.yml`. A broken sed that silently fails to strip the `crm:` block now exits 1 with a `FAIL: crm: still present ... (BL-03 false-green)` message instead of passing `docker compose config --quiet`.
- **BL-04 closed:** `docs/DEMO-DEVIATIONS.md` OpenAI-5xx step now uses the portable `/etc/hosts` approach (`echo "127.0.0.1 api.openai.com" | sudo tee -a /etc/hosts` + `docker compose restart backend` for DNS cache reload) with an explicit cleanup line. The prior `sudo route add 127.0.0.1 api.openai.com` was broken on both macOS and Linux (args reversed, DNS hostname rejected by `route(8)`).
- **WR-01 closed:** `e2e/test_deviation_crm_down.py` now asserts `not non_network_errors` at the end of the test, with a network-error allowlist (`"Failed to fetch"`, `"NetworkError"`, `"net::"`) — the previously-collected `console_errors` list is no longer dead code. Mirrors the assertion pattern in the sibling `test_deviation_empty_conv_list.py`.
- **Regression pin in place:** Four host-side foundation tests in `services/backend/tests/foundation/test_make_targets_contract.py` make future refactors fail loudly if anyone re-introduces any of the four issues above.

## Task Commits

Each task was committed atomically:

1. **Task 1: Fix Makefile e2e + verify-seam targets** — `017656f` (fix)
2. **Task 2: Fix DEMO-DEVIATIONS.md OpenAI 5xx + WR-01 crm-down test** — `efcd423` (fix)
3. **Task 3: Foundation regression test pinning BL-01/BL-03/BL-04 invariants** — `18dcb67` (test)

## Files Created/Modified

### Created

- **`services/backend/tests/foundation/test_make_targets_contract.py`** (89 lines) — four pure-text greps:
  - `test_e2e_target_uses_demo_compose` — asserts `"docker compose -f docker-compose.yml up -d --wait"` literal in Makefile (BL-01)
  - `test_e2e_target_checks_env_mock_llm` — asserts `"^MOCK_LLM=1$$"` source-text literal in Makefile (BL-01 precheck regex; `$$` is the Make escape for runtime `$`)
  - `test_verify_seam_has_positive_assertion` — asserts exactly TWO `"BL-03 false-green"` markers in Makefile (one per compose file)
  - `test_demo_deviations_no_route_add` — asserts `"sudo route add"` absent AND `"/etc/hosts"` present in docs/DEMO-DEVIATIONS.md (BL-04)
  - Uses `_find_repo_root` walk-up pattern from `test_compose_override_alembic_mount.py`; runs HOST-SIDE because Makefile + docs are not bind-mounted into `./services/backend:/app`

### Modified

- **`Makefile`** — `e2e:` recipe (lines 148-160) and `verify-seam:` recipe (lines 219-228):
  - `e2e:` adds `@grep -E '^MOCK_LLM=1$$' .env >/dev/null 2>&1 || (echo "ERROR..." && exit 1)` precheck; `docker compose up -d --wait` → `docker compose -f docker-compose.yml up -d --wait`; drops `MOCK_LLM=1` shell prefix from the pytest line.
  - `verify-seam:` adds two `( ! grep -qE '^[[:space:]]+crm:[[:space:]]*$$' docker-compose{,.override}.yml ) || (echo "FAIL: crm: still present in ... (BL-03 false-green)" && exit 1)` guards inside the chained recipe, between the `rm -f *.bak` cleanup and `docker compose -f docker-compose.yml config --quiet`.
  - Help-table doc strings updated (e2e: now ends with `requires MOCK_LLM=1 backend; demo-shape`); `make help` still emits the e2e row correctly.

- **`docs/DEMO-DEVIATIONS.md`** — OpenAI-5xx bullet (lines 20-28):
  - Replaced 5-line bullet that referenced `sudo route add 127.0.0.1 api.openai.com` with an 11-line bullet that uses a fenced bash code block: `echo "127.0.0.1 api.openai.com" | sudo tee -a /etc/hosts` + `docker compose restart backend` (DNS cache reload) + portable cleanup line using `sudo sed -i.bak '/127.0.0.1 api.openai.com/d' /etc/hosts` (macOS) noting Linux drops the `.bak`.

- **`e2e/test_deviation_crm_down.py`** — appended 16 lines after the existing `body_text` assertion (line 86):
  - Defines `network_markers = ("Failed to fetch", "NetworkError", "net::")` allowlist.
  - Filters `console_errors` to `non_network_errors`.
  - Asserts `not non_network_errors` with a diagnostic message naming the offending strings.

## Decisions Made

- **`/etc/hosts` over `iptables` or `pf`:** `/etc/hosts` is portable across macOS and Linux without root-namespace gymnastics; `iptables -A OUTPUT -d ... -j DROP` would be Linux-only and `pf` (macOS) requires anchors. The `docker compose restart backend` step is necessary because containers cache DNS for the lifetime of the process; mapping `api.openai.com` after the backend booted does nothing without a restart.
- **Allowlist for network-error strings in crm-down test:** Stopping the CRM container will cause the user-FE to retry connections to it (via the backend), producing legitimate `Failed to fetch`/`NetworkError`/`net::` console messages. Asserting on ALL console errors would be brittle. The allowlist matches what Chromium emits across the browser stack (Chrome, Edge, etc.).
- **Foundation test runs from host, not container (B1 plan-checker fix):** The Makefile and `docs/DEMO-DEVIATIONS.md` live at the repo root, but `./services/backend:/app` is the only repo-root mount into the backend container. Adding a new bind-mount specifically for this test would regress plan 08-08's layout. The `_find_repo_root` walk-up handles host invocation cleanly.
- **Counted-match assertion on `BL-03 false-green` (==2, not >=2):** The verify-seam recipe must guard BOTH `docker-compose.yml` and `docker-compose.override.yml`. A future refactor that adds the assertion to only one compose file would still pass `>=2` if `==2` was intended; the counted-match catches partial regressions explicitly.

## Deviations from Plan

None — plan executed exactly as written.

The plan's `<verify>` for Task 3 stated `cd services/backend && uv run pytest tests/foundation/test_make_targets_contract.py -v`. This requires a `.env` file at the repo root and at `services/backend/.env` (because pydantic-settings reads `.env` relative to the current working directory, and the worktree's `services/backend/conftest.py` imports `app.settings.settings` at module load). Both copies are in the local worktree filesystem only (`.env` is `.gitignore`d at line 29 — confirmed via `git check-ignore -v`); they do not enter the commit and they mirror the operator's normal flow (`cp .env.example .env`).

## Issues Encountered

- **First-attempt commit landed in the wrong worktree (recovered).** An early commit ran via `cd /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo && git commit ...` instead of operating on the worktree at `.claude/worktrees/agent-afb5828c6d5e6e3bf/`. The commit `6e97c79` in the main repo was reverted via `git reset --soft HEAD~1` + `git reset HEAD .` + `git checkout -- Makefile`, restoring the main repo to its pre-execution state. Another parallel executor's in-progress files (`docker-compose.override.yml`, `services/backend/tests/cassettes/conftest.py`, `services/backend/tests/foundation/test_prometheus_retention_env.py`) were left untouched in the main repo's working tree as they were before the erroneous commit. All actual Task 1/2/3 work was then performed in this worktree and produced the three task commits listed above.

## User Setup Required

None — no external service configuration required. The fixes are entirely local to repo files (Makefile, docs, tests).

## Next Phase Readiness

- **TEST-04 (Playwright E2E) is now genuinely operator-runnable:** `make e2e` will refuse to launch against the real OpenAI API (env precheck) and guarantees demo-shape stack composition.
- **DEPL-02 / DEPL-03 fork posture unchanged but more trustworthy:** `make verify-seam` no longer reports green when the sed strip silently failed.
- **POL-03 demo deviations checklist** now has a working OpenAI-5xx scenario a presenter can actually execute.
- Foundation regression test means a future refactor that re-introduces any of the four issues fails immediately in `tests/foundation/`, before reaching the operator-facing surface area.

## Self-Check: PASSED

- File `services/backend/tests/foundation/test_make_targets_contract.py` — FOUND
- Commit `017656f` (Task 1: Makefile) — FOUND
- Commit `efcd423` (Task 2: DEMO-DEVIATIONS + crm-down) — FOUND
- Commit `18dcb67` (Task 3: foundation test) — FOUND
- Plan-level verification (BL-01/BL-03/BL-04/WR-01 grep checks + foundation pytest 4/4 PASS) — confirmed
- STATE.md / ROADMAP.md — NOT modified (per parallel-executor instruction)

---
*Phase: 08-observability-tooling-containerisation-demo-hardening*
*Completed: 2026-05-18*
