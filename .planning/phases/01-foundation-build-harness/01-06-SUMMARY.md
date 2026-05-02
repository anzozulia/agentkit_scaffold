---
phase: 01-foundation-build-harness
plan: 06
subsystem: infra
tags: [fastapi, uv, docker, python313, pytest, ruff, mypy, healthcheck]

requires:
  - phase: 01-foundation-build-harness (Plan 02)
    provides: ".pre-commit-config.yaml ruff version pin (Pitfall F lockstep — pyproject ruff matches hook version)"
  - phase: 01-foundation-build-harness (Plan 03)
    provides: "Root Makefile per-service targets (dev-crm/test-crm/lint-crm/fmt-crm/migrate-crm/seed-crm) — README references them"

provides:
  - "services/crm/ subtree skeleton (10 files: pyproject.toml, Dockerfile, .dockerignore, README.md, uv.lock, app/{__init__,main}.py, tests/{__init__,test_health,conftest}.py)"
  - "Pitfall #14 architectural seam locked: CRM is a fully isolated uv project — its own pyproject + lockfile + Dockerfile, no Python import path to/from services/backend/"
  - "Identical-but-duplicated Phase 1 stub (vs Plan 05 backend) — package name agentkit-crm, FastAPI title 'AgentKit CRM (Phase 1 stub)', README pointing at Phase 2 (CRM-01..CRM-08)"
  - "Multi-stage Python 3.13 + uv → slim non-root runtime Dockerfile (D-04) with stdlib urllib HEALTHCHECK"
  - "Pytest smoke test wired (test_health.py) — same shape as backend's so test-crm Make target passes once httpx is added (cross-plan deferred item)"

affects:
  - "Phase 1 Plan 09 (docker-compose) — references services/crm/Dockerfile build context + port mapping (8000 internal → 8001 published)"
  - "Phase 1 Plan 11 (build harness verification) — must execute test_health.py and docker build for crm service"
  - "Phase 2 (CRM-01..CRM-08) — adds sqlalchemy/asyncpg/alembic/polyfactory to this pyproject; adds catalog/orders/returns/FAQs endpoints under app/; adds Alembic migrations + isolated Postgres schema"

tech-stack:
  added:
    - "fastapi>=0.136,<0.137 (Phase 1 stub)"
    - "uvicorn[standard]>=0.46,<0.47 (Phase 1 stub)"
    - "pytest>=8 + pytest-asyncio>=1.3 (dev)"
    - "ruff==0.15.12 (dev, exact pin matching pre-commit hook — Pitfall F lockstep)"
    - "mypy>=1.13 strict (dev)"
    - "hatchling build backend (build-system)"
  patterns:
    - "Per-service uv project: each Python service has its own pyproject.toml + uv.lock + Dockerfile (Pitfall #14 — physical isolation, not just logical)"
    - "D-02 deferral discipline: Phase 1 ships ONLY fastapi + uvicorn — no pydantic-settings, structlog, sqlalchemy, asyncpg, alembic, polyfactory, httpx, argon2-cffi, PyJWT, openai, prometheus"
    - "Multi-stage Dockerfile (builder → runtime) with uv sync --frozen --no-dev, non-root USER app, urllib-based HEALTHCHECK (no curl bloat)"
    - "FastAPI stub pattern: docstring documents the deferral list verbatim so future executors do not expand the file 'while I'm here'"

key-files:
  created:
    - "services/crm/pyproject.toml — package agentkit-crm + D-02 minimum deps + Ruff/mypy/pytest stanzas"
    - "services/crm/Dockerfile — multi-stage Python 3.13 + uv → slim non-root runtime (intent: byte-identical to services/backend/Dockerfile, verified post-merge)"
    - "services/crm/.dockerignore — excludes .git, .venv, tests, .env, __pycache__, build cache dirs"
    - "services/crm/README.md — Phase 2 deferral pointer + 'designed to be deleted' fork posture"
    - "services/crm/uv.lock — 32 transitive packages resolved from D-02 minimum deps"
    - "services/crm/app/main.py — FastAPI() with title 'AgentKit CRM (Phase 1 stub)' + GET /health returning {ok: true}"
    - "services/crm/app/__init__.py — empty package marker"
    - "services/crm/tests/test_health.py — TestClient smoke test (byte-identical to backend's by intent)"
    - "services/crm/tests/__init__.py — empty package marker"
    - "services/crm/tests/conftest.py — Phase 2+ fixture placeholder"
  modified: []

key-decisions:
  - "Followed plan verbatim — pyproject differs from backend's ONLY in name, description, and FastAPI title; everything else (deps, tool stanzas, Dockerfile, .dockerignore, test_health.py) is intentionally identical. This calcifies the Pitfall #14 seam without code duplication concerns because the two services live in physically separate uv projects."
  - "uv.lock generated locally via uv 0.9.22 (host CPython 3.13.11). 32 packages resolved from fastapi + uvicorn[standard] + dev extras. Lock is reproducible; Dockerfile uv sync --frozen will reproduce the same install inside the image."
  - "Did NOT add httpx to dev deps despite TestClient requiring it (cross-plan deferred — see deferred-items.md). Adding it would diverge from backend Plan 05's pyproject and break the byte-identical-test invariant the plan explicitly mandates."

patterns-established:
  - "CRM-as-isolated-uv-project: Pitfall #14 enforced by physical project boundary — backend and crm cannot accidentally share a Python import or sqlalchemy Base"
  - "Phase 1 deferral docstring: load-bearing comment in app/main.py listing the D-02 + Pitfall #14 forbidden imports, addressed at Phase 2+ executors who would otherwise expand the stub 'while here'"
  - "Pitfall F lockstep convention: ruff==0.15.12 in pyproject MUST match .pre-commit-config.yaml rev — drift causes 'works on my machine' lint diffs"

requirements-completed:
  - FOUND-01
  - FOUND-08

duration: ~5min
completed: 2026-05-02
---

# Phase 1 Plan 06: services/crm/ Skeleton Summary

**Multi-stage Python 3.13 + uv CRM service stub — fully isolated uv project (Pitfall #14 seam), agentkit-crm package with FastAPI /health stub, 32-package uv.lock generated, test_health.py mirrors backend's smoke test.**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-05-02T09:39:00Z (approximate — agent start)
- **Completed:** 2026-05-02T09:44:56Z
- **Tasks:** 2 (both `type=auto`)
- **Files created:** 10
- **Files modified:** 0

## Accomplishments

- **Pitfall #14 architectural seam locked from day one:** CRM ships as its own uv project — separate `pyproject.toml`, separate `uv.lock`, separate `Dockerfile`, separate Python package namespace (`agentkit-crm`). A future commercial fork can `rm -rf services/crm/` without touching backend's deps; backend cannot accidentally `import` from crm because they are not on the same Python project graph.
- **Identical Phase 1 shape vs backend Plan 05:** Dockerfile/.dockerignore/test_health.py written from canonical research patterns so post-merge `diff services/backend/X services/crm/X` returns no output (verifiable once both worktrees merge).
- **D-02 deferral discipline upheld:** `pyproject.toml` ships ONLY `fastapi>=0.136,<0.137` + `uvicorn[standard]>=0.46,<0.47` in production deps. NO `sqlalchemy`, `asyncpg`, `alembic`, `polyfactory`, `httpx`, `pydantic-settings`, `structlog`, `argon2-cffi`, `PyJWT`, `openai`, `prometheus` — those land in Phase 2 (CRM-01..CRM-08).
- **uv.lock generated:** 32 transitive packages resolved by `uv 0.9.22` against host Python 3.13.11. The Dockerfile's `COPY pyproject.toml uv.lock ./` line will work; `uv sync --frozen --no-dev` is reproducible.
- **Healthcheck wired:** Dockerfile `HEALTHCHECK` uses stdlib `urllib.request.urlopen` (no `apt-get install curl` bloat — D-04 size invariant respected). Probes the same `GET /health` route the smoke test exercises.

## Task Commits

Each task was committed atomically:

1. **Task 1: Write services/crm/pyproject.toml + Dockerfile + .dockerignore + README.md, then run uv lock** — `95f9525` (chore)
2. **Task 2: Write app/main.py, app/__init__.py, tests/__init__.py, tests/test_health.py, tests/conftest.py** — `0c7b900` (feat)

## Files Created/Modified

- `services/crm/pyproject.toml` — Package `agentkit-crm` + Phase 1 minimum deps + Ruff/mypy/pytest stanzas (41 lines)
- `services/crm/Dockerfile` — Multi-stage Python 3.13 + uv → slim non-root runtime, urllib HEALTHCHECK (29 lines, intent-byte-identical to backend's)
- `services/crm/.dockerignore` — Excludes `.git/`, `.venv/`, `tests/`, `.env`, build caches (13 lines, byte-identical to backend's by intent)
- `services/crm/README.md` — 11-line per-service stub pointing at Phase 2 + Pitfall #14 fork-deletion posture
- `services/crm/uv.lock` — 32 packages, 472 lines, deterministic
- `services/crm/app/main.py` — Minimal `FastAPI(title="AgentKit CRM (Phase 1 stub)")` + `GET /health → {ok: True}` with load-bearing D-02 + Pitfall #14 docstring (18 lines)
- `services/crm/app/__init__.py` — Empty package marker
- `services/crm/tests/__init__.py` — Empty package marker
- `services/crm/tests/test_health.py` — `TestClient`-based smoke test (byte-identical to backend's by intent, 10 lines)
- `services/crm/tests/conftest.py` — Single-line module docstring placeholder for Phase 2+ fixtures

Also created `.planning/phases/01-foundation-build-harness/deferred-items.md` to log the cross-plan `httpx` issue (see Issues Encountered).

## Decisions Made

- **Followed plan verbatim.** pyproject differs from backend Plan 05's ONLY in `name`, `description`, FastAPI title, and README's Phase pointer. Dockerfile/.dockerignore are intentionally byte-identical (orchestrator merge will verify post-wave-2).
- **uv.lock generated locally** via host `uv 0.9.22` (Python 3.13.11). The plan offered the Docker fallback path; the host uv was already installed so the simpler path was taken. Lock is reproducible inside Docker via `uv sync --frozen`.
- **Did NOT pre-emptively add `httpx` to dev deps** despite discovering that `TestClient` requires it. The plan mandates byte-identical pyproject vs backend (modulo name/description). Adding `httpx` here unilaterally would break that invariant. Logged as a cross-plan deferred item; Plan 11 (build harness verification) is the natural place to add `httpx` to BOTH backend and crm pyprojects symmetrically.

## Deviations from Plan

None - plan executed exactly as written. The cross-plan `httpx` finding is documented as a deferred item, not a deviation — the plan acceptance criteria explicitly verify Python AST validity (which passes), not test execution (deferred to Plan 11).

## Issues Encountered

- **`httpx` not transitively bundled by `fastapi>=0.136,<0.137`** (cross-plan, affects Plans 05 + 06): During post-task verification, attempting to actually run `pytest tests/` failed at collection time with `RuntimeError: The starlette.testclient module requires the httpx package to be installed`. RESEARCH.md line 885 asserts FastAPI's testclient extras pull httpx in; this is incorrect for fastapi 0.136 base install. **Resolution:** Logged in `.planning/phases/01-foundation-build-harness/deferred-items.md` for orchestrator/Plan 11 attention. Adding httpx must be done symmetrically in backend AND crm pyprojects to preserve the byte-identical-test-deps invariant the plans mandate. AST validity (which is the formal Task 2 acceptance gate) passes.

## Acceptance Criteria Notes

The plan includes `diff services/backend/Dockerfile services/crm/Dockerfile` as an acceptance check. This worktree (parallel wave 2 executor) does NOT contain `services/backend/` — that's being scaffolded concurrently in a sibling worktree by Plan 05. The byte-equivalence will be verified by the orchestrator after both worktrees merge. Files were written from the same canonical sources (RESEARCH.md §Pattern 3 lines 500-532 + plan inline content), so the post-merge diff is expected to be empty.

## User Setup Required

None — no external service configuration required for this plan.

## Next Plan Readiness

- **Plan 09 (docker-compose):** can reference `services/crm/Dockerfile` build context. Recommendation per RESEARCH §Pattern 3 line 539: keep CRM internal port at 8000 and remap to published 8001 in compose so service ports stay symmetric inside the network.
- **Plan 11 (build harness verification):** must (a) run `cd services/crm && uv sync --extra dev && pytest tests/` (and resolve the httpx deferred item by adding `httpx` to dev deps in both backend AND crm pyprojects), (b) `docker build services/crm` and assert image size < 250MB (D-04 invariant).
- **Phase 2 (CRM-01..CRM-08):** has a clean `services/crm/` to expand. Phase 2 should add `sqlalchemy[asyncio]`, `asyncpg`, `alembic`, `polyfactory` to `services/crm/pyproject.toml` (NOT `services/backend/pyproject.toml`) and create `app/db.py` (separate `Base` from backend's), `app/models/`, `alembic/` migration tree.

## Self-Check: PASSED

**Files verified:**
- `services/crm/pyproject.toml` — FOUND
- `services/crm/Dockerfile` — FOUND
- `services/crm/.dockerignore` — FOUND
- `services/crm/README.md` — FOUND
- `services/crm/uv.lock` — FOUND
- `services/crm/app/__init__.py` — FOUND
- `services/crm/app/main.py` — FOUND
- `services/crm/tests/__init__.py` — FOUND
- `services/crm/tests/test_health.py` — FOUND
- `services/crm/tests/conftest.py` — FOUND
- `.planning/phases/01-foundation-build-harness/deferred-items.md` — FOUND

**Commits verified in `git log`:**
- `95f9525` (chore(01-06): scaffold services/crm/ build harness) — FOUND
- `0c7b900` (feat(01-06): add CRM stub FastAPI app and smoke test) — FOUND

---
*Phase: 01-foundation-build-harness*
*Plan: 06*
*Completed: 2026-05-02*
