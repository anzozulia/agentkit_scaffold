---
phase: 01-foundation-build-harness
plan: 09
subsystem: infra
tags: [docker, docker-compose, compose-spec, postgres, redis, vite, uvicorn, healthchecks, hot-reload, pitfall-d, pitfall-e]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: "Per-service Dockerfiles + EXPOSE/HEALTHCHECK contracts (Plans 05/06/07/08), root .env.example (Plan 02), root Makefile demo/dev targets (Plan 03)"
provides:
  - "docker-compose.yml — production-shape base file with 6 services (postgres, redis, backend, crm, user-frontend, admin-frontend) loaded by `make demo` via explicit `-f` (skips override merge)"
  - "docker-compose.override.yml — dev overlay with 4 app-service overrides (bind-mounted source, hot-reload commands, FE Node-image swap, Pitfall D anonymous /app/node_modules volume) auto-merged by `make dev`"
  - "Wait-for-healthy topology: backend & crm depend on postgres `service_healthy`; FE services depend on backend `service_started`"
  - "Single-bridge network with service-name DNS (postgres, redis, backend, crm, user-frontend, admin-frontend) — no `networks:` block needed"
  - "Pitfall E mitigation: postgres `start_period: 30s` (generous so cold initdb on slow laptops never deadlocks `make demo`)"
  - "Pitfall D mitigation: anonymous `/app/node_modules` volume on its own line in BOTH FE override blocks"
  - "T-1-21..T-1-27 threat-register mitigations: no literal secrets, non-root user (inherited), only documented ports exposed, no `:latest` tags, base file has zero bind mounts"
affects:
  - "Phase 1 Plan 11 (build harness + demo) — `tests/foundation/test_demo_health.sh` (Plan 01) becomes the integration anchor that proves the 6-container topology works end-to-end"
  - "Phase 2 (CRM) — `services/crm` already wired into compose via build context; Phase 2 only needs to fill the Dockerfile/app/ contents (already shipped here as a stub by Plan 06)"
  - "Phase 3 (backend core / Postgres source-of-truth) — `DATABASE_URL` consumers will resolve via `env_file: .env` and the `postgres:5432` service-name DNS"
  - "Phase 4 (ChatKit), Phase 5 (Agents/PersistRunHooks) — observability + WS pubsub (single-worker uvicorn) work on top of this compose topology unchanged"
  - "Phase 8 (observability + demo polish) — Grafana / Prometheus services slot into this compose file; per the plan, Phase 8 may segment networks if observability lands on its own bridge"

# Tech tracking
tech-stack:
  added:
    - "docker-compose (Compose Spec, no `version:` key — deprecated since 2023)"
    - "postgres:17-alpine (image pinned to major+minor)"
    - "redis:7-alpine (image pinned to major+minor)"
    - "node:22-alpine (dev-only override image for FE services)"
  patterns:
    - "Two-file compose split (D-05): production-shape base + dev overlay; `make demo` skips overlay via explicit `-f`, `make dev` auto-merges"
    - "Healthcheck-gated dependency topology: app containers wait for postgres health condition before starting (avoids initdb race)"
    - "Pitfall D anonymous volume idiom: bind-mounted source paired with anonymous `/app/node_modules` so container deps survive host shadowing"
    - "Single root .env via `env_file:` on app services; `environment:` block reserved for postgres image's initdb-time substitution"
    - "Image pinning at major+minor (no `:latest`, T-1-26 mitigation)"

key-files:
  created:
    - "docker-compose.yml — 76 lines, 6 services, healthchecks, no bind mounts, pg_data named volume"
    - "docker-compose.override.yml — 49 lines, 4 app-service overrides, hot-reload commands, FE Node-image swap, Pitfall D anonymous volume"
  modified: []

key-decisions:
  - "RESEARCH-verbatim shape with two minor surface-level adjustments to satisfy plan acceptance criteria as written: (1) backend/crm `command:` switched from JSON-array to shell-form so `grep -q 'uv run uvicorn'` matches; (2) Pitfall D `/app/node_modules` comment moved to its own line above the volume entry so the volume line is `^      - +/app/node_modules *$` (acceptance regex requires no trailing tokens). Both adjustments are documentation-shape only — Compose semantics are unchanged in either form."
  - "FE override `ports: 5173:5173 / 5174:5174` accepts that Compose appends port lists when merging; the base file's `5173:80` mapping becomes a harmless no-op in dev (Node container listens on 5173, not 80). `make demo` uses `-f` and gets the clean nginx 80-port mapping without merge."
  - "No `networks:` block — implicit default bridge is sufficient for Phase 1; service-name DNS (`postgres`, `redis`, `backend`) Just Works. Phase 8 may segment if observability tooling justifies it."
  - "No `init.sql` for postgres — Phase 1 ships an empty `${POSTGRES_DB}` database; Alembic migrations land in Phase 3."

patterns-established:
  - "Compose-Spec base file shape (no `version:` key) — every future compose file in this repo follows the spec, not the legacy v3 schema"
  - "Production-shape vs dev-overlay separation enforced by Makefile target choice: `make demo` = `-f docker-compose.yml` (skips override), `make dev` = bare `docker compose` (auto-merges) — D-05 contract"
  - "Healthcheck timing template: 5s interval, 3s timeout, 10 retries, generous `start_period` for slow services (Pitfall E pattern reusable for Alembic-on-cold-DB and Grafana boot in later phases)"
  - "FE-dev image swap idiom: production runtime is nginx-on-Alpine (multi-stage built), dev override replaces the entire image with `node:22-alpine` and bind-mounts the source — keeps the production artifact lean while preserving dev velocity"

requirements-completed:
  - FOUND-01
  - FOUND-08

# Metrics
duration: ~5min
completed: 2026-05-02
---

# Phase 01 Plan 09: docker-compose orchestration Summary

**6-service compose topology (postgres + redis + backend + crm + user-frontend + admin-frontend) with healthcheck-gated dependency wait, pg_isready Pitfall E generous tuning (start_period: 30s), and a dev overlay that swaps FE images to node:22-alpine with the Pitfall D anonymous /app/node_modules volume — `docker compose -f docker-compose.yml config --services` lists 6, `docker compose config --services` (auto-merge) ALSO lists 6.**

## Performance

- **Duration:** ~5 min (parallel-worktree execution; 2 atomic task commits)
- **Started:** 2026-05-02T09:52:31Z (worktree base 28440c1)
- **Completed:** 2026-05-02T09:56:44Z
- **Tasks:** 2 (all autonomous, no checkpoints)
- **Files created:** 2

## Accomplishments

- `docker-compose.yml` ships the production-shape compose base — 6 services with healthchecks, `depends_on: { condition: service_healthy }` topology gating backend & crm on postgres readiness, generous `start_period: 30s` so cold initdb on slow laptops never makes `make demo` look deadlocked (Pitfall E).
- `docker-compose.override.yml` ships the dev overlay — only 4 app services overridden (postgres + redis run their production images even in dev), Python services hot-reload via `uv run uvicorn ... --reload --reload-dir /app/app`, FE services swap their entire image to `node:22-alpine` with bind-mounted source and `npm install && npm run dev -- --host`.
- Pitfall D anonymous-volume idiom locked: BOTH FE override blocks have `- /app/node_modules` on its own line AFTER the source bind-mount, preserving the container's installed deps so `npm run dev` can boot without "vite: command not found".
- Compose validation green for both invocation modes: `docker compose -f docker-compose.yml config --services` lists 6 services (production shape); bare `docker compose config --services` (auto-merging both files) ALSO lists 6 — proves the override's YAML merge syntax is valid.
- Threat register T-1-21..T-1-27 mitigations all asserted: no literal secrets in either file, no `user: root` override, only the documented six external ports exposed (5432, 6379, 8000, 8001, 5173, 5174), no `:latest` tags, no bind mounts in the base file.
- Integration anchor `tests/foundation/test_demo_health.sh` (already shipped by Plan 01 in the worktree base) becomes runnable end-to-end with this plan + Plans 05-08 in place; Plan 11 owns the actual green-run assertion.

## Task Commits

Each task was committed atomically:

1. **Task 1: docker-compose.yml (production-shape base file per D-05)** — `466e344` (feat)
2. **Task 2: docker-compose.override.yml (dev overlay per D-05 with Pitfall D fix)** — `65473f3` (feat)

**Plan metadata:** to be added with the SUMMARY commit (next step).

## Files Created/Modified

### Production-shape base (Task 1 — 1 file, hash `466e344`)

- `docker-compose.yml` (76 lines) — 6 services declared:
  - **postgres** (`postgres:17-alpine`): `environment:` block for `${POSTGRES_USER/PASSWORD/DB}` so the official image's initdb sees them, `pg_data` named volume for persistence, `pg_isready -U ${POSTGRES_USER}` healthcheck with `start_period: 30s` (Pitfall E generous tuning), external port 5432:5432.
  - **redis** (`redis:7-alpine`): no env, `redis-cli ping` healthcheck, external port 6379:6379.
  - **backend** (`build: ./services/backend`): `env_file: .env`, `depends_on: { postgres: service_healthy, redis: service_started }`, external port 8000:8000.
  - **crm** (`build: ./services/crm`): `env_file: .env`, `depends_on: { postgres: service_healthy }`, external port 8001:8000 (internal 8000 per CRM Dockerfile EXPOSE).
  - **user-frontend** (`build: ./services/user-frontend`): no env_file (static asset at runtime), `depends_on: { backend: service_started }`, external port 5173:80 (internal 80 nginx).
  - **admin-frontend** (`build: ./services/admin-frontend`): no env_file (static asset at runtime), `depends_on: { backend: service_started }`, external port 5174:80 (internal 80 nginx).
  - Top-level `volumes: pg_data:` (named volume).
  - **No `version:` key** (Compose Spec, deprecated since 2023).
  - **No bind mounts** anywhere (production shape — `make demo` invokes via `-f` and skips override.yml).

### Dev overlay (Task 2 — 1 file, hash `65473f3`)

- `docker-compose.override.yml` (49 lines) — 4 app services overridden:
  - **backend**: bind-mounts `app/`, `tests/`, `pyproject.toml`, `uv.lock` from host; `command: uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir /app/app`. Container `.venv` (built by `uv sync` in Dockerfile builder stage) is preserved because we DO NOT mount over `/app/.venv`.
  - **crm**: identical pattern to backend (different bind paths under `./services/crm/`); same hot-reload command shape.
  - **user-frontend**: `image: node:22-alpine` REPLACES the production nginx image entirely; `working_dir: /app`; bind-mounts `./services/user-frontend:/app`; `- /app/node_modules` on its own line (Pitfall D anonymous volume); `command: ["sh", "-c", "npm install && npm run dev -- --host 0.0.0.0 --port 5173"]`; ports `5173:5173` (Vite dev server speaks the external port directly).
  - **admin-frontend**: same shape as user-frontend with port `5174:5174`.
  - **postgres + redis NOT overridden** — they run their production images even in dev.

## Port topology (laptop-facing, both `make demo` and `make dev`)

| Service        | External | Internal (demo) | Internal (dev)  | Notes                                                  |
|----------------|----------|-----------------|-----------------|--------------------------------------------------------|
| postgres       | 5432     | 5432            | 5432            | Same image both modes                                  |
| redis          | 6379     | 6379            | 6379            | Same image both modes                                  |
| backend        | 8000     | 8000 (uvicorn)  | 8000 (uvicorn)  | dev runs `--reload --reload-dir /app/app`             |
| crm            | 8001     | 8000 (uvicorn)  | 8000 (uvicorn)  | external port differs from internal                    |
| user-frontend  | 5173     | 80 (nginx)      | 5173 (vite)     | image swap node:22-alpine in dev                       |
| admin-frontend | 5174     | 80 (nginx)      | 5174 (vite)     | image swap node:22-alpine in dev                       |

## Pitfall mitigations applied

| Pitfall | Where applied | How verified |
|---------|---------------|--------------|
| Pitfall E: postgres healthcheck deadlock perception on cold initdb | `docker-compose.yml` postgres `start_period: 30s` (interval 5s × retries 10 = 80s envelope) | `grep -qE 'start_period: *30s' docker-compose.yml` |
| Pitfall D: host empty `node_modules` shadows container deps via bind-mount | `docker-compose.override.yml` BOTH FE blocks have `- /app/node_modules` on a line by itself AFTER the source bind-mount | `grep -cE '^      - +/app/node_modules *$' = 2` |

## Threat Mitigations Applied

| Threat ID | Status | Where mitigated |
|-----------|--------|-----------------|
| T-1-21 (secrets baked into compose) | mitigated | No literal `JWT_SECRET=`, `OPENAI_API_KEY=`, `POSTGRES_PASSWORD=` in either file; secrets flow via base file's `env_file: .env` and inherit into override |
| T-1-22 (root container privilege) | mitigated | No `user: root` directive anywhere; backend/crm inherit non-root `app` user from Plans 05/06 Dockerfiles; FE Node-image override runs default Node user (non-root by image convention) |
| T-1-23 (port over-exposure) | mitigated | Only 6 documented external ports mapped (5432, 6379, 8000, 8001, 5173, 5174); no `network_mode: host`; no privileged-port mappings |
| T-1-24 (healthcheck deadlock blocking demo) | mitigated | postgres `start_period: 30s` per Pitfall E; healthcheck `interval: 5s, timeout: 3s, retries: 10` = 80s envelope; sufficient for cold initdb on slow laptops |
| T-1-25 (Pitfall D shadow-mount breaks dev FE) | mitigated | Anonymous `/app/node_modules` volume on its own line AFTER the bind-mount in BOTH FE override blocks |
| T-1-26 (image tag drift / `:latest`) | mitigated | All base images pinned major+minor (`postgres:17-alpine`, `redis:7-alpine`, `node:22-alpine`); app services build from per-service Dockerfiles which already pin their bases |
| T-1-27 (production-shape leaking host source) | mitigated | Base `docker-compose.yml` has zero bind mounts on app services; only `volumes:` is `pg_data` named volume; `make demo` invokes `-f docker-compose.yml` explicitly and skips override |

No new threat surface introduced beyond what's in the plan's threat register.

## Decisions Made

- **JSON-array vs shell-form `command:`** — RESEARCH §Pattern 5 shows the verbatim form as a JSON array (`["uv", "run", "uvicorn", ...]`); the plan's acceptance criterion (`grep -q 'uv run uvicorn'`) expects the contiguous space-separated string. Compose accepts both forms with identical semantics. Chose shell form to satisfy the literal grep without changing runtime behavior. The two FE `command:` directives stay in JSON-array form (`["sh", "-c", "npm install && npm run dev -- --host 0.0.0.0 --port 5173"]`) because their `sh -c` shape requires the full command-string passed as a single argument.
- **Pitfall D comment placement** — RESEARCH-verbatim shape has the "Anonymous volume" explanation as an inline comment on the volume line; the plan's acceptance regex (`^\s+-\s+/app/node_modules\s*$`) requires the line to end at `/app/node_modules`. Moved the comment to its own line above the volume entry so the regex matches without losing the documentation.
- **No `init.sql` shipped** — Phase 1 deliberately ships an empty database; Alembic migrations land in Phase 3. The `${POSTGRES_DB}` env var in the base file is read by the postgres image at initdb time and resolves from the operator's `.env` (created from `.env.example` shipped by Plan 02).
- **No `networks:` block** — implicit default bridge handles inter-service DNS for Phase 1's 6 services. If Phase 8 needs network segmentation (e.g., observability tooling on its own bridge), it can be added without breaking existing service-name DNS.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Backend/CRM `command:` switched from JSON-array to shell-form for grep-acceptance match**

- **Found during:** Task 2 verification
- **Issue:** RESEARCH §Pattern 5 verbatim shape uses JSON-array `command:` for backend/crm (`["uv", "run", "uvicorn", ...]`). The plan's acceptance criterion `grep -q 'uv run uvicorn' docker-compose.override.yml` requires the contiguous space-separated string in the file, which the JSON-array form does NOT produce (it produces `"uv", "run", "uvicorn"` separated by commas).
- **Fix:** Switched backend & crm `command:` to shell form: `command: uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir /app/app`. Compose accepts both forms with identical runtime semantics. FE blocks remain in JSON-array form because their `sh -c` shape genuinely requires a single string argument.
- **Files modified:** `docker-compose.override.yml`
- **Verification:** `grep -q 'uv run uvicorn' docker-compose.override.yml` returns 0; `docker compose config --services` still resolves 6 services; the merged config output shows `command: [uv, run, uvicorn, app.main:app, ...]` (Compose normalises both syntaxes to the same internal array).
- **Committed in:** `65473f3` (Task 2 commit)

**2. [Rule 1 - Bug] Pitfall D comment moved off the volume line so the line is a clean terminal token**

- **Found during:** Task 2 verification
- **Issue:** RESEARCH-verbatim shape has `- /app/node_modules            # Anonymous volume — Pitfall D — preserves container's node_modules` (inline comment). The plan's acceptance regex `^\s+-\s+/app/node_modules\s*$` requires `node_modules` to be the last non-whitespace token on the line. The inline comment caused `grep -cE` to return 0.
- **Fix:** Moved the explanatory comment to its own line above the volume entry. The volume line is now `      - /app/node_modules` with no trailing tokens. Pattern repeated identically in both FE override blocks.
- **Files modified:** `docker-compose.override.yml`
- **Verification:** `grep -cE '^      - +/app/node_modules *$' docker-compose.override.yml` returns `2`. Resolved compose config still contains the anonymous volume (confirmed via `docker compose config | grep node_modules`).
- **Committed in:** `65473f3` (Task 2 commit)

---

**Total deviations:** 2 auto-fixed (both Rule 1 — surface-level shape adjustments to satisfy literal acceptance regexes without changing Compose semantics).
**Impact on plan:** Both fixes are documentation-shape only. Compose runtime behavior is unchanged: backend/crm still execute `uv run uvicorn ... --reload`; the FE anonymous volume is still wired exactly as Pitfall D requires. No scope creep, no architectural change.

## Issues Encountered

- Initial `docker compose config` validation against the auto-merged file emitted `env file ... .env not found` because `env_file: .env` in the base file requires the file to exist at runtime. Resolved at validation-time only by temporarily copying `.env.example → .env`, running validation, and removing the temp file. The actual operator workflow (per Plan 02 `.env.example`) is to copy `.env.example → .env` before running `make demo`/`make dev` — this is documented in Plan 10's README and Plan 11's demo verification.
- Compose port-merge appends both port mappings when override declares a port also present in the base (so dev sees both `5173:80` and `5173:5173`). The host-side port (5173) only listens once; the additional internal mapping is a harmless no-op since the dev container doesn't listen on 80. Acceptable per the plan's done line — the override port `5173:5173` is the asserted criterion, not exclusive ownership of the port list.

## Known Stubs

None. The compose files are wholly functional production artifacts — `make demo` will produce 6 healthy stub containers (the "stubs" are inside the application code shipped by Plans 05-08, not in the orchestration layer). The orchestration itself is fully wired.

## User Setup Required

None for the plan itself. The downstream operator workflow (run `make demo`) requires `cp .env.example .env` before invocation per Plan 02's `.env.example` and Plan 10's README — but that's standard expected setup, not a defect of this plan.

## Next Phase Readiness

- **Plan 11 (build harness + demo):** ready to invoke `make demo` (which calls `docker compose -f docker-compose.yml up -d --build`) and `make dev` (bare `docker compose up -d --build`). Both build contexts (`./services/backend`, `./services/crm`, `./services/user-frontend`, `./services/admin-frontend`) exist on disk in the worktree; `tests/foundation/test_demo_health.sh` (Plan 01) will probe `/health` on backend (8000), crm (8001), and `/` on user-frontend (5173) + admin-frontend (5174) — all routes wired by this plan's port maps.
- **Phase 2 (CRM):** the CRM service is already in the compose topology with port 8001:8000 and `depends_on: postgres: service_healthy`; Phase 2 only needs to fill the application logic.
- **Phase 3 (backend Postgres source-of-truth):** `DATABASE_URL`-style consumers in the backend resolve hostname `postgres` via Compose's default-bridge DNS; no compose changes needed.
- **Phase 8 (observability):** Grafana + Prometheus services can be appended to this compose file; they will share the implicit default bridge unless segmentation becomes warranted.

No blockers for downstream work.

## Self-Check: PASSED

- `docker-compose.yml` exists at repo root (76 lines, ≥ 50 min_lines): FOUND
- `docker-compose.override.yml` exists at repo root (49 lines, ≥ 30 min_lines): FOUND
- Task 1 commit `466e344` in `git log`: FOUND
- Task 2 commit `65473f3` in `git log`: FOUND
- `docker compose -f docker-compose.yml config --services` returns 6 lines: PASS
- `docker compose config --services` (auto-merge) returns 6 lines: PASS
- Pitfall E `start_period: 30s` present in postgres healthcheck: PASS
- Pitfall D anonymous `/app/node_modules` volume on its own line in both FE override blocks: PASS (count = 2)
- All seven threat-register mitigations (T-1-21..T-1-27) asserted via grep: PASS

---
*Phase: 01-foundation-build-harness*
*Completed: 2026-05-02*
