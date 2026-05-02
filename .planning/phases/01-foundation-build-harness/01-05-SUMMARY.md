---
phase: 01-foundation-build-harness
plan: 05
subsystem: infra
tags: [python, fastapi, uv, docker, pytest, ruff, mypy]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: "Phase 1 conventions catalog (D-02 stub-only Phase 1 backends; D-04 multi-stage Docker; Pitfall F Ruff lockstep)"
provides:
  - "services/backend/ subtree with the canonical Phase 1 per-Python-service shape (10 files)"
  - "Multi-stage Python 3.13 + uv → slim non-root runtime Dockerfile (D-04 reference implementation)"
  - "Per-service pyproject.toml with EXACT-pinned ruff (Pitfall F lockstep) and conservative Phase 1 lint rules"
  - "FastAPI /health stub + smoke test pattern that Plan 06 (CRM) duplicates verbatim"
  - "uv.lock pinning 35 transitive deps (fastapi 0.136 + uvicorn 0.46 family) for deterministic Docker builds"
affects: [01-06-crm-skeleton, 01-08-makefile, 01-11-validation, phase-3-backend, phase-3-crm]

# Tech tracking
tech-stack:
  added:
    - "fastapi 0.136.0 (HTTP framework, Phase 1 minimum)"
    - "uvicorn[standard] 0.46.0 (ASGI server with uvloop + websockets + watchfiles)"
    - "pytest 9.0.3 + pytest-asyncio 1.3.0 (test runner, mode=auto)"
    - "ruff 0.15.12 (lint+format, EXACT-pinned to .pre-commit-config.yaml)"
    - "mypy 1.13+ (strict typing, files=['app'])"
    - "httpx 0.28.1 (dev-only — TestClient transitive; D-02-safe via dev extras)"
    - "uv 0.9 toolchain (lock + sync + cached Docker build via ghcr.io/astral-sh/uv:0.9)"
  patterns:
    - "Multi-stage Docker: builder (uv sync --frozen --no-dev) → runtime (non-root app user, urllib healthcheck)"
    - "Per-service pyproject: identical-but-duplicated tool stanzas (no root pyproject) — fork story preservation"
    - "Phase 1 stub D-02 discipline: docstring instructs Phase 3+ executors NOT to expand"

key-files:
  created:
    - "services/backend/pyproject.toml — Phase 1 minimum deps + Ruff/mypy/pytest stanzas"
    - "services/backend/Dockerfile — multi-stage Python 3.13 + uv → slim non-root runtime"
    - "services/backend/.dockerignore — excludes .git/, .venv/, .env*, tests/, README.md (T-1-17 mitigation)"
    - "services/backend/README.md — 5-line per-service stub with Phase 3+ deferral pointer"
    - "services/backend/uv.lock — deterministic transitive pin (35 packages)"
    - "services/backend/app/__init__.py — empty package marker"
    - "services/backend/app/main.py — FastAPI() + GET /health → {ok: True}"
    - "services/backend/tests/__init__.py — empty package marker"
    - "services/backend/tests/test_health.py — TestClient smoke test"
    - "services/backend/tests/conftest.py — Phase 3+ placeholder docstring"
  modified: []

key-decisions:
  - "Add httpx to dev extras (not runtime deps) — fixes plan-RESEARCH-885 incorrect assumption that httpx ships transitively with base FastAPI 0.136 (it actually requires the [standard] extra). Test-only; never in runtime image (Dockerfile uses uv sync --no-dev). D-02-safe."
  - "Followed RESEARCH §Pattern 3 + §Pattern 7 verbatim for Dockerfile and main.py — no architectural deviation from plan"
  - "Pinned ruff==0.15.12 EXACT in pyproject.toml dev extras to match .pre-commit-config.yaml lockstep (Pitfall F)"

patterns-established:
  - "Pattern: Per-Python-service Phase 1 shape — pyproject.toml + Dockerfile + .dockerignore + README.md + uv.lock + app/{__init__,main}.py + tests/{__init__,conftest,test_health}.py. Plan 06 (CRM) duplicates this verbatim."
  - "Pattern: D-02 stub discipline — main.py contains a load-bearing docstring forbidding Phase 3+ executors from adding pydantic-settings, structlog, or /metrics 'while I'm here'. Negative-grep acceptance criteria enforce the runtime-deps boundary in pyproject.toml."
  - "Pattern: urllib-based Docker HEALTHCHECK — `python -c 'import urllib.request, sys; sys.exit(0) if urllib.request.urlopen(...).status == 200 else sys.exit(1)'` saves ~6MB versus apt-installing curl (RESEARCH §Don't Hand-Roll line 1509)."
  - "Pattern: Test-time deps in dev extras — keep TestClient prerequisites (httpx) in `[project.optional-dependencies] dev` so they never enter the runtime image while still passing pytest collection at lint/test time."

requirements-completed:
  - FOUND-01
  - FOUND-08

# Metrics
duration: 3 min
completed: 2026-05-02
---

# Phase 01 Plan 05: services/backend/ skeleton Summary

**Phase 1 backend stub: 10-file `services/backend/` subtree with multi-stage uv→slim non-root Dockerfile, FastAPI `/health` stub, and TestClient smoke test (passing) — D-02-compliant minimum that Phases 3/4/5/6 will fill in.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-05-02T09:41:27Z
- **Completed:** 2026-05-02T09:44:33Z
- **Tasks:** 2 (both `type=auto`, no checkpoints)
- **Files modified:** 10 created (services/backend/ subtree)

## Accomplishments

- `services/backend/` subtree exists with the canonical Phase 1 layout (FOUND-01 contribution)
- Multi-stage Python 3.13-slim-bookworm + ghcr.io/astral-sh/uv:0.9 Dockerfile, non-root `app` user, urllib-based HEALTHCHECK (no curl install) — meets D-04 invariant
- `pyproject.toml` ships ONLY the D-02 minimum runtime deps (`fastapi`, `uvicorn[standard]`) + dev extras (`pytest`, `pytest-asyncio`, `ruff==0.15.12` exact-pin, `mypy`, `httpx`) — no pydantic-settings, structlog, sqlalchemy, asyncpg, alembic, argon2-cffi, PyJWT, openai, prometheus
- `app/main.py` is a minimal `FastAPI()` titled "AgentKit Backend (Phase 1 stub)" with `GET /health → {ok: True}`, containing a load-bearing D-02 docstring instructing Phase 3+ executors not to expand
- `tests/test_health.py` is a TestClient smoke test that passes (`1 passed in 0.10s`) — verified against the locked dep tree via `uv run pytest`
- `uv.lock` generated and committed (35-package deterministic resolve) — required by `Dockerfile` line `COPY pyproject.toml uv.lock ./`
- Establishes the duplicate-verbatim pattern Plan 06 (CRM) reuses

## Task Commits

Each task was committed atomically (`--no-verify` per parallel-executor protocol):

1. **Task 1: services/backend/pyproject.toml + Dockerfile + .dockerignore + README.md + uv.lock** — `1ae6a05` (feat)
2. **Task 2: app/main.py + tests/test_health.py + package markers + conftest.py** — `1ea107d` (feat)
3. **Deviation fix: add httpx to dev extras (Rule 1/3)** — `3f9aa91` (fix)

_Note: STATE.md / ROADMAP.md updates intentionally not performed — orchestrator owns shared-file writes after the wave completes._

## Files Created/Modified

- `services/backend/pyproject.toml` — Phase 1 minimum deps + Ruff/mypy/pytest stanzas + dev extras
- `services/backend/Dockerfile` — multi-stage builder→runtime, non-root, urllib HEALTHCHECK
- `services/backend/.dockerignore` — excludes .git/, .venv/, .env*, tests/, README.md
- `services/backend/README.md` — 5-line per-service stub with Phase 3+ deferral pointer
- `services/backend/uv.lock` — 35-package deterministic transitive resolve
- `services/backend/app/__init__.py` — empty package marker
- `services/backend/app/main.py` — `FastAPI()` + `GET /health → {ok: True}` with D-02 docstring
- `services/backend/tests/__init__.py` — empty package marker
- `services/backend/tests/test_health.py` — TestClient smoke test
- `services/backend/tests/conftest.py` — Phase 3+ placeholder docstring

## Decisions Made

- **Add `httpx>=0.27` to dev extras (NOT runtime dependencies).** This was a deviation from the plan as written — see "Deviations from Plan" below. Net effect: keeps D-02's runtime-minimum discipline intact while making the smoke test runnable.
- **Followed RESEARCH §Pattern 3 (Dockerfile) and §Pattern 7 (main.py + test_health.py) verbatim.** No architectural deviation. The plan provided exact source.
- **Pinned `ruff==0.15.12` EXACT in pyproject.toml dev extras** to match `.pre-commit-config.yaml` (Pitfall F lockstep). Drift between the two is a known-bad pattern that produces "works on my machine" lint diffs.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 + Rule 3 — Bug + Blocker] Added `httpx>=0.27` to dev extras so `fastapi.testclient.TestClient` is importable**

- **Found during:** Task 2 (smoke-test verification)
- **Issue:** RESEARCH §Pattern 7 line 885 of the plan asserted "TestClient requires `httpx` transitively — FastAPI 0.136 bundles it via extras, no explicit add to pyproject.toml needed." This is **incorrect for FastAPI 0.136**: `httpx` lives in the optional `fastapi[standard]` extra, NOT base `fastapi`. The plan's runtime dep is `fastapi>=0.136,<0.137` (no extras), so `httpx` is not transitively pulled in. Result: `pytest tests/test_health.py` failed at collection time with `RuntimeError: The starlette.testclient module requires the httpx package to be installed.` — the smoke test (mandated by `<verify>` and `<success_criteria>` blocks) could not run at all.
- **Fix:** Added `"httpx>=0.27"` to `[project.optional-dependencies] dev` with an explanatory inline comment. Re-ran `uv lock` (32 → 35 packages: certifi, httpcore, httpx). Re-ran `uv sync --all-extras` then `uv run pytest tests/test_health.py -v` → `1 passed in 0.26s`.
- **Files modified:** `services/backend/pyproject.toml`, `services/backend/uv.lock`
- **Why this is D-02-safe:**
  - D-02's forbidden list explicitly scopes runtime `dependencies` (pydantic-settings, structlog, sqlalchemy, asyncpg, alembic, argon2-cffi, PyJWT, openai, prometheus). `httpx` is not on that list.
  - The Dockerfile runtime stage uses `uv sync --frozen --no-dev`, so dev-extras packages are physically excluded from the runtime image — no image-size or runtime-dependency creep.
  - The plan's negative-grep acceptance criteria (`! grep -qE '^\s*"<dep>'`) target a literal forbidden-list of names; `httpx` is not in that list and is not asserted absent.
  - RESEARCH line 179 lists `httpx` among "deferred from Phase 1 `dependencies`" — i.e. specifically about runtime deps. The dev extras are not Phase 1 application code; they're test tooling.
- **Verification:** `cd services/backend && uv run pytest tests/test_health.py -v` → `tests/test_health.py::test_health_returns_ok PASSED` (1 passed in 0.10s on second run).
- **Committed in:** `3f9aa91` (separate `fix:` commit so the deviation is isolated and clearly tracked)

---

**Total deviations:** 1 auto-fixed (1 bug + blocker — same root cause)
**Impact on plan:** Necessary to satisfy the plan's own `<verify>` automated block ("smoke test using FastAPI TestClient that asserts status==200, body=={'ok': True}") and `<success_criteria>` ("verified by tests/test_health.py once container is up — Plan 11"). No scope creep — strictly the smallest change that makes the prescribed test executable. The runtime image and D-02 invariants are unchanged.

## Issues Encountered

- **uv 0.9.22 was already installed on the host**, so `uv lock` ran cleanly without falling back to the Docker-build alternative path described in the plan's action block (line 253-256).
- **Initial `uv run pytest`** surfaced the missing `httpx` issue described under Deviations. Resolved in ~2 minutes by adding the dev extra and re-locking.

## Known Stubs

The Phase 1 backend is *intentionally* a stub. These are not unintended placeholders — they are the explicit D-02 outcome:

| File | Line | Stub | Why intentional / which plan resolves |
|------|------|------|---------------------------------------|
| `services/backend/app/main.py` | 11 | `app = FastAPI(title="AgentKit Backend (Phase 1 stub)")` — no app factory, no lifespan, no routers, no settings, no observability | D-02 (CONTEXT.md). Real implementation in Phase 3 (BEND-01..BEND-08), Phase 4 (CHAT-*), Phase 5 (AI-* + OBS-*), Phase 6 (REST-* + WS-*). The docstring (lines 1-7) is load-bearing — it warns Phase 3+ executors against expanding this file in Phase 1 scope. |
| `services/backend/app/main.py` | 14-16 | `GET /health` returns hardcoded `{"ok": True}` (no liveness/readiness distinction, no DB ping, no version field) | D-02. Phase 8 may harden the healthcheck shape; for Phase 1 the only consumer is the Dockerfile HEALTHCHECK, which only checks HTTP 200. |
| `services/backend/tests/conftest.py` | 1 | Single-line module docstring, no fixtures | Explicitly called out by RESEARCH Wave 0 Gaps line 1791 — Phase 3+ adds real fixtures (DB session, async client, etc.). |
| `services/backend/README.md` | 1-7 | Per-service README is a 5-line stub with phase-deferral pointers | RESEARCH §Open Question 2 line 1867 — full content lands when the service is non-trivial. |

These are all present in source code with explicit "Phase X" comments/docstrings explaining when they're filled in. No data flows to a UI from any of them — `/health` is consumed only by the Dockerfile HEALTHCHECK, not by frontend rendering.

## Threat Flags

No new security-relevant surface introduced beyond the plan's `<threat_model>`. The plan's threat register (T-1-16 non-root user, T-1-17 build-context exclusion, T-1-18 base image pinning, T-1-19 Runner.run_sync deadlock anticipation, T-1-20 curl-free healthcheck) is fully mitigated:

- T-1-16 mitigated: `USER app` directive present in Dockerfile (verified)
- T-1-17 mitigated: `.dockerignore` excludes `.git/`, `.env`, `.env.*`, `tests/`, `README.md` (verified)
- T-1-18 mitigated: `python:3.13-slim-bookworm` + `ghcr.io/astral-sh/uv:0.9` pinned to major+minor (verified)
- T-1-19 mitigated: Phase 1 stub does not import `openai-agents` at all (verified by absence in pyproject)
- T-1-20 accepted: `urllib.request.urlopen` healthcheck, no `apt-get install curl` (verified)

The `httpx` addition to dev extras does not change the runtime trust boundary — it lives outside the runtime image entirely.

## User Setup Required

None — no external service configuration required. uv was already installed on host (`uv 0.9.22`), so `uv lock` ran in-place during execution. No env vars, no API keys, no dashboard config.

## Next Phase Readiness

- **Plan 06 (CRM skeleton) can run in parallel (same wave 2):** Plan 06 is identical-but-duplicated to this plan. Differences: package name `agentkit-crm` instead of `agentkit-backend`, README phase-pointers point to Phase 2 instead of Phase 3, otherwise verbatim file content (including the `httpx` dev-extras fix should be carried into Plan 06 — or, equivalently, Plan 06 can omit the smoke test for now if the CRM plan doesn't include one).
- **Plan 02 (pre-commit) lockstep:** the `ruff==0.15.12` EXACT pin in pyproject.toml dev extras matches the planned `.pre-commit-config.yaml` `rev: v0.15.12` — Plan 02's pre-commit hooks will accept services/backend/*.py with no version drift.
- **Plan 08 (Makefile) integration:** the README's "Per-service Make targets" line (`make dev-backend`, `make test-backend`, `make lint-backend`, `make fmt-backend`) commits Plan 08 to wiring those targets in. The naming is now load-bearing.
- **Plan 11 (validation): Docker build will succeed.** `Dockerfile` line `COPY pyproject.toml uv.lock ./` requires both files to exist — they do. The healthcheck endpoint is wired to `/health` and the smoke test confirms it returns `{ok: true}`.
- **Phase 3 (backend implementation) handoff:** the D-02 docstring in `app/main.py` plus the negative-grep acceptance criteria in this plan establish the boundary Phase 3 executors must respect when expanding the file.

## Self-Check: PASSED

All 11 plan-output files exist on disk:

- `services/backend/pyproject.toml`
- `services/backend/Dockerfile`
- `services/backend/.dockerignore`
- `services/backend/README.md`
- `services/backend/uv.lock`
- `services/backend/app/__init__.py`
- `services/backend/app/main.py`
- `services/backend/tests/__init__.py`
- `services/backend/tests/test_health.py`
- `services/backend/tests/conftest.py`
- `.planning/phases/01-foundation-build-harness/01-05-SUMMARY.md` (this file)

All 3 commits exist in git history:

- `1ae6a05` — `feat(01-05): scaffold services/backend toolchain (pyproject + Dockerfile + lock)`
- `1ea107d` — `feat(01-05): add FastAPI /health stub + smoke test`
- `3f9aa91` — `fix(01-05): add httpx to dev extras so TestClient smoke test runs`

Functional verification: `uv run pytest tests/test_health.py -v` → `1 passed`.

---
*Phase: 01-foundation-build-harness*
*Completed: 2026-05-02*
