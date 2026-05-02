---
phase: 1
slug: foundation-build-harness
status: accepted
nyquist_compliant: true
wave_0_complete: true
created: 2026-05-02
verified: 2026-05-02
verification_record: .planning/phases/01-foundation-build-harness/01-VERIFICATION.md
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.
> Sourced from `01-RESEARCH.md` §"Validation Architecture".

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework (backend / crm)** | pytest 8.x + pytest-asyncio 1.3.0 (in container, via `uv run pytest`) |
| **Framework (FE)** | Vitest 4.x — wired in `package.json` Phase 1; placeholder tests until Phase 7 |
| **Hook tests** | Bash fixture scripts under `tests/foundation/` (host-run, exercise `pre-commit run --files <fixture>`) |
| **Config file** | Per-service `pyproject.toml` `[tool.pytest.ini_options]`; FE `vite.config.ts`; root `.pre-commit-config.yaml` |
| **Quick run command** | `make lint` + `make test-<svc>` for the touched service |
| **Full suite command** | `make test` (runs backend + crm + placeholder FE) |
| **Phase-acceptance command** | `bash tests/foundation/test_demo_health.sh` (the integration anchor) |
| **Estimated runtime** | ~30s for `make test` (Phase 1 has only stub-health tests); ~90s for `tests/foundation/test_demo_health.sh` (cold compose up + grace period) |

---

## Sampling Rate

- **After every task commit:** `make lint` + `make test-<svc>` if the task touched a service.
- **After every plan wave:** `make test` (full suite) + `make lint`.
- **Before `/gsd-verify-work`:** Full Phase 1 acceptance battery — every test in the per-task verification map below — must pass on a **freshly-cloned worktree**.
- **Max feedback latency:** ~30s for per-task; ~90s for the demo-health integration test (the only "slow" loop in Phase 1).

---

## Per-Task Verification Map

> Filled in after `/gsd-plan-phase` produces PLAN.md files. Until then, this is the requirement-level map sourced from RESEARCH.md §"Phase Requirements → Test Map". Each row maps to a `<task>` in a forthcoming PLAN.md; the planner is responsible for assigning task IDs.

| Req ID | Behavior | Test Type | Automated Command | File Exists | Status |
|--------|----------|-----------|-------------------|-------------|--------|
| FOUND-01 | `services/{backend,crm,user-frontend,admin-frontend}/` directories exist with canonical structure | smoke | `test -d services/backend/app && test -d services/crm/app && test -d services/user-frontend/src && test -d services/admin-frontend/src` | ✅ W0 | ✅ green |
| FOUND-02 | Root Makefile has all D-06 targets and `make help` lists them with one-line descriptions | smoke | `make help \| grep -E "(demo\|dev\|up\|down\|build\|logs\|ps\|clean\|fresh\|lint\|fmt\|test\|migrate\|seed\|e2e)" \| wc -l \| awk '$1 >= 12 {exit 0} {exit 1}'` | ✅ W0 | ✅ green |
| FOUND-04 | `.env.example` at root documents every variable; no per-service `.env*` in git | smoke | `test -f .env.example && ! find services -name '.env*' -not -name '.env.example' \| grep .` | ✅ W0 | ✅ green |
| FOUND-05a | Pre-commit blocks Ruff violations | unit (fixture) | `bash tests/foundation/test_precommit_ruff.sh` | ✅ W0 | ✅ green |
| FOUND-05b | Pre-commit blocks ESLint / Prettier violations | unit (fixture) | `bash tests/foundation/test_precommit_prettier.sh` | ✅ W0 | ✅ green |
| FOUND-05c | Pre-commit blocks secret patterns (D-10 — gitleaks) | unit (fixture) | `bash tests/foundation/test_precommit_secret.sh` | ✅ W0 | ✅ green |
| FOUND-05d | Pre-commit blocks `Runner.run_sync(` (D-11 — grep hook) | unit (fixture) | `bash tests/foundation/test_precommit_run_sync_ban.sh` | ✅ W0 | ✅ green |
| FOUND-06 | `org_id` ADR exists at `docs/adr/0001-org-id-convention.md` | smoke | `test -f docs/adr/0001-org-id-convention.md && grep -q "org_id" docs/adr/0001-org-id-convention.md` | ✅ W0 | ✅ green |
| FOUND-07 | `FORK_CHECKLIST.md` at repo root with the 5 sections | smoke | `test -f FORK_CHECKLIST.md && [ "$(grep -cE '^## (1\\.\|2\\.\|3\\.\|4\\.\|5\\.)' FORK_CHECKLIST.md)" = "5" ]` | ✅ W0 | ✅ green |
| FOUND-08a | `make demo` starts all containers healthy from a clean clone | integration (container) | `bash tests/foundation/test_demo_health.sh` | ✅ W0 | ✅ green |
| FOUND-08b | `make help` lists every dev/ops target with descriptions (≥18 documented per D-06) | smoke | `make help \| awk '$2 != "" {count++} END {exit (count >= 18) ? 0 : 1}'` | ✅ W0 | ✅ green |
| D-04 (Dockerfile shape) | Backend runtime image is slim multi-stage (no build-essential / uv binary), <250MB | integration | `docker build -t agentkit-backend services/backend && docker image inspect agentkit-backend --format '{{.Size}}' \| awk '$1 < 250000000 {exit 0} {exit 1}'` | ✅ W0 | ✅ green |
| D-05 (Compose split) | `make demo` uses base only; `make dev` auto-merges override.yml with `--reload` | integration | `make demo && [ $(docker compose -f docker-compose.yml config --services \| wc -l) -eq 6 ] && make down && make dev && grep -q "command:.*--reload" <(docker compose config)` | ✅ W0 | ✅ green |
| FOUND-08 (health stub) | Backend `/health` returns `{"ok": true}` | unit (TestClient) | `cd services/backend && uv run pytest tests/test_health.py` | ✅ W0 | ✅ green |
| FOUND-08 (health stub) | CRM `/health` returns `{"ok": true}` | unit (TestClient) | `cd services/crm && uv run pytest tests/test_health.py` | ✅ W0 | ✅ green |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

Test infrastructure that must exist before any acceptance command above can run. The planner MUST create a Wave 0 plan covering these.

- [x] `tests/foundation/test_precommit_ruff.sh` — fixture-based pre-commit Ruff hook test
- [x] `tests/foundation/test_precommit_prettier.sh` — fixture-based pre-commit Prettier hook test
- [x] `tests/foundation/test_precommit_secret.sh` — fixture-based gitleaks test (covers D-10)
- [x] `tests/foundation/test_precommit_run_sync_ban.sh` — fixture-based grep ban test (covers D-11)
- [x] `tests/foundation/test_demo_health.sh` — `make demo` + assert all containers healthy after grace period
- [x] `services/backend/tests/test_health.py` — smoke test for `/health` (FastAPI TestClient)
- [x] `services/backend/tests/conftest.py` — empty placeholder for Phase 3+ shared fixtures
- [x] `services/crm/tests/test_health.py` — identical to backend's
- [x] `services/crm/tests/conftest.py` — empty placeholder
- [x] **Host framework install:** `pre-commit` on the developer host (one-time per laptop) — covered by README quick-start, no Wave 0 task needed
- [x] **Container framework install:** `pytest` + `pytest-asyncio` listed in each Python service's `pyproject.toml` `[tool.dev]` deps — created when the `pyproject.toml` lands

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| `make demo` from a *literally fresh* clone (no Docker layer cache) | FOUND-08a | Cache state cannot be authentically reproduced inside an existing worktree; periodically validated on a clean checkout | `git clone <repo> /tmp/agentkit-fresh && cd /tmp/agentkit-fresh && time make demo` — record cold time, expect 4–8 min on first run |
| Editor experience: opening `services/backend/app/main.py` and `services/user-frontend/src/main.tsx` in VS Code shows correct linter/formatter hints from per-service configs | FOUND-05 (DX) | Editor integration is not scriptable in pre-commit; inspected by hand once per Phase 1 ship | Open each file, save, observe Ruff / ESLint / Prettier underlines and on-save autoformat |
| Documentation legibility: `docs/adr/0001-org-id-convention.md`, `docs/branching.md`, `docs/testing/llm-mocking.md`, `FORK_CHECKLIST.md` read coherently and can be followed by a fork operator | FOUND-06, FOUND-07 (quality, not existence) | Subjective prose review; existence is automated above | Read each end-to-end, verify the worked example (org_id migration pattern) is correct, no broken cross-links |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references (the 9 fixture / smoke files above)
- [x] No watch-mode flags in any test command
- [x] Feedback latency < 90s (the demo-health integration is the longest)
- [x] `nyquist_compliant: true` set in frontmatter once planner has assigned task IDs and per-task commands

**Approval:** accepted (2026-05-02; see `01-VERIFICATION.md` — 16/16 criteria green)
