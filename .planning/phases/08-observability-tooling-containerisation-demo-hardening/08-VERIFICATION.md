---
phase: 08-observability-tooling-containerisation-demo-hardening
verified: 2026-05-18T14:00:00Z
status: human_needed
score: 5/5
overrides_applied: 0
re_verification:
  previous_status: gaps_found
  previous_score: 4/5
  gaps_closed:
    - "BL-02 PROMETHEUS_RETENTION env var silently ignored — docker-compose.yml line 106 now interpolates ${PROMETHEUS_RETENTION:-7d}; foundation test test_prometheus_retention_env.py pins the contract (3/3 passing)"
    - "BL-01 make e2e ran dev-compose + MOCK_LLM prefix ineffective — e2e target now uses docker compose -f docker-compose.yml up -d --wait; gates on grep -E '^MOCK_LLM=1$$' .env precheck; drops misleading shell-prefix"
    - "BL-03 verify-seam false-green — positive grep -qE assertion added for both docker-compose.yml and docker-compose.override.yml; counted-match foundation test pins both"
    - "BL-04 docs/DEMO-DEVIATIONS.md OpenAI 5xx broken route add — replaced with portable /etc/hosts approach; foundation test asserts sudo route add absent and /etc/hosts present"
    - "WR-01 console_errors dead code in crm-down test — non_network_errors filter + assertion added; mirrors sibling test"
    - "WR-02 seeder UserSession iat bound to wall-clock NOW — threaded recipe.started_at.timestamp() into session_iat; unused import time removed"
    - "WR-03 openai-project header not redacted in cassettes — added to filter_headers; _enforce_redaction_on_commit widened to all four credentialed headers"
  gaps_remaining: []
  regressions: []
human_verification:
  - test: "make demo cold-start under 30 seconds on target hardware"
    expected: "All 6 services (backend, crm, user-frontend, admin-frontend, prometheus, grafana) become reachable before the 30s ceiling elapses after make demo completes"
    why_human: "The cold-start smoke script measures real wall-clock time and is sensitive to Docker Desktop port-binding timing. The executor measured 31s on M-series Mac with a Docker Desktop port-forwarder hang for prometheus (documented in 08-08-SUMMARY deviation #3). The smoke gate code is correct; hardware-dependent variability requires human confirmation on the actual demo machine."
  - test: "Manual non-builder deviation walkthrough (SC#3)"
    expected: "A presenter who did not build the system walks through the 5 scenarios in docs/DEMO-DEVIATIONS.md; none crashes the demo. Specifically: the corrected /etc/hosts approach for the OpenAI 5xx scenario must be confirmed to work (the broken route add command is now replaced — needs live verification that /etc/hosts + docker compose restart backend triggers ChatKitErrorFallback correctly)."
    why_human: "Three of the five deviation scenarios (OpenAI 5xx, WebSocket dropped, very-long conversation) require a running external environment and human judgment. BL-04 is now fixed at the doc level; human confirms the /etc/hosts approach actually triggers the error path."
  - test: "Grafana dashboard shows meaningful panels after make demo + make seed"
    expected: "All 10 non-row panels in AgentKit Overview show data or domain-tuned noValue messages; no blank panels"
    why_human: "The foundation test verifies all panels have noValue configured, but visual confirmation that Grafana resolves the Postgres datasource credentials and populates panels requires running the stack."
  - test: "DEMO.md walkthrough timed to 3-5 minutes"
    expected: "A presenter reading DEMO.md aloud while executing the 5 scenes completes within 5 minutes"
    why_human: "Sales-narrative pacing is a human judgment. DEMO.md exists with 5 scenes and correct content; timing cannot be verified programmatically."
  - test: "make test-user-frontend and make test-admin-frontend pass in current Docker environment"
    expected: "42 Vitest tests pass (user-FE) and 202 Vitest tests pass (admin-FE)"
    why_human: "node:22-alpine recently stopped shipping npm in some image digests (known Docker infra fragility, pre-existing issue noted in phase prompt). These tests passed during Phase 8 execution (42/42 and 202/202 per 08-08-SUMMARY) but cannot be reproduced today without image cache confirmation. Not a Phase 8 code regression."
---

# Phase 8: Observability Tooling, Containerisation & Demo Hardening — Re-Verification Report

**Phase Goal:** A first-time viewer running `make demo` on a laptop sees a polished, populated, deviation-resistant demo within minutes. Prometheus and Grafana are provisioned with a dashboard mirroring the admin metric set; every service has a multi-stage Dockerfile; compose has separate dev (hot-reload) and demo profiles; the demo seed populates 50+ realistic conversations across the last 30 days; every loading state has a timeout and every error state has a recovery action; and the layered LLM-mocking strategy lets `make test` run the full suite without external network calls. The `FORK_CHECKLIST.md` is finalised and startup checks refuse to run with dev secrets in production.
**Verified:** 2026-05-18T14:00:00Z
**Status:** human_needed
**Re-verification:** Yes — after gap closure (plans 08-09, 08-10, 08-11)

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | `make demo` builds + starts entire stack with populated admin panel + working chat + Grafana dashboard (non-empty panels) in under 30s; `make grafana` opens dashboard | VERIFIED (code) / HUMAN (timing) | BL-02 CLOSED: `docker-compose.yml` line 106 now `--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}` (grep confirmed). Foundation test `test_prometheus_retention_env.py` passes 3/3 (live run confirmed). FORK_CHECKLIST §6 instruction now accurate by construction. All 4 Dockerfiles multi-stage. `make demo` uses `-f docker-compose.yml`. Grafana: 10 non-row panels, 10 noValue strings (live grep confirmed). Cold-start 30s ceiling remains hardware-dependent (HUMAN-UAT item). |
| 2 | Demo seed produces 50+ conversations across 30 days, varied lengths/outcomes/tool-calls, deterministic, faker names + curated catalog | VERIFIED | `CONVERSATION_COUNT = 55` confirmed. UUID5 determinism confirmed. THREE-source faker seed confirmed. WR-02 CLOSED: `session_iat = int(recipe.started_at.timestamp())` now threads backdated start time into UserSession.iat (grep confirmed; `import time` removed). Outliers at fixed indices unchanged. Integration tests 6/6 passing per 08-11-SUMMARY. |
| 3 | Every async surface has loading skeleton + timeout + recovery; ChatKit onError handled with polished fallback; deviation test does not crash demo | VERIFIED (code) / HUMAN (walkthrough) | WR-01 CLOSED: `test_deviation_crm_down.py` now asserts `not non_network_errors` with allowlist `("Failed to fetch", "NetworkError", "net::")` (live read confirmed). BL-04 CLOSED: `docs/DEMO-DEVIATIONS.md` OpenAI 5xx step now uses `/etc/hosts` approach; `sudo route add` absent (live grep confirmed). Foundation test `test_make_targets_contract.py::test_demo_deviations_no_route_add` 4/4 passing. ChatKitErrorFallback wiring unchanged and VERIFIED. Manual walkthrough remains HUMAN-UAT. |
| 4 | `make test` runs full suite offline — backend unit + integration + Vitest + RTL + Playwright E2E covering happy path with mocked-LLM streaming + completion-signal assertions (no waitForTimeout) | VERIFIED | BL-01 CLOSED: `make e2e` now uses `docker compose -f docker-compose.yml up -d --wait`; gates on `grep -E '^MOCK_LLM=1$$' .env` precheck; drops misleading `MOCK_LLM=1` shell prefix (live read confirmed lines 155-160). Foundation tests `test_e2e_target_uses_demo_compose` + `test_e2e_target_checks_env_mock_llm` 4/4 passing. `make test` aggregate (5 sub-suites) unchanged and VERIFIED. WR-03 CLOSED: `openai-project` in `filter_headers`; `_enforce_redaction_on_commit` asserts all 4 credentialed headers (live read confirmed). Vitest remains HUMAN-UAT (Docker image fragility). |
| 5 | `docs/DEMO.md` walks presenter through 3-5 minute story; FORK_CHECKLIST.md enumerates fork changes; backend refuses to start with ENVIRONMENT=production + dev defaults | VERIFIED | `docs/DEMO.md`: 5 scenes unchanged. `FORK_CHECKLIST.md`: 6 sections, zero `<!-- TODO: Phase` markers (live grep count = 0). §6 retention instruction now accurate (BL-02 fix). Settings `_refuse_dev_defaults_in_production`: 5-field dev-defaults + `mock_llm` bool guard → `ValueError` in production — unchanged and VERIFIED. |

**Score:** 5/5 truths verified at code-artifact level. 5 human-UAT items remain (hardware-dependent and runtime-dependent; none are code regressions).

---

### Gap Closure Status (from initial gaps_found report)

| Finding | Status Before | Status After | Evidence |
|---------|--------------|--------------|----------|
| BL-02 PROMETHEUS_RETENTION not wired | BLOCKER | CLOSED | `docker-compose.yml:106` `${PROMETHEUS_RETENTION:-7d}` confirmed; 3 foundation tests 3/3 pass |
| BL-01 `make e2e` wrong compose + MOCK_LLM ineffective | BLOCKER | CLOSED | Makefile lines 155-160: precheck + `-f docker-compose.yml`; 2 foundation tests pass |
| BL-03 `verify-seam` false-green | BLOCKER | CLOSED | Makefile lines 228-229: two `BL-03 false-green` assertions; foundation test counts exactly 2 |
| BL-04 DEMO-DEVIATIONS.md broken `route add` | BLOCKER | CLOSED | `/etc/hosts` approach present; `sudo route add` absent; foundation test confirms both |
| WR-01 `console_errors` dead code in crm-down test | WARNING | CLOSED | `e2e/test_deviation_crm_down.py` lines 94-101: `non_network_errors` filter + assertion present |
| WR-02 seeder UserSession.iat bound to wall-clock | WARNING | CLOSED | `conversations.py:322` `session_iat = int(recipe.started_at.timestamp())` |
| WR-03 `openai-project` not redacted in cassettes | WARNING | CLOSED | `conftest.py:26` `("openai-project", "REDACTED")`; enforcement fixture asserts all 4 headers |

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `infra/prometheus/prometheus.yml` | Scrape config covering backend + CRM `/metrics` | VERIFIED | Confirmed; unchanged |
| `infra/grafana/provisioning/datasources/datasource.yml` | Prometheus + Postgres datasources | VERIFIED | Confirmed; unchanged |
| `infra/grafana/provisioning/dashboards/dashboard.yml` | Dashboard provisioning with allowUiUpdates: false | VERIFIED | Confirmed; unchanged |
| `infra/grafana/dashboards/agentkit-overview.json` | 10 non-row panels, all with noValue | VERIFIED | 10 non-row panels; 10 noValue strings (live python3 parse confirmed) |
| `services/backend/Dockerfile` | Multi-stage python:3.13-slim builder + runtime | VERIFIED | Confirmed; unchanged |
| `services/crm/Dockerfile` | Multi-stage python:3.13-slim builder + runtime | VERIFIED | Confirmed; unchanged |
| `services/user-frontend/Dockerfile` | node:22-alpine builder + nginx:1.27-alpine runtime | VERIFIED | Confirmed; unchanged |
| `services/admin-frontend/Dockerfile` | node:22-alpine builder + nginx:1.27-alpine runtime | VERIFIED | Confirmed; unchanged |
| `docker-compose.yml` | Dev + demo profiles, all services, PROMETHEUS_RETENTION interpolated | VERIFIED | BL-02 CLOSED: line 106 `--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}` (was hardcoded `7d`) |
| `docker-compose.override.yml` | Dev hot-reload mounts + alembic + config bind-mounts | VERIFIED | Added `docker-compose.yml:ro` + `.env.example:ro` bind-mounts for foundation test; alembic mounts unchanged |
| `services/backend/app/seed/conversations.py` | 55 conversations, UUID5 determinism, THREE-source seed, outliers, backdated iat | VERIFIED | WR-02 CLOSED: `session_iat = int(recipe.started_at.timestamp())`; `import time` removed |
| `services/backend/app/mock_llm/streamer.py` | Deterministic mock_run_streamed + 7 scenarios | VERIFIED | Confirmed; unchanged |
| `services/backend/app/chatkit/server.py` | MOCK_LLM swap conditional | VERIFIED | Confirmed; unchanged |
| `services/user-frontend/src/components/ChatKitPanel.tsx` | onError → ChatKitErrorFallback; onResponseEnd → data-msg-status | VERIFIED | Confirmed; unchanged |
| `services/user-frontend/src/components/Home.tsx` | Loading skeleton with data-testid | VERIFIED | Confirmed; unchanged |
| `services/user-frontend/src/components/ChatKitErrorFallback.tsx` | role=alert, retry button | VERIFIED | Confirmed; unchanged |
| `e2e/test_happy_path.py` | Playwright happy path with completion-signal assertion | VERIFIED | Confirmed; unchanged |
| `e2e/test_deviation_crm_down.py` | CRM-down deviation test with console-error assertion | VERIFIED | WR-01 CLOSED: `non_network_errors` filter + `assert not non_network_errors` present (live read confirmed) |
| `e2e/test_deviation_empty_conv_list.py` | Empty conv list deviation test | VERIFIED | Confirmed; unchanged |
| `services/backend/tests/foundation/test_demo_cold_start.sh` | bash smoke with 30s ceiling | VERIFIED | Confirmed; unchanged |
| `services/backend/tests/foundation/test_grafana_dashboard_panels.py` | Foundation test for TOOL-03/04 | VERIFIED | Confirmed; unchanged |
| `services/backend/tests/foundation/test_prometheus_retention_env.py` | NEW — 3-test BL-02 regression pin | VERIFIED | Created by plan 08-09; 3/3 pass in live host-side run |
| `services/backend/tests/foundation/test_make_targets_contract.py` | NEW — 4-test BL-01/BL-03/BL-04 regression pin | VERIFIED | Created by plan 08-10; 4/4 pass in live host-side run (host-only; skipif inside container) |
| `services/backend/tests/integration/test_seed_conversations.py` | POL-01/02 integration tests | VERIFIED | 6 tests (was 5; `test_turns_table_not_empty` added); all passing per 08-11-SUMMARY |
| `services/backend/tests/cassettes/conftest.py` | VCR redaction fixture + 4-header enforcement | VERIFIED | WR-03 CLOSED: `openai-project` in `filter_headers`; enforcement fixture asserts all 4 required headers (live read confirmed) |
| `docs/DEMO.md` | 5-scene walkthrough | VERIFIED | Confirmed; unchanged |
| `docs/DEMO-DEVIATIONS.md` | Deviation scenarios with working OpenAI 5xx instruction | VERIFIED | BL-04 CLOSED: `/etc/hosts` approach with `sudo tee -a`, `docker compose restart backend`, and cleanup; `sudo route add` absent (live grep confirmed) |
| `FORK_CHECKLIST.md` | 6 sections, no TODO markers, accurate §6 retention instruction | VERIFIED | Zero `<!-- TODO: Phase` markers (live grep count = 0); §6 accurate because BL-02 is closed |
| `services/backend/app/settings.py` | ENVIRONMENT=production + dev defaults → ValueError; MOCK_LLM=1 in production → ValueError | VERIFIED | Confirmed; unchanged |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `docker-compose.yml` prometheus service | `infra/prometheus/prometheus.yml` | volume mount | WIRED | `:ro` mount to `/etc/prometheus/prometheus.yml` |
| `docker-compose.yml` prometheus service | `${PROMETHEUS_RETENTION}` env var | command interpolation | WIRED | BL-02 CLOSED: `${PROMETHEUS_RETENTION:-7d}` interpolation confirmed at line 106 |
| `docker-compose.yml` grafana service | `infra/grafana/provisioning/` | volume mount | WIRED | `:ro` mount to `/etc/grafana/provisioning` |
| `docker-compose.yml` grafana service | `infra/grafana/dashboards/` | volume mount | WIRED | `:ro` mount to `/etc/grafana/dashboards` |
| `docker-compose.yml` grafana service | Postgres credentials | env_file + environment pass-through | WIRED | `env_file: .env` + explicit `POSTGRES_USER/PASSWORD/DB` in environment block |
| `Makefile` `test:` | `test-backend test-crm test-user-frontend test-admin-frontend test-integration` | Make deps | WIRED | All 5 sub-suites as declared deps; unchanged |
| `Makefile` `e2e:` | `docker compose -f docker-compose.yml up -d --wait` (demo-compose) | shell command | WIRED | BL-01 CLOSED: explicit `-f docker-compose.yml`; `.env` MOCK_LLM=1 precheck; no misleading shell prefix |
| `Makefile` `verify-seam:` | positive grep assertion that crm: block was stripped | post-sed grep | WIRED | BL-03 CLOSED: two `BL-03 false-green` assertions for both compose files |
| `Makefile` `seed-conversations:` | backend container with MOCK_LLM=1 | `docker compose exec -T -e MOCK_LLM=1 backend` | WIRED | Unchanged; `-e MOCK_LLM=1` correctly injected into container |
| `ChatKitPanel.tsx` `onError` | `ChatKitErrorFallback` | `setErrorState(true)` → conditional render | WIRED | Unchanged |
| `ChatKitPanel.tsx` `onResponseEnd` | `data-msg-status="complete"` | `setMsgStatus("complete")` → DOM attribute | WIRED | Unchanged |
| `Home.tsx` | `chatkit-panel-ready` wrapper | `isChatKitReady` state + `onReady` prop | WIRED | Unchanged |
| `chatkit/server.py` `respond()` | `mock_run_streamed` | `if settings.mock_llm:` local import | WIRED | Unchanged |
| `cassettes/conftest.py` `vcr_config` | all 4 credentialed OpenAI headers | `filter_headers` list | WIRED | WR-03 CLOSED: `openai-project` added; `_enforce_redaction_on_commit` asserts all 4 |
| `seed/conversations.py` `_drive_mock_scenario` | `UserSession.iat` | `recipe.started_at.timestamp()` | WIRED | WR-02 CLOSED: `session_iat = int(recipe.started_at.timestamp())` |

---

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `agentkit-overview.json` (Grafana) | dashboard panels | Prometheus scrape of backend/crm + Postgres datasource | Yes — real metrics scraped; Postgres panels query turns/conversations tables | FLOWING (pending human visual confirm) |
| `seed/conversations.py` | seeded conversations | MOCK_LLM=1 `mock_run_streamed` pipeline → PersistRunHooks → DB | Yes — `upsert_demo_conversations` writes real Turn + ToolCall rows; WR-02: iat now consistent with backdated Turn.started_at | FLOWING |
| `Home.tsx` | `isChatKitReady` | `ChatKitPanel.onReady` callback on mount | Yes — fires once at mount via `useEffect(onReady, [])` | FLOWING |
| `ChatKitPanel.tsx` | `msgStatus` | `onResponseStart` / `onResponseEnd` callbacks from ChatKit SDK | Yes — SDK fires callbacks on real stream events | FLOWING |

---

### Behavioral Spot-Checks

| Behavior | Check | Result | Status |
|----------|-------|--------|--------|
| Grafana dashboard has 10 non-row panels | `python3 -c "... len([p for p in d['panels'] if p.get('type')!='row'])"` | 10 | PASS |
| All 10 panels have noValue | `python3 -c "... len([p for p in non_rows if 'noValue' in json.dumps(p)])"` | 10 | PASS |
| BL-02: PROMETHEUS_RETENTION interpolated | `grep -n "PROMETHEUS_RETENTION" docker-compose.yml` | Line 106: `${PROMETHEUS_RETENTION:-7d}` | PASS |
| Foundation test BL-02 (3 tests) | `cd services/backend && uv run pytest tests/foundation/test_prometheus_retention_env.py -q` | 3 passed | PASS |
| Foundation test BL-01/03/04 (4 tests) | `cd services/backend && uv run pytest tests/foundation/test_make_targets_contract.py -q` | 4 passed | PASS |
| BL-01: e2e target uses demo-compose | `grep "docker compose -f docker-compose.yml up -d --wait" Makefile` | Found at line 157 | PASS |
| BL-01: e2e target has MOCK_LLM=1 precheck | `grep "^MOCK_LLM=1\\$\\$" Makefile` | `^MOCK_LLM=1$$` at line 155 | PASS |
| BL-03: verify-seam has positive assertions | `grep -c "BL-03 false-green" Makefile` | 2 (exactly) | PASS |
| BL-04: DEMO-DEVIATIONS.md no broken route add | `grep "route add" docs/DEMO-DEVIATIONS.md` | Not found | PASS |
| BL-04: DEMO-DEVIATIONS.md has /etc/hosts approach | `grep "/etc/hosts" docs/DEMO-DEVIATIONS.md` | Found (lines 21, 23, 29) | PASS |
| WR-01: crm-down test asserts on console_errors | `grep "not non_network_errors" e2e/test_deviation_crm_down.py` | Found at line 99 | PASS |
| WR-02: seeder iat uses recipe.started_at | `grep "recipe.started_at.timestamp" services/backend/app/seed/conversations.py` | Found at line 322 | PASS |
| WR-03: openai-project in cassette filter_headers | `grep '"openai-project"' services/backend/tests/cassettes/conftest.py` | Found at line 26 | PASS |
| WR-03: enforce fixture checks all 4 headers | `grep "openai-project" services/backend/tests/cassettes/conftest.py` | Found in required tuple at line 64 | PASS |
| FORK_CHECKLIST has no TODO markers | `grep -c '<!-- TODO: Phase' FORK_CHECKLIST.md` | 0 | PASS |
| CONVERSATION_COUNT = 55 | `grep CONVERSATION_COUNT services/backend/app/seed/conversations.py` | 55 | PASS |
| Prod-secret guard refuses MOCK_LLM=1 | `grep mock_llm services/backend/app/settings.py` | bool guard in `_refuse_dev_defaults_in_production` | PASS |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| FOUND-03 | 08-02 | docker-compose.yml orchestrates all services + Prometheus + Grafana, one Make target | VERIFIED | All services present; `make demo` uses `-f docker-compose.yml`; BL-02 closed (retention env wired) |
| TOOL-01 | 08-02 | Prometheus provisioned with scrape config for backend + CRM `/metrics` | VERIFIED | `infra/prometheus/prometheus.yml` confirmed; unchanged |
| TOOL-02 | 08-02 | Grafana provisioned with Prometheus datasource + dashboard JSON | VERIFIED | All provisioning files confirmed; unchanged |
| TOOL-03 | 08-02 | Grafana dashboard mirrors v1 admin metric set + per-service uptime + error rate | VERIFIED | 10 panels confirmed; unchanged |
| TOOL-04 | 08-02 | Every Grafana panel has noValue configuration | VERIFIED | 10 noValue strings confirmed by live python3 parse |
| TOOL-05 | 08-02 | Make target opens Grafana dashboard in browser | VERIFIED | `make grafana` target confirmed; unchanged |
| DEPL-01 | 08-08 | Every service has multi-stage Dockerfile | VERIFIED | All 4 Dockerfiles confirmed; unchanged |
| DEPL-02 | 08-08 | Compose has dev (hot-reload) and demo (no bind mounts) profiles | VERIFIED | BL-01 closed: `make e2e` now correctly uses demo profile; `make dev` unchanged |
| DEPL-03 | 08-08 | Single `make demo` target builds + starts entire stack ready for walkthrough | VERIFIED | `make demo` unchanged; BL-02 closed (retention interpolated); smoke script unchanged |
| DEPL-04 | 08-01 | Local-dev workflow Make target with hot reload across services | VERIFIED | `make dev` unchanged |
| TEST-01 | 08-03 | Backend unit tests cover persistence models, agent factory, tool schemas, PersistRunHooks | VERIFIED | Unchanged |
| TEST-02 | 08-06 | Backend integration tests run against real Postgres + dummy CRM | VERIFIED | 6 integration tests (was 5; all passing) |
| TEST-03 | 08-06 | Frontend Vitest + RTL unit tests for critical components | VERIFIED (human-needed) | 42 + 202 tests; Docker image fragility remains human-UAT |
| TEST-04 | 08-06 | Playwright E2E covers demo happy path + admin sees conversation | VERIFIED | BL-01 closed: `make e2e` now correctly wired; WR-01 closed: crm-down assertion active |
| TEST-05 | 08-05 | Layered LLM-mocking strategy; `make test` runs full suite without network | VERIFIED | WR-03 closed: all 4 credentialed headers redacted + enforced |
| POL-01 | 08-04 | Backend ships realistic demo seed: 50+ conversations across 30 days | VERIFIED | WR-02 closed: `session_iat` now consistent with backdated conversations |
| POL-02 | 08-04 | Demo seed is deterministic and idempotent | VERIFIED | Unchanged |
| POL-03 | 08-06 | Every loading state has timeout + error handler; every error state has recovery action | VERIFIED | BL-04 closed: DEMO-DEVIATIONS.md OpenAI 5xx now working |
| POL-04 | 08-06 | ChatKit onError handled with polished UI fallback | VERIFIED | WR-01 closed: crm-down test now actively asserts on non-network console errors |
| POL-05 | 08-07 | docs/DEMO.md walks presenter through 3-5 min story; FORK_CHECKLIST.md enumerates fork changes | VERIFIED | BL-02 closed: FORK_CHECKLIST §6 now accurate; DEMO.md unchanged |

---

### Anti-Patterns — Status After Gap Closure

| Finding | Severity | Status |
|---------|----------|--------|
| BL-02 `docker-compose.yml:106` hardcoded `7d` | Blocker | CLOSED — `${PROMETHEUS_RETENTION:-7d}` confirmed |
| BL-01 `make e2e` dev-compose + ineffective MOCK_LLM prefix | Blocker | CLOSED — demo-compose + .env precheck confirmed |
| BL-03 `verify-seam` no positive assertion | Blocker | CLOSED — two `BL-03 false-green` guards confirmed |
| BL-04 `DEMO-DEVIATIONS.md` broken `route add` | Blocker | CLOSED — `/etc/hosts` approach confirmed; `route add` absent |
| WR-01 `console_errors` never asserted in crm-down test | Warning | CLOSED — `assert not non_network_errors` confirmed |
| WR-02 seeder `UserSession.iat` bound to wall-clock | Warning | CLOSED — `recipe.started_at.timestamp()` confirmed |
| WR-03 `openai-project` not redacted in cassettes | Warning | CLOSED — in `filter_headers` + enforced by fixture |
| WR-04 cold-start smoke undifferentiated timeout error | Warning | OPEN (deferred — not a blocking gap) |
| WR-05 `_run_conversations` not in usage message | Warning | OPEN (deferred — not a blocking gap) |
| WR-06 `_infer_scenario` keyword overlap | Warning | OPEN (deferred — not a blocking gap) |
| WR-07 hardcoded `gpt-5.4` literals in tests | Warning | OPEN (deferred — not a blocking gap) |
| WR-08 `_StubTool` does not type-check against `agents.Tool` | Warning | OPEN (deferred — not a blocking gap) |

Deferred warnings (WR-04..WR-08) are documented quality debt. None blocks the phase goal; all are addressable in a future polish pass.

---

### Human Verification Required

All five human-UAT items from the initial verification remain. None are code regressions — all are hardware-dependent, environment-dependent, or require human judgment.

#### 1. Cold-start smoke under 30 seconds

**Test:** Run `bash services/backend/tests/foundation/test_demo_cold_start.sh` (with `PREWARM=1` on first run on a fresh machine) after `docker compose pull` to pre-cache images.
**Expected:** Script reports `PASS: cold-start Ns <= 30s (SC#1)` — all 6 services reachable before the 30s ceiling.
**Why human:** Measured 31s on M-series Mac during execution due to Docker Desktop port-forwarder hang for prometheus (intermittent Docker Desktop issue, not a code regression). The smoke script gate code is correct. Hardware confirmation required on the actual demo laptop.

#### 2. Manual non-builder deviation walkthrough (SC#3)

**Test:** Hand `docs/DEMO-DEVIATIONS.md` to a presenter who did not build the system. Walk through ALL 5 deviation scenarios. For the OpenAI 5xx scenario: run `echo "127.0.0.1 api.openai.com" | sudo tee -a /etc/hosts` then `docker compose restart backend`, send a chat message, verify ChatKitErrorFallback renders. Cleanup via `sudo sed -i.bak '/127.0.0.1 api.openai.com/d' /etc/hosts`.
**Expected:** None of the deviations cause a full-page crash, blank screen, or unhandled exception. The corrected `/etc/hosts` approach triggers `ChatKitErrorFallback` with the retry button.
**Why human:** Three of the five deviation scenarios require live external environment manipulation. BL-04 is now fixed at the doc level; human confirms the `/etc/hosts` approach actually triggers the error path in a running stack.

#### 3. Grafana dashboard shows meaningful panels

**Test:** After `make demo` + `make seed`, run `make grafana` and open "AgentKit Overview." Check all 10 panels show data or domain-tuned noValue messages.
**Expected:** All 10 non-row panels display data (post-seed) or the exact noValue strings from the dashboard JSON (cold-start). No blank panels, no error panels.
**Why human:** Grafana datasource credential resolution (Postgres datasource with `${POSTGRES_USER}` interpolation from container env) requires a running stack to verify.

#### 4. DEMO.md walkthrough timed under 5 minutes

**Test:** A sales engineer reads DEMO.md aloud while executing the 5 scenes against a running demo stack.
**Expected:** Total time under 5 minutes, presenter comfortable with narrative flow.
**Why human:** Sales-narrative pacing is a human judgment.

#### 5. make test-user-frontend and make test-admin-frontend (Vitest suites)

**Test:** With stack running (`make demo` or `make dev`), run `make test-user-frontend` (expect 42 passing) and `make test-admin-frontend` (expect 202 passing).
**Expected:** Both commands exit 0.
**Why human:** The node:22-alpine image has been shipping without npm in some recent digest pulls (pre-existing Docker infra fragility). Tests passed during Phase 8 execution (confirmed in 08-08-SUMMARY SC#4 evidence) but cannot be reproduced today without confirming image cache state.

---

### Gaps Summary

No code-level gaps remain. All 4 blockers (BL-01..BL-04) and 3 warnings (WR-01..WR-03) from the initial `gaps_found` report are CLOSED with committed code and passing regression tests. The phase goal is achieved at the code-artifact level.

The `status: human_needed` reflects 5 HUMAN-UAT items that were present in the initial report and remain — none were introduced by gap closure:
- Item 1 (cold-start timing) and Items 3-5 are environment/hardware-dependent.
- Item 2 (deviation walkthrough) has been narrowed: the BL-04 doc fix means a human no longer needs to discover a workaround — they follow the corrected `/etc/hosts` instructions — but the live walkthrough itself is still required to confirm the UI error path fires.

---

_Verified: 2026-05-18T14:00:00Z_
_Verifier: Claude (gsd-verifier)_
_Re-verification: Yes — after gap closure plans 08-09, 08-10, 08-11_
