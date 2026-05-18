---
phase: 08-observability-tooling-containerisation-demo-hardening
plan: 02
subsystem: infra
tags: [phase-8, observability, grafana, prometheus, crm-metrics, dashboard-as-code, foundation-tests, tdd]

# Dependency graph
requires:
  - phase: 08-observability-tooling-containerisation-demo-hardening (plan 01)
    provides: prometheus-fastapi-instrumentator already in CRM runtime deps (so Plan 02 can mount /metrics with no further pyproject edit); make sync-deps target available for macOS overlay-fs mitigation; alembic bind-mount + .env Phase-8 group precedent.
  - phase: 03-backend-foundations-admin-auth
    provides: services/backend/app/obs/metrics.py collectors (ai_turn_duration_seconds, ai_tool_call_duration_seconds, conversations_total, turns_total{agent}, tool_calls_total{tool,status}, db_pool_in_use) — all reused as dashboard PromQL sources.
  - phase: 05-agents-persist-run-hooks
    provides: agent_name label populated on every Turn/ToolCall row (PersistRunHooks) — D-03 by-agent dimension precondition.
provides:
  - CRM /metrics endpoint exposed via prometheus-fastapi-instrumentator (TOOL-01 second leg; backend was Phase 3).
  - Prometheus + Grafana docker-compose service blocks (default-on in `make demo`; both join [app, data] networks with healthchecks).
  - infra/prometheus/prometheus.yml scrape config covering backend:8000 + crm:8000 (service-DNS, not host-published).
  - infra/grafana/provisioning/ datasources + dashboard provider (Prometheus + Postgres datasources with stable UIDs; allowUiUpdates: false + editable: false).
  - infra/grafana/dashboards/agentkit-overview.json — 10 non-row panels (5 admin-mirror + 5 ops), default time = now-7d, per-panel noValue domain strings, D-03 by-agent dimensions on Volume/Latency/Tool-usage.
  - services/backend/tests/foundation/test_grafana_dashboard_panels.py — 5 invariants pinning TOOL-03/TOOL-04/D-01/D-02/D-03 contract in CI-equivalent test runs.
  - Makefile `grafana` target + new `##@ Observability` section (TOOL-05).
  - docker-compose.override.yml: ./infra/grafana:/app/infra/grafana:ro bind-mount so the foundation test can read JSON+YAML inside the backend test container.
affects: [08-03, 08-04, 08-05, 08-06, 08-07, 08-08]

# Tech tracking
tech-stack:
  added:
    - "prom/prometheus:v3.0.1 (compose service; 7d retention; --web.enable-lifecycle)"
    - "grafana/grafana-oss:11.4.0 (compose service; provisioning-driven datasources + dashboards)"
  patterns:
    - "Grafana JSON-as-code dashboards under version control + dashboard provider with allowUiUpdates: false → UI drift cannot overwrite committed JSON; foundation test enforces panel-count + noValue + by-agent invariants independently of whether Grafana is running."
    - "BLOCKER 1 mitigation: Grafana's provisioning YAML ${...} interpolation reads from the Grafana process env, so Postgres datasource credentials require explicit POSTGRES_USER/POSTGRES_PASSWORD/POSTGRES_DB pass-through via the compose grafana service environment block AND env_file: .env (belt + braces — either alone resolves; both for forward-compat)."
    - "Foundation-test path resolution that works both inside the backend container (where infra/ is bind-mounted at /app/infra) and on the host — `_find_infra_root()` walks upward looking for `infra/grafana` instead of relying on a fixed Path.parents[N] depth."
    - "Dashboard JSON built from a small generator script (/tmp/build_dashboard.py) with self-validation (json.loads + panel-count + noValue + by-agent checks) before commit, so hand-crafting JSON cannot silently regress invariants."

key-files:
  created:
    - "infra/prometheus/prometheus.yml (scrape config: backend:8000 + crm:8000 service-DNS)"
    - "infra/grafana/provisioning/datasources/datasource.yml (Prometheus uid=prometheus-main + Postgres uid=postgres-main)"
    - "infra/grafana/provisioning/dashboards/dashboard.yml (file-provider; allowUiUpdates=false; editable=false; updateIntervalSeconds=30)"
    - "infra/grafana/dashboards/agentkit-overview.json (10 non-row panels; D-01/D-02/D-03 honoured)"
    - "services/crm/tests/test_metrics_endpoint.py (2 tests — already RED-committed by prior agent at e679886)"
    - "services/backend/tests/foundation/__init__.py + test_grafana_dashboard_panels.py (5 invariants)"
  modified:
    - "services/crm/app/main.py (Instrumentator().instrument(app).expose(app, include_in_schema=False) at module level)"
    - "docker-compose.yml (+prometheus + grafana service blocks; +prometheus_data + grafana_data named volumes)"
    - "docker-compose.override.yml (./infra/grafana:/app/infra/grafana:ro bind-mount for foundation test)"
    - ".env.example (+PROMETHEUS_RETENTION=7d documentation-only var)"
    - "Makefile (+##@ Observability section + grafana target)"

key-decisions:
  - "Grafana service block carries env_file: .env AND explicit POSTGRES_USER/POSTGRES_PASSWORD/POSTGRES_DB entries in environment: — belt-and-braces BLOCKER 1 mitigation. Either path alone would resolve the ${...} interpolation in datasource.yml; both are kept so forks tweaking compose env-handling don't silently break the Postgres datasource."
  - "Dashboard JSON shipped with 10 non-row panels (5 admin-mirror + 5 ops) PLUS 2 row separators — total 12 entries in dash.panels. Foundation test counts only non-row panels (filters type != 'row') so the row separators are presentation-only and do not affect the >=9 contract."
  - "Foundation test uses an upward-walking path lookup (_find_infra_root()) rather than the plan's literal Path(__file__).resolve().parents[4]. Inside the backend container, the test file lives at /app/tests/foundation/... — only 3 parents, not 4 — so parents[4] would raise IndexError. The lookup-based approach is robust for both container and host execution."
  - "Backend container bind-mounts ./infra/grafana to /app/infra/grafana (read-only) via docker-compose.override.yml. Without this, the foundation test cannot read the committed JSON/YAML from inside the test container. Read-only mount + no source-edit path means the test cannot accidentally mutate the committed dashboard."
  - "Dashboard JSON built via a small Python script (/tmp/build_dashboard.py — discarded after use) that self-validates before write. Avoids the entire class of hand-crafted-JSON syntax bugs that the plan flagged at line 479 (Tip: produce valid JSON via a small script if hand-crafting risks syntax errors)."

patterns-established:
  - "Dashboard JSON build-and-validate pattern: a one-shot generator script in /tmp/ produces the committed JSON, asserts panel-count + noValue + by-agent invariants, and exits. The committed JSON is the artifact; the generator is discarded. The same invariants are then re-asserted by the foundation test at test time so any future hand-edit gets caught."
  - "Belt-and-braces env-var pass-through for Grafana provisioning interpolation: both env_file: .env AND explicit environment: entries. Forks tweaking compose env-handling get redundancy; explicit entries also document the operator contract right where it's read."
  - "Foundation test path resolution by upward walk rather than fixed parents[N] index. Robust to bind-mount layouts (container path /app/tests/foundation/... vs. host path services/backend/tests/foundation/...). Reusable in any future foundation test that parses repo-root artifacts."

requirements-completed: [FOUND-03, TOOL-01, TOOL-02, TOOL-03, TOOL-04, TOOL-05]

# Metrics
duration: 49min
completed: 2026-05-18
---

# Phase 08 Plan 02: Observability Stack Standup Summary

**Prometheus + Grafana docker-compose services, JSON-as-code 10-panel AgentKit Overview dashboard with D-03 per-agent dimensions and D-02 noValue/7d-time-range invariants, CRM /metrics mount, BLOCKER 1 env-var pass-through for the Postgres datasource, and a 5-test foundation suite that pins the dashboard contract independently of whether Grafana is running.**

## Performance

- **Duration:** 49 min wall-clock (RED commit 09:33:54 → final commit 10:22:31; spans a prior-agent interruption + this continuation)
- **Started:** 2026-05-18T06:33:54Z (RED commit, prior agent)
- **Continuation resumed:** 2026-05-18T07:17:57Z (this agent)
- **Completed:** 2026-05-18T07:22:31Z
- **Tasks:** 3 (Task 1 RED + GREEN; Task 2; Task 3)
- **Files modified:** 11

## Accomplishments

- **TOOL-01 (CRM /metrics):** `services/crm/app/main.py` mounts `prometheus-fastapi-instrumentator` at module level (immediately after `app = FastAPI(...)`, before any router include) and exposes `/metrics` with `include_in_schema=False`. Both new tests pass (`test_metrics_endpoint_exposes_prometheus_format` + `test_metrics_endpoint_not_in_openapi`). Prometheus now scrapes both backend:8000 and crm:8000 (verified: `/api/v1/targets` shows both targets `up`).
- **TOOL-02 + TOOL-03 (Grafana provisioning + dashboard):** Datasource YAML provisions Prometheus (uid=prometheus-main) + Postgres (uid=postgres-main) with stable UIDs for the health smoke contract. Dashboard provider YAML locks `allowUiUpdates: false` + `editable: false` (D-02 + Pitfall #18). Dashboard JSON has 10 non-row panels (5 admin-mirror + 5 ops) + 2 row separators; default time range = now-7d; every non-row panel carries a domain-tuned `noValue` string; the three "by agent" panels (Volume, Latency, Tool-usage) have `sum by (...agent...)` in their PromQL expressions (D-03 contract).
- **TOOL-04 (per-panel noValue + 7d time range):** Enforced both by the committed dashboard JSON AND by foundation test `test_every_panel_has_no_value` + `test_default_time_range_is_7d`. Domain messages are tuned per panel ("No conversations in this window — try the demo flow", "No turns recorded yet — backend metrics warm up within ~60s of activity", etc.) so empty-state demos remain narratively coherent.
- **TOOL-05 (`make grafana`):** New `##@ Observability` section in the Makefile with a `grafana` target that guards on the grafana container being running, prints the URL with admin creds resolved from `${GRAFANA_ADMIN_PASSWORD:-admin-change-me}`, and opens `http://localhost:3000/dashboards` via `open` (macOS) / `xdg-open` (Linux) / falls back to a manual-visit echo. Smoke: `make grafana` exits 0 with stdout containing `http://localhost:3000` against the live Grafana container.
- **FOUND-03 (foundation-test invariants):** 5 new foundation tests in `services/backend/tests/foundation/test_grafana_dashboard_panels.py` pin: ≥9 non-row panels (D-01); every non-row panel has noValue (TOOL-04); `time.from == "now-7d"` (D-02); ≥3 by-agent panels with `by (...agent...)` PromQL (D-03); `allowUiUpdates: false` + `editable: false` in dashboard provider (D-02 + Pitfall #18). All 5 pass.
- **BLOCKER 1 mitigation verified:** Grafana resolves `${POSTGRES_USER}/${POSTGRES_PASSWORD}/${POSTGRES_DB}` from its own process env. Compose `grafana` service has both `env_file: .env` AND explicit `POSTGRES_USER/PASSWORD/DB` entries in `environment:`. Smoke: `/api/datasources/uid/postgres-main/health` returns `{"status":"OK","message":"Database Connection OK"}` and `/api/datasources/uid/prometheus-main/health` also returns OK.

## Task Commits

Each task was committed atomically; Task 1 followed the TDD RED/GREEN cycle:

1. **Task 1 RED:** `e679886` (prior agent) — `test(08-02): add failing test for CRM /metrics endpoint` (2 tests in `services/crm/tests/test_metrics_endpoint.py` failing because Instrumentator not yet mounted).
2. **Task 1 GREEN:** `cb8a66d` (this agent) — `feat(08-02): mount CRM /metrics + add Prometheus/Grafana compose services` (Instrumentator mount, prometheus.yml, prometheus+grafana compose services, PROMETHEUS_RETENTION doc var, BLOCKER 1 env pass-through).
3. **Task 2:** `44962d2` — `feat(08-02): add Grafana provisioning YAML + dashboard JSON + foundation tests` (datasource.yml, dashboard.yml provider config, agentkit-overview.json with 10 non-row panels, foundation test package + 5 invariant tests, ./infra/grafana bind-mount in override).
4. **Task 3:** `49e7b45` — `feat(08-02): add make grafana target + Observability section` (new Makefile section + grafana target).

## Files Created/Modified

**Created (8):**
- `infra/prometheus/prometheus.yml` — Prometheus scrape config; targets `backend:8000` + `crm:8000` (service-DNS, not host-published).
- `infra/grafana/provisioning/datasources/datasource.yml` — Two datasources with stable UIDs (prometheus-main + postgres-main); Postgres uses ${POSTGRES_*} interpolation.
- `infra/grafana/provisioning/dashboards/dashboard.yml` — File provider; allowUiUpdates=false + editable=false; updateIntervalSeconds=30; foldersFromFilesStructure=false.
- `infra/grafana/dashboards/agentkit-overview.json` — AgentKit Overview dashboard (10 non-row panels + 2 row separators; uid=agentkit-overview; refresh=30s; time.from=now-7d).
- `services/crm/tests/test_metrics_endpoint.py` — 2 tests (prometheus exposition format + /metrics not in OpenAPI).
- `services/backend/tests/foundation/__init__.py` — Python package marker.
- `services/backend/tests/foundation/test_grafana_dashboard_panels.py` — 5 invariant tests.

**Modified (4):**
- `services/crm/app/main.py` — Imports + Instrumentator mount block (5 net new lines).
- `docker-compose.yml` — prometheus service (15 lines) + grafana service (~30 lines including env pass-through + BLOCKER 1 comment) + prometheus_data/grafana_data named volumes (2 lines).
- `docker-compose.override.yml` — Added `./infra/grafana:/app/infra/grafana:ro` bind-mount to backend.volumes.
- `.env.example` — Added `PROMETHEUS_RETENTION=7d` (documentation-only) under the existing [Phase 8] block.
- `Makefile` — Added `##@ Observability` section between `##@ Quality` and `##@ Data`, plus `grafana` target.

## Decisions Made

See `key-decisions` frontmatter. Three plan-level decisions affect later phases:

1. Belt-and-braces env-var pass-through for Grafana (env_file + explicit environment entries) — forks tweaking compose env-handling get redundancy.
2. Dashboard JSON built via a one-shot generator script with self-validation — the generator is discarded; the JSON is the artifact; foundation test re-asserts invariants at test time.
3. Foundation test uses upward-walking path lookup (`_find_infra_root()`) — robust to container vs. host layouts.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 — Blocking] Backend container needs ./infra/grafana mounted for foundation test to read JSON+YAML**

- **Found during:** Task 2 (running `docker compose exec -T backend uv run pytest tests/foundation/test_grafana_dashboard_panels.py`)
- **Issue:** The plan's foundation test computes `REPO_ROOT = Path(__file__).resolve().parents[4]` and reads `infra/grafana/dashboards/agentkit-overview.json` from the repo root. Inside the backend container, the test file lives at `/app/tests/foundation/test_grafana_dashboard_panels.py` — only 3 parents — so `parents[4]` raises IndexError. And even with the index fixed, `/app/infra/` does not exist because backend.volumes in `docker-compose.override.yml` had no mount for it.
- **Fix:** (a) Replaced the fixed-index lookup with `_find_infra_root()` that walks upward from `__file__` looking for `infra/grafana/`. (b) Added `./infra/grafana:/app/infra/grafana:ro` to backend.volumes in `docker-compose.override.yml`.
- **Files modified:** `services/backend/tests/foundation/test_grafana_dashboard_panels.py` (lookup-based path); `docker-compose.override.yml` (read-only bind-mount).
- **Verification:** `docker compose exec -T backend uv run pytest tests/foundation/test_grafana_dashboard_panels.py -x -v` — 5 passed.
- **Committed in:** `44962d2` (Task 2 commit).

**2. [Note — not a deviation, plan-text drift] Grafana 11.x returns Postgres datasource type as `grafana-postgresql-datasource`, not `postgres`**

- **Found during:** Task 2 smoke (`curl /api/datasources | jq '.[].type'`)
- **Note:** The plan's smoke gate (`output "postgres\nprometheus"`) does not match reality in Grafana 11.4 — Postgres datasources are reported as `grafana-postgresql-datasource` even when YAML declares `type: postgres`. This is a Grafana 10+ rename and does not affect functionality.
- **Action:** No code change. The functional contract (BLOCKER 1 health-smoke: `/api/datasources/uid/postgres-main/health` returns `status: OK`) passes. Documented here for future plan executors so the literal `type: postgres` count gate is not misread.
- **Impact:** Zero — the BLOCKER 1 smoke (health endpoint returning OK) is the actual contract; the surface-level type-name check was a redundant cross-check.

---

**Total deviations:** 1 auto-fixed (Rule 3 — blocking) + 1 plan-text observation (non-blocking).
**Impact on plan:** No scope creep; the bind-mount + lookup-based path are both essential for the foundation test to run inside the standard backend test container per the plan's own automated verification command.

## Issues Encountered

- **Plan-text typo: `Path(__file__).resolve().parents[4]`** — Plan-spec assumed a fixed 4-parents depth that holds on host but not in container. Replaced with upward-walking lookup. Plan text should be amended in any future fork.
- **No regressions.** Backend full suite: 358 passed + 1 skipped (was 353 + 1 pre-plan; +5 foundation tests = exact). CRM full suite: 57 passed + 1 skipped (was 55 + 1 pre-plan; +2 metrics tests = exact). 0 broken tests.

## User Setup Required

None — no external service configuration required for this plan. Grafana admin password is `${GRAFANA_ADMIN_PASSWORD:-admin-change-me}` per the existing `.env` (Phase 8 plan 01); forks rotate via FORK_CHECKLIST §2.

## Next Phase Readiness

- **Plans 08-03 through 08-08 (this phase) are unblocked:**
  - Plan 03 (MOCK_LLM streamer): independent of observability stack; no shared surface.
  - Plan 04 (demo conversation seed): seed runs against the existing backend; once it produces 50+ conversations, Grafana panels populate from real seed data (Postgres-backed admin-mirror panels in particular fill immediately; Prometheus-backed panels fill within ~60s of activity).
  - Plan 05 (cassette layer): independent of observability stack.
  - Plan 06 (Playwright + MOCK_LLM): independent of observability stack.
  - Plan 07 (FORK_CHECKLIST + DOCKER-TROUBLESHOOTING + DEMO.md): the Grafana ops callout in FORK_CHECKLIST §6 now has a concrete dashboard to reference; DEMO.md walkthrough can include the Grafana hop.
  - Plan 08 (deviation tests): independent of observability stack.

- **Demo readiness:** `make demo` now boots a complete stack including Prometheus + Grafana + the AgentKit Overview dashboard. SC#1's "a Grafana dashboard with meaningful (not 'No data') panels" requires Plan 04's seed to populate the Postgres-backed admin-mirror panels (Volume, Tool-usage, Duration) and ~60s of activity to populate Prometheus-backed ops panels (HTTP request rate, latency histogram, 4xx/5xx error rate). Empty-state coverage for the cold-start gap is honoured via per-panel `noValue` domain messages.

- **No blockers.** BLOCKER 1 (Postgres datasource credential pass-through) verified via the `/api/datasources/uid/postgres-main/health` smoke returning `status: OK`. Both Prometheus targets (backend + crm) report `up` via `/api/v1/targets`.

## Self-Check: PASSED

All 11 files exist on disk (5 created + 6 modified). All 4 commit hashes (`e679886`, `cb8a66d`, `44962d2`, `49e7b45`) are present in `git log --oneline --all`. No missing items.

---
*Phase: 08-observability-tooling-containerisation-demo-hardening*
*Completed: 2026-05-18*
