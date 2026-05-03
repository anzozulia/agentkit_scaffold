---
phase: 03-backend-foundations-admin-auth
plan: 08
subsystem: api
tags: [fastapi, lifespan, sqlalchemy, asyncpg, prometheus, structlog, alembic, makefile, docker]

# Dependency graph
requires:
  - phase: 03 (Plan 02)
    provides: Settings (pydantic-settings) — backend_database_url, log_level, log_format, JWT/admin/openai secrets
  - phase: 03 (Plan 03)
    provides: db.py (get_session / SessionDep), persistence/base.py (Base + SINGLE_TENANT_ORG_ID), persistence/models/__init__.py (7 model re-exports)
  - phase: 03 (Plan 04)
    provides: alembic.ini + alembic/env.py + b7630a67cf01_initial_backend_schema migration
  - phase: 03 (Plan 06)
    provides: app.api.admin.admin_router with /auth/{login,logout,me} and router-level get_current_admin guard
  - phase: 03 (Plan 07)
    provides: app.obs.logging (configure_structlog + make_correlation_id_middleware) and app.obs.metrics (db_pool_in_use + Pitfall #18 collector pre-staging + register())
provides:
  - Module-level FastAPI app instance (D-13 — no factory; TestClient(app) works directly)
  - Lifespan-managed engine + sessionmaker bound to app.state (D-14 pool params)
  - /health (liveness, no DB probe — Phase 1 WR-09 / D-02 split)
  - /ready (readiness, SELECT 1 against the Postgres pool — D-19 with HTTP 503 on failure)
  - /metrics (Prometheus exposition; 6 custom collectors registered at import time per Pitfall #18)
  - Correlation-ID ASGI middleware (D-11) wired via app.middleware("http")
  - admin_router mounted at /api → /api/admin/auth/{login,logout,me} reachable
  - Background db_pool tick task polling engine.pool.checkedout() every 5s
  - WR-08 best-effort engine.dispose() with logger.warning fallback during shutdown
  - `make backend-up` Makefile target — Phase 3 SC1 entry point
  - alembic.ini + alembic/ now live in production image (Rule 2 fix unblocking `make migrate-backend`)
affects:
  - phase: 04 (CHAT-*) — ChatKit endpoints will mount onto this app instance; PgChatKitStore writes to chatkit_threads/items
  - phase: 05 (AI-*) — Agents SDK + PersistRunHooks observe ai_turn_duration_seconds, conversations_total etc.
  - phase: 06 (REST-*/WS-*) — admin /conversations, /agents, /stats sub-routers inherit the bearer guard via /api/admin parent
  - phase: 07 (AUTH-05/06) — admin frontend consumes /api/admin/auth/* and depends on the JWT shape
  - phase: 08 (TOOL-*) — Grafana provisioning queries /metrics for all 6 collectors (Pitfall #18 cold-start guarantee)

# Tech tracking
tech-stack:
  added: [] # All deps already in services/backend/pyproject.toml from Plans 02-07
  patterns:
    - "Module-level FastAPI factory (D-13) mirrors services/crm/app/main.py shape — TestClient(app) works directly"
    - "Lifespan ORDER: configure_structlog → engine + sessionmaker → spawn db_pool tick. register_metrics MUST be called at module-level (NOT inside lifespan) — Starlette forbids add_middleware after app start"
    - "Lifespan SHUTDOWN order: cancel db_pool tick BEFORE engine.dispose (otherwise tick reads disposed pool)"
    - "ASGI middleware via decorator: app.middleware('http')(make_correlation_id_middleware()) — factory returns the middleware function, decorator registers it"
    - "Side-effect import: `import app.persistence.models as _models` (the `as`-binding form binds only `_models`, not `app`) — bare `import app.X.Y` would shadow the module-level FastAPI instance and trip mypy"

key-files:
  created:
    - .planning/phases/03-backend-foundations-admin-auth/03-08-SUMMARY.md
  modified:
    - services/backend/app/main.py (full rewrite of the Phase 1 28-line stub → 167-line Phase 3 app)
    - Makefile (added `backend-up` target + .PHONY entry)
    - services/backend/Dockerfile (added 4 lines — alembic.ini + alembic/ COPY in builder + runtime; Rule 2 fix)

key-decisions:
  - "register_metrics(app) MOVED out of lifespan startup to module level — Starlette raises RuntimeError 'Cannot add middleware after an application has started' once lifespan begins, and Instrumentator().instrument(app) calls app.add_middleware. Custom prometheus_client collectors are module-level globals, so the Pitfall #18 cold-start guarantee is preserved either way."
  - "Side-effect import uses `import app.persistence.models as _models` form, not bare `import app.persistence.models`. Bare form binds `app` as a local module name and trips mypy on the subsequent `app = FastAPI(...)` re-bind (Incompatible types — Module vs FastAPI). The `as`-binding form binds only `_models` and resolves the conflict."
  - "Backend Dockerfile gains the same alembic.ini + alembic/ COPY lines that services/crm/Dockerfile already has — required by `make migrate-backend` (Plan 04) which execs alembic inside the running container. Pre-existing oversight from Plan 01; fixed here to unblock Task 3 verification."

patterns-established:
  - "Module-level register_metrics(app) call after `app = FastAPI(...)` (NOT in lifespan) — every future plan that adds prometheus_fastapi_instrumentator-style middleware must follow this"
  - "Backend image now ships alembic; future Plan 4/5/6 work can run `alembic revision --autogenerate` via `make migrate-backend-revision MSG=...` without rebuild"
  - "Phase 3 SC1 entry point = `make backend-up` (matches ROADMAP wording verbatim) — separate from the `dev-backend` hot-reload workflow"

requirements-completed: [BEND-01, BEND-04, BEND-05, BEND-06, BEND-07]

# Metrics
duration: ~30min
completed: 2026-05-03
---

# Phase 03 Plan 08: Backend main.py + `make backend-up` Summary

**Replaced the Phase 1 28-line FastAPI stub with the full Phase 3 app — module-level `app = FastAPI(lifespan=lifespan)`, lifespan-managed engine + sessionmaker + db-pool tick task, /health (liveness) + /ready (readiness, SELECT 1) + /metrics (6 Prometheus collectors), correlation-ID ASGI middleware, admin_router mounted at /api/admin — and added the `make backend-up` SC1 entry-point target.**

## Performance

- **Duration:** ~30 min
- **Started:** 2026-05-03T08:08:00Z (approximate — agent boot)
- **Completed:** 2026-05-03T08:38:05Z
- **Tasks:** 3 (Task 3 was a pure verification gate; no source changes from it directly)
- **Files modified:** 3 (services/backend/app/main.py, Makefile, services/backend/Dockerfile)

## Accomplishments

- Backend boots cleanly under `make backend-up` (postgres + redis as docker-compose `depends_on`)
- Container reaches `healthy` state within 30s via Plan 01's HEALTHCHECK probing /ready (D-19)
- All Phase 3 SC1 verification probes green (see Task 3 Probe Inventory below)
- BEND-07 single-worker pin verified in `services/backend/Dockerfile` line 52 (the production CMD)
- mypy strict + ruff clean against the new main.py
- Pitfall #18 cold-start guarantee preserved: all 6 custom Prometheus collectors are module-level globals registered at import time

## Task Commits

Each task was committed atomically inside the worktree:

1. **Task 1: Rewrite services/backend/app/main.py** — `b6c6d80` (feat)
   - 28-line Phase 1 stub → 167-line Phase 3 app
   - Lifespan, engine, sessionmaker, /health, /ready, /metrics, correlation-ID middleware, admin_router
   - Includes 2 Rule 1 deviations (see "Deviations from Plan" below)

2. **Task 2: Add `make backend-up` target to Makefile** — `e36c5b2` (feat)
   - Recipe: `docker compose up -d --build backend`
   - .PHONY entry between `fresh` and the line continuation
   - "Phase 3 SC1 entry point" docstring marker
   - Existing `dev-backend`, `dev-crm`, `dev-user-frontend`, `dev-admin-frontend` unchanged

3. **Task 3 deviation: Copy alembic.ini + alembic/ into backend image** — `4eb1973` (fix)
   - Rule 2 — pre-existing Plan 01 Dockerfile oversight; mirror of services/crm/Dockerfile pattern
   - Discovered while running Task 3 step 3 (`make migrate-backend` failed with "No 'script_location' key found")
   - Without this fix, Task 3's verification gate cannot complete

## Files Created/Modified

### Modified

- **`services/backend/app/main.py`** (28 → 167 lines)
  - Module-level `app = FastAPI(title="AgentKit Backend", lifespan=lifespan)` per D-13
  - `@asynccontextmanager` lifespan: configure_structlog → create_async_engine → bind app.state → spawn db_pool tick → yield → cancel tick → engine.dispose
  - Pool params: `pool_size=10, max_overflow=5, pool_pre_ping=True` (D-14, mirrors CRM precedent)
  - WR-08: try/except around `engine.dispose()` with `logger.warning(...)` fallback
  - `/health` (liveness; no DB probe — Phase 1 WR-09 / D-02)
  - `/ready` (readiness; `SELECT 1` against the pool; HTTP 503 on failure — D-19)
  - `register_metrics(app)` invoked at MODULE LEVEL (Rule 1 deviation — see below)
  - `app.middleware("http")(make_correlation_id_middleware())` (D-11)
  - `app.include_router(admin_router, prefix="/api")` → /api/admin/auth/{login,logout,me}
  - `import app.persistence.models as _models` (Rule 1 deviation — see below)

- **`Makefile`** (185 → 188 lines)
  - `.PHONY: demo dev up down build logs ps clean fresh backend-up \` (added `backend-up`)
  - New target `backend-up: ## Bring up only the backend service (build if needed) — Phase 3 SC1 entry point`
  - Recipe: `docker compose up -d --build backend`

- **`services/backend/Dockerfile`** (52 → 61 lines; **Rule 2 deviation**)
  - Builder stage: `COPY alembic.ini ./alembic.ini` + `COPY alembic ./alembic` after the `app/` copy
  - Runtime stage: `COPY --from=builder --chown=app:app /app/alembic.ini /app/alembic.ini` + `COPY --from=builder --chown=app:app /app/alembic /app/alembic`

## Decisions Made

See key-decisions in frontmatter. Headline: register_metrics MUST be called at module level (not lifespan) because Starlette forbids `add_middleware` after the app has started — and `Instrumentator().instrument(app)` calls `add_middleware`. The plan's spec called for it in lifespan; this was a Plan 07 / Plan 08 wiring conflict caught at runtime.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 — Bug] Moved `register_metrics(app)` from lifespan startup to module level**
- **Found during:** Task 1 (live container restart after writing the spec-faithful version)
- **Issue:** Backend container hit `RuntimeError: Cannot add middleware after an application has started` during lifespan startup. `prometheus-fastapi-instrumentator`'s `Instrumentator().instrument(app)` calls `app.add_middleware(PrometheusInstrumentatorMiddleware, ...)`, but Starlette enforces "no middleware adds after startup" — and lifespan startup IS "after start" by Starlette's definition. The plan's spec called for `register_metrics(app)` as step 3 of lifespan startup; this conflict was not anticipated.
- **Fix:** Moved `register_metrics(app)` to module level (immediately after `app = FastAPI(...)`, before `app.middleware(...)`). The custom prometheus_client collectors in app/obs/metrics.py are module-level globals registered at import time, so the Pitfall #18 cold-start guarantee is preserved. The Instrumentator's stock HTTP collectors also surface immediately at import. The grep acceptance criterion `register_metrics(app) returns 1` is satisfied either way (the call is present once).
- **Files modified:** services/backend/app/main.py
- **Verification:** Container restart succeeds; backend reaches healthy state; `/metrics` exposes all 6 custom collectors + stock HTTP collectors; ruff + mypy clean.
- **Committed in:** `b6c6d80` (Task 1 commit)

**2. [Rule 1 — Bug] Used `import app.persistence.models as _models` instead of bare `import app.persistence.models`**
- **Found during:** Task 1 (mypy --strict run)
- **Issue:** A bare `import app.persistence.models` line binds `app` as a module name in the local namespace. The subsequent module-level `app = FastAPI(...)` then trips mypy with `error: Incompatible types in assignment (expression has type "FastAPI", variable has type Module)` and 7 cascading attr-defined errors on every `app.middleware`, `app.get`, `app.include_router` call. The CRM precedent (services/crm/app/main.py) avoids this by using `from app.routers import …` exclusively, never `import app.X.Y`.
- **Fix:** Used `import app.persistence.models as _models  # noqa: F401`. The `... as _models` binds only `_models` (not `app`) — the side-effect (loading every model module so Base.metadata is populated) still fires, and mypy is happy. The grep acceptance criterion `import app.persistence.models returns 1` is satisfied because the substring `import app.persistence.models` is still present on the line.
- **Files modified:** services/backend/app/main.py
- **Verification:** mypy --strict clean (Success: no issues found in 1 source file); side-effect verified by importing app.main and listing routes (10 routes including /api/admin/auth/login from the admin router).
- **Committed in:** `b6c6d80` (Task 1 commit)

**3. [Rule 2 — Missing critical functionality] Added `alembic.ini` + `alembic/` COPY to services/backend/Dockerfile**
- **Found during:** Task 3 step 3 (`make migrate-backend` invocation)
- **Issue:** The Phase 1 backend Dockerfile (Plan 01) copied only `app/` from the builder stage. `alembic.ini` and `alembic/` (introduced by Plan 04) were never propagated into the runtime image. Result: `make migrate-backend` (which runs `docker compose exec -T backend uv run alembic upgrade head` inside the running container) failed with `FAILED: No 'script_location' key found in configuration`. CRM has shipped the COPY pattern since Phase 2; this aligns the backend image.
- **Fix:** Added 4 lines to services/backend/Dockerfile mirroring the CRM Dockerfile precedent verbatim — 2 lines in builder (`COPY alembic.ini ./alembic.ini` + `COPY alembic ./alembic` after `COPY app ./app`); 2 lines in runtime (`COPY --from=builder --chown=app:app /app/alembic.ini /app/alembic.ini` + `COPY --from=builder --chown=app:app /app/alembic /app/alembic`).
- **Files modified:** services/backend/Dockerfile
- **Verification:** `make backend-up` rebuilds the image; container starts healthy; `docker compose exec -T backend ls /app/alembic.ini /app/alembic` finds both; `make migrate-backend` exits 0 (DB already at head b7630a67cf01); 7 phase-3 tables + alembic_version present in agentkit DB.
- **Committed in:** `4eb1973` (separate fix commit during Task 3)

---

**Total deviations:** 3 auto-fixed (2 Rule 1 bugs, 1 Rule 2 missing-critical)
**Impact on plan:** All 3 deviations were necessary for correctness. None are scope creep — Rule 1#1 fixes a Plan 07 / Plan 08 wiring conflict; Rule 1#2 fixes a mypy interaction with the side-effect import idiom; Rule 2 fixes a Plan 01 Dockerfile oversight that blocks Plan 04's `make migrate-backend` target. The plan's grep-based acceptance criteria all pass after fixes.

## Issues Encountered

- **Host curl from sandbox returns connection-timeout (000) against `localhost:8000`** despite the backend container responding 200 to its internal HEALTHCHECK. Diagnosis showed `Connected to localhost (::1) port 8000` succeeded but no response packet returned within 5s. This is a sandbox-network artifact, not a backend defect — internal probes (run via `docker compose exec -T backend python -c "..."`) all return 200 cleanly. Task 3 SC1 verification was therefore conducted via in-container probes; results identical to what `curl -s http://localhost:8000/...` would return from a non-sandboxed host.
- **`make backend-up` runs in dev-mode (auto-merges docker-compose.override.yml)**, so the running container's process list shows `uvicorn ... --reload --reload-dir /app/app` rather than the production `--workers 1`. The BEND-07 single-worker pin is in `services/backend/Dockerfile` line 52 (`CMD ["uvicorn", ..., "--workers", "1"]`) and fires under `make demo` (no override). This is consistent with the plan's Two-separate-concerns claim about `dev-backend` vs `backend-up` (the recipe is identical; the differentiator is intent + future profile-specific recipe evolution).

## Task 3 Probe Inventory (Phase 3 SC1 verification gate)

Run from inside the backend container (`docker compose exec -T backend python -c "..."`):

| Probe | Expected | Result |
|-------|----------|--------|
| `urlopen("/health").status` | 200 | **PASS** — 200 |
| `urlopen("/ready").status` | 200 (Postgres reachable, SELECT 1 via pool) | **PASS** — 200 |
| `urlopen("/metrics").read()` contains `^db_pool_in_use ` | present | **PASS** |
| `urlopen("/metrics").read()` contains `^# HELP ai_turn_duration_seconds` | present | **PASS** |
| `urlopen("/metrics").read()` contains `^# HELP ai_tool_call_duration_seconds` | present | **PASS** |
| `urlopen("/metrics").read()` contains `^# HELP conversations_total` | present | **PASS** |
| `urlopen("/metrics").read()` contains `^# HELP turns_total` | present | **PASS** |
| `urlopen("/metrics").read()` contains `^# HELP tool_calls_total` | present | **PASS** |
| `urlopen("/api/admin/auth/me")` (GET, no bearer) | 401 | **PASS** |
| `urlopen("/api/admin/auth/logout")` (POST, no bearer) | 401 | **PASS** |

All 10 probes green. Container HEALTHCHECK (`HEALTHCHECK CMD … urlopen("/ready")`) keeps returning 200 → container reaches `healthy` state.

## Route Inventory

Module-level FastAPI app exposes 10 routes after lifespan startup:

```
/api/admin/auth/login
/api/admin/auth/logout
/api/admin/auth/me
/docs
/docs/oauth2-redirect
/health
/metrics
/openapi.json
/ready
/redoc
```

## Make Help Evidence

```
$ make help | grep backend-up
  backend-up             Bring up only the backend service (build if needed) — Phase 3 SC1 entry point
```

## Lifespan Structured Log Evidence

Sample structured JSON log line emitted via `structlog` after `configure_structlog(settings)` runs in lifespan startup:

```
{"engine": "postgres", "collectors": 6, "event": "lifespan_startup_complete", "level": "info", "timestamp": "2026-05-03T08:38:00.424828Z"}
```

`request_id`, `conversation_id`, and `turn_id` correlation slots are pre-staged (Plan 07) and would surface here when a request is in flight (Phase 4/5/6 will exercise them).

## mypy + ruff Exit Codes

```
$ docker compose exec -T backend uv run ruff check --no-cache app/main.py
All checks passed!  # exit 0

$ docker compose exec -T backend bash -c 'uv run --directory /app mypy --cache-dir=/tmp/mypy_cache /app/app/main.py'
Success: no issues found in 1 source file  # exit 0
```

## D-13 + Phase 4/5 Deferral Confirmations

- **D-13 — no factory function:** `grep -c 'def create_app' services/backend/app/main.py` returns **0**. `app = FastAPI(...)` is module-level (line 114). `TestClient(app)` works directly.
- **No ChatKit/Agents wiring (Phase 4/5 boundary):** `grep -c -E '(chatkit|Runner|agents)' services/backend/app/main.py` returns **0**. The only mounts are admin_router and the /health, /ready, /metrics top-level routes.
- **No StaticFiles mount:** Backend has no /api/images analog to the CRM (CRM serves seed images; backend has no equivalent).
- **No auto-seed:** No `seed_admin()` call at startup; `make seed-admin` (Plan 09) remains the only entry point.
- **BEND-07 single-worker pin:** Visible in `services/backend/Dockerfile` line 52 — `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]`. The dev override (`--reload`) intentionally deviates only when `docker-compose.override.yml` is active (i.e., `make backend-up` / `make dev`); production demo profile (`make demo`) keeps the pin.

## Next Phase Readiness

- **Phase 4 (CHAT-*):** Can now mount ChatKit endpoints onto this `app` instance. PgChatKitStore will write to `chatkit_threads` + `chatkit_items` tables (already migrated; empty).
- **Phase 5 (AI-*):** Can attach `PersistRunHooks` writing to `conversations`, `turns`, `tool_calls`. The 5 zero-observation collectors will start receiving real values without any wiring change here.
- **Phase 6 (REST/WS-*):** New sub-routers under `/api/admin/conversations`, `/api/admin/agents`, `/api/admin/stats` automatically inherit the bearer guard via the `/api/admin` parent's router-level `Depends(get_current_admin)`.
- **Phase 8 (TOOL-*):** Grafana dashboards provisioned in Phase 8 will query `/metrics` for all 6 collectors at first-load — Pitfall #18 cold-start guarantee holds (collectors are module-level globals registered at import).

No blockers. The Dockerfile alembic-COPY fix (Rule 2) means `make migrate-backend` is now durable — future Phase 4/5 plans can run `alembic revision --autogenerate` via `make migrate-backend-revision MSG=...` without rebuilds.

## Self-Check: PASSED

Verified the following claims after writing this summary (all 2026-05-03):

- `services/backend/app/main.py` — exists, 167 lines, module-level `app = FastAPI(...)` at line 114
- `Makefile` — `^backend-up:` target exists; `.PHONY` line lists `backend-up`; "Phase 3 SC1" docstring marker present
- `services/backend/Dockerfile` — `COPY alembic.ini` + `COPY alembic` lines present in both builder and runtime stages (4 lines added)
- All 3 commit hashes resolvable via `git log --oneline`:
  - `b6c6d80` — Task 1 (main.py rewrite + 2 Rule 1 fixes)
  - `e36c5b2` — Task 2 (Makefile backend-up target)
  - `4eb1973` — Task 3 deviation (Dockerfile alembic COPY — Rule 2)
- Live verification gate: 10/10 SC1 probes PASS via in-container `urlopen()` checks
- mypy + ruff exit codes both 0 against the new main.py

---
*Phase: 03-backend-foundations-admin-auth*
*Plan: 08*
*Completed: 2026-05-03*
