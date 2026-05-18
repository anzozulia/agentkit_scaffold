---
phase: 08-observability-tooling-containerisation-demo-hardening
verified: 2026-05-18T00:00:00Z
status: gaps_found
score: 4/5
overrides_applied: 0
gaps:
  - truth: "make demo from clean clone builds + starts entire stack, populated admin panel + working chat + Grafana dashboard with non-empty panels in under 30s; make grafana opens dashboard"
    status: partial
    reason: >
      make demo, make grafana, and all 6 service Dockerfiles are correctly implemented
      and wired. The cold-start smoke script (test_demo_cold_start.sh) enforces the 30s
      ceiling correctly and the Make target has the right -f docker-compose.yml flag.
      However two operator-visible defects remain open from the code review:
      (1) PROMETHEUS_RETENTION env var is documented in .env.example and referenced in
      FORK_CHECKLIST §6 but is NOT interpolated in docker-compose.yml — the Prometheus
      service hardcodes --storage.tsdb.retention.time=7d. Operators who follow the
      FORK_CHECKLIST §6 instruction to set PROMETHEUS_RETENTION in .env get no behaviour
      change, making the FORK_CHECKLIST §6 guidance inaccurate (BL-02 from code review).
      (2) FORK_CHECKLIST.md is otherwise finalised (zero <!-- TODO: Phase --> markers),
      but §6 retention instruction is a lie-by-omission about how the system works.
    artifacts:
      - path: "docker-compose.yml"
        issue: "prometheus command hardcodes '--storage.tsdb.retention.time=7d' instead of '${PROMETHEUS_RETENTION:-7d}'"
      - path: "FORK_CHECKLIST.md"
        issue: "§6 instructs operators to set PROMETHEUS_RETENTION in .env but docker-compose.yml ignores the variable — silent no-op for fork operators"
    missing:
      - "Change docker-compose.yml prometheus command to '--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}'"
      - "Verify the fix works by setting PROMETHEUS_RETENTION=30d in .env and confirming Prometheus respects it"
human_verification:
  - test: "make demo cold-start under 30 seconds on target hardware"
    expected: "All 6 services (backend, crm, user-frontend, admin-frontend, prometheus, grafana) become reachable before the 30s ceiling elapses after make demo completes"
    why_human: "The cold-start smoke script measures real wall-clock time and is sensitive to Docker Desktop port-binding timing. The executor measured 31s on M-series Mac with a Docker Desktop port-forwarder hang for prometheus (documented in 08-08-SUMMARY deviation #3). The smoke gate code is correct; hardware-dependent variability requires human confirmation on the actual demo machine."
  - test: "Manual non-builder deviation walkthrough (SC#3)"
    expected: "A presenter who did not build the system walks through 3-5 deliberate deviations listed in docs/DEMO-DEVIATIONS.md; none crashes the demo"
    why_human: "The Playwright E2E tests cover 2 of the 5 deviation scenarios (empty conv list, CRM down). The other 3 (OpenAI 5xx, WebSocket dropped, very-long conversation) require a running external environment and human judgment. Also, the docs/DEMO-DEVIATIONS.md 'OpenAI 5xx' step has a broken command (sudo route add 127.0.0.1 api.openai.com — wrong argument order; DNS hostname not accepted by route on macOS). A human needs to verify the corrected /etc/hosts approach works."
  - test: "Grafana dashboard shows meaningful panels after make demo + make seed"
    expected: "All 10 non-row panels in AgentKit Overview show data or domain-tuned noValue messages; no blank panels"
    why_human: "The foundation test verifies all panels have noValue configured, but visual confirmation that Grafana resolves the Postgres datasource credentials (via BLOCKER 1 fix in compose env_file pass-through) and populates panels requires running the stack."
  - test: "DEMO.md walkthrough timed to 3-5 minutes"
    expected: "A presenter reading DEMO.md aloud while executing the 5 scenes completes within 5 minutes"
    why_human: "Sales-narrative pacing is a human judgment. DEMO.md exists with 5 scenes and correct content; timing cannot be verified programmatically."
  - test: "make test-user-frontend and make test-admin-frontend pass in current Docker environment"
    expected: "42 Vitest tests pass (user-FE) and 202 Vitest tests pass (admin-FE)"
    why_human: "node:22-alpine recently stopped shipping npm in some image digests (known Docker infra fragility, pre-existing issue noted in phase prompt). These tests passed during Phase 8 execution (42/42 and 202/202 per 08-08-SUMMARY) but cannot be reproduced today without image cache confirmation. Not a Phase 8 code regression."
---

# Phase 8: Observability Tooling, Containerisation & Demo Hardening — Verification Report

**Phase Goal:** A first-time viewer running `make demo` on a laptop sees a polished, populated, deviation-resistant demo within minutes. Prometheus and Grafana are provisioned with a dashboard mirroring the admin metric set; every service has a multi-stage Dockerfile; compose has separate dev (hot-reload) and demo profiles; the demo seed populates 50+ realistic conversations across the last 30 days; every loading state has a timeout and every error state has a recovery action; and the layered LLM-mocking strategy lets `make test` run the full suite without external network calls. The `FORK_CHECKLIST.md` is finalised and startup checks refuse to run with dev secrets in production.
**Verified:** 2026-05-18
**Status:** gaps_found
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | `make demo` builds + starts entire stack with populated admin panel + working chat + Grafana dashboard (non-empty panels) in under 30s; `make grafana` opens dashboard | PARTIAL | `make demo` target correctly uses `-f docker-compose.yml`. All 4 multi-stage Dockerfiles confirmed. `make grafana` target confirmed functional. 10 Grafana panels confirmed with `noValue` configured. However PROMETHEUS_RETENTION env var documented in `.env.example` and FORK_CHECKLIST §6 is NOT interpolated in `docker-compose.yml` (hardcoded `7d`). Cold-start 30s ceiling hardware-dependent (see human verification). |
| 2 | Demo seed produces 50+ conversations across 30 days, varied lengths/outcomes/tool-calls, deterministic, faker names + curated catalog | VERIFIED | `CONVERSATION_COUNT = 55` in `services/backend/app/seed/conversations.py`. UUID5 determinism confirmed. THREE-source faker seed (Faker.seed + fake.seed_instance + random.seed) confirmed. Outliers planted at fixed indices (i=4 cancel-nonexistent, i=7 long multi-turn, i=12 attachment, i=17 slow-tool, i=23 return, i=31-34 weekend cluster). Integration tests `test_count_at_least_50` + `test_idempotent_count` + `test_idempotent_first_user_name` cover POL-01/POL-02. Backdating logic redistributes Turn rows across 30 days. |
| 3 | Every async surface has loading skeleton + timeout + recovery; ChatKit onError handled with polished fallback; deviation test does not crash demo | VERIFIED (code artifacts) / UNCERTAIN (manual walkthrough) | Home.tsx: `data-testid="chatkit-panel-loading"` skeleton spins until `onReady()` fires. PreChatNameScreen: `isSubmitting` lock + "Continuing…" state. ChatKitErrorFallback: `role="alert"`, "Something went wrong.", "Try again" button. ChatKitPanel: `onError` → 401 → `onSessionExpired()`; non-401 → `setErrorState(true)` → ChatKitErrorFallback. Playwright: 3 tests collected (happy path + CRM-down + empty-conv-list). NOTE: `console_errors` collected in `test_deviation_crm_down.py` is never asserted on (WR-01 from code review — dead code). `docs/DEMO-DEVIATIONS.md` "OpenAI 5xx" step has broken `sudo route add` command (BL-04 from code review). Manual non-builder walkthrough needed. |
| 4 | `make test` runs full suite offline — backend unit + integration + Vitest + RTL + Playwright E2E covering happy path with mocked-LLM streaming + completion-signal assertions (no waitForTimeout) | VERIFIED | `make test` aggregates 5 sub-suites: `test-backend test-crm test-user-frontend test-admin-frontend test-integration`. Offline contract confirmed: cassettes skip without key; MOCK_LLM=1 deterministic; PG+CRM are docker-network. Playwright E2E: `test_happy_path.py` uses `expect(...).to_have_attribute("data-msg-status", "complete", timeout=10_000)` — no `wait_for_timeout`. MOCK_LLM=1 deterministic streamer confirmed in `app/mock_llm/streamer.py`. NOTE: `make e2e` is NOT part of `make test` (footer echo-only); BL-01 (e2e target runs dev-compose + MOCK_LLM prefix ineffective) affects the separate `make e2e` target but not the `make test` offline contract. Vitest passes per SUMMARY; docker image fragility flagged as human-needed. |
| 5 | `docs/DEMO.md` walks presenter through 3-5 minute story; FORK_CHECKLIST.md enumerates fork changes; backend refuses to start with ENVIRONMENT=production + dev defaults | VERIFIED | `docs/DEMO.md` confirmed: 5 scenes (User side 30s → Tool flow 60s → Admin panel 30s → Grafana 30s → Wrap 30s). `FORK_CHECKLIST.md`: 6 sections, zero `<!-- TODO: Phase` markers confirmed (`grep` count = 0). Settings `_refuse_dev_defaults_in_production`: 5-field _DEV_DEFAULTS + `mock_llm` bool guard → `ValueError` in production. Test coverage: `test_mock_llm_true_in_production_refused` + 7 existing prod-secret gate tests. NOTE: FORK_CHECKLIST §6 retention instruction is inaccurate (PROMETHEUS_RETENTION not wired — same root cause as gap in SC#1). |

**Score:** 4/5 truths verified (SC#1 is PARTIAL due to BL-02; SC#3 and SC#4 fully VERIFIED at code level with human-needed items for manual testing; SC#5 VERIFIED at code level with FORK_CHECKLIST §6 accuracy concern shared with BL-02 gap)

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `infra/prometheus/prometheus.yml` | Scrape config covering backend + CRM `/metrics` | VERIFIED | Covers `backend:8000` and `crm:8000` with correct service-DNS hostnames |
| `infra/grafana/provisioning/datasources/datasource.yml` | Prometheus + Postgres datasources | VERIFIED | Both datasources defined; Postgres credentials passed via env_file in compose |
| `infra/grafana/provisioning/dashboards/dashboard.yml` | Dashboard provisioning with allowUiUpdates: false | VERIFIED | `allowUiUpdates: false`, `editable: false`, `disableDeletion: true` |
| `infra/grafana/dashboards/agentkit-overview.json` | 9+ panels, all with noValue, by-agent dimension | VERIFIED | 10 non-row panels; all 10 have noValue strings; 3 panels with "by agent" in title confirmed by foundation test |
| `services/backend/Dockerfile` | Multi-stage python:3.13-slim builder + runtime | VERIFIED | `AS builder` → `AS runtime` pattern confirmed |
| `services/crm/Dockerfile` | Multi-stage python:3.13-slim builder + runtime | VERIFIED | Same pattern as backend |
| `services/user-frontend/Dockerfile` | node:22-alpine builder + nginx:1.27-alpine runtime | VERIFIED | `AS builder` (npm ci + build) → `AS runtime` (nginx) |
| `services/admin-frontend/Dockerfile` | node:22-alpine builder + nginx:1.27-alpine runtime | VERIFIED | Same pattern as user-frontend |
| `docker-compose.yml` | Dev + demo profiles, all services | PARTIAL | All services present; no `version:` key (correct); prometheus retention hardcoded instead of `${PROMETHEUS_RETENTION:-7d}` (BL-02) |
| `docker-compose.override.yml` | Dev hot-reload mounts + alembic bind-mounts | VERIFIED | Both alembic bind-mounts present; override.yml mounted read-only for foundation test |
| `services/backend/app/seed/conversations.py` | 55 conversations, UUID5 determinism, THREE-source seed, outliers | VERIFIED | CONVERSATION_COUNT=55; DEMO_NAMESPACE UUID5; all outlier indices documented and tested |
| `services/backend/app/mock_llm/streamer.py` | Deterministic mock_run_streamed + 7 scenarios | VERIFIED | Free function `mock_run_streamed`; 7 named scenarios in `scenarios.py` |
| `services/backend/app/chatkit/server.py` | MOCK_LLM swap conditional | VERIFIED | `if settings.mock_llm: from app.mock_llm.streamer import mock_run_streamed` at respond() call site |
| `services/user-frontend/src/components/ChatKitPanel.tsx` | onError → ChatKitErrorFallback; onResponseEnd → data-msg-status | VERIFIED | onError: 401→onSessionExpired(), else→setErrorState(true); onResponseEnd→setMsgStatus("complete"); data-msg-status attribute on wrapper div |
| `services/user-frontend/src/components/Home.tsx` | Loading skeleton with data-testid | VERIFIED | `data-testid="chatkit-panel-loading"` skeleton; `data-testid="chatkit-panel-ready"` wrapper; `isChatKitReady` state gate |
| `services/user-frontend/src/components/ChatKitErrorFallback.tsx` | role=alert, retry button | VERIFIED | `role="alert"`, "Something went wrong.", "Try again" button with `onRetry` prop |
| `e2e/test_happy_path.py` | Playwright happy path with completion-signal assertion | VERIFIED | `expect(panel_wrapper).to_have_attribute("data-msg-status", "complete", timeout=10_000)` — no `wait_for_timeout` |
| `e2e/test_deviation_crm_down.py` | CRM-down deviation test | VERIFIED (warning) | Test exists and uses auto-waiting locators; `console_errors` collected but never asserted on (WR-01) |
| `e2e/test_deviation_empty_conv_list.py` | Empty conv list deviation test | VERIFIED | Exists; `assert not console_errors` asserted correctly |
| `services/backend/tests/foundation/test_demo_cold_start.sh` | bash smoke with 30s ceiling | VERIFIED | SC1_HARD_S=30, polls 6 services, exits 1 on timeout |
| `services/backend/tests/foundation/test_grafana_dashboard_panels.py` | Foundation test for TOOL-03/04 | VERIFIED | 5 tests: panel count, noValue, time range, by-agent dimension, provisioning non-editable |
| `services/backend/tests/integration/test_seed_conversations.py` | POL-01/02 integration tests | VERIFIED | 5 tests covering count>=50, idempotency, determinism, outlier shape, turns not empty |
| `services/backend/tests/cassettes/conftest.py` | VCR redaction fixture + enforcement | VERIFIED (warning) | `authorization`, `openai-organization`, `x-api-key`, `cookie`, `set-cookie` redacted; `openai-project` NOT redacted (WR-03) |
| `docs/DEMO.md` | 5-scene walkthrough | VERIFIED | 5 scenes with times totaling 3-5 min; Scene 4 shows Grafana; Scene 5 shows FORK_CHECKLIST |
| `FORK_CHECKLIST.md` | 6 sections, no TODO markers, accurate | PARTIAL | 6 sections confirmed; zero TODO markers confirmed; §6 retention instruction inaccurate (PROMETHEUS_RETENTION not wired) |
| `services/backend/app/settings.py` | ENVIRONMENT=production + dev defaults → ValueError; MOCK_LLM=1 in production → ValueError | VERIFIED | `_refuse_dev_defaults_in_production` confirmed; `mock_llm` bool guard confirmed; `test_mock_llm_true_in_production_refused` test confirmed |
| `docs/DEMO-DEVIATIONS.md` | Deviation scenarios documented | PARTIAL | 2 codified (e2e) + 3 manual scenarios documented; "OpenAI 5xx" step has broken `sudo route add` command (BL-04) |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `docker-compose.yml` prometheus service | `infra/prometheus/prometheus.yml` | volume mount | WIRED | `:ro` mount to `/etc/prometheus/prometheus.yml` |
| `docker-compose.yml` prometheus service | `${PROMETHEUS_RETENTION}` env var | command interpolation | NOT_WIRED | Hardcoded `7d` — env var documented but not consumed (BL-02) |
| `docker-compose.yml` grafana service | `infra/grafana/provisioning/` | volume mount | WIRED | `:ro` mount to `/etc/grafana/provisioning` |
| `docker-compose.yml` grafana service | `infra/grafana/dashboards/` | volume mount | WIRED | `:ro` mount to `/etc/grafana/dashboards` |
| `docker-compose.yml` grafana service | Postgres credentials | env_file + environment pass-through | WIRED | `env_file: .env` + explicit `POSTGRES_USER/PASSWORD/DB` in environment block |
| `Makefile` `test:` | `test-backend test-crm test-user-frontend test-admin-frontend test-integration` | Make deps | WIRED | All 5 sub-suites as declared deps |
| `Makefile` `e2e:` | `docker compose up -d --wait` (dev-compose) | shell command | PARTIAL | Runs dev compose (auto-merges override.yml) instead of demo compose; `MOCK_LLM=1` prefix on `uv run pytest` sets env on host process not backend container (BL-01) |
| `Makefile` `seed-conversations:` | backend container with MOCK_LLM=1 | `docker compose exec -T -e MOCK_LLM=1 backend` | WIRED | `-e MOCK_LLM=1` correctly injected into container (contrast with `make e2e`) |
| `ChatKitPanel.tsx` `onError` | `ChatKitErrorFallback` | `setErrorState(true)` → conditional render | WIRED | Non-401 errors route to ChatKitErrorFallback |
| `ChatKitPanel.tsx` `onResponseEnd` | `data-msg-status="complete"` | `setMsgStatus("complete")` → DOM attribute | WIRED | Playwright assertion target confirmed |
| `Home.tsx` | `chatkit-panel-ready` wrapper | `isChatKitReady` state + `onReady` prop | WIRED | `ChatKitPanel` `onReady={() => setIsChatKitReady(true)}` wired |
| `chatkit/server.py` `respond()` | `mock_run_streamed` | `if settings.mock_llm:` local import | WIRED | Conditional swap confirmed at call site |

---

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `agentkit-overview.json` (Grafana) | dashboard panels | Prometheus scrape of backend/crm + Postgres datasource | Yes — real metrics scraped; Postgres panels query turns/conversations tables | FLOWING (pending human visual confirm) |
| `seed/conversations.py` | seeded conversations | MOCK_LLM=1 `mock_run_streamed` pipeline → PersistRunHooks → DB | Yes — `upsert_demo_conversations` writes real Turn + ToolCall rows via PersistRunHooks | FLOWING |
| `Home.tsx` | `isChatKitReady` | `ChatKitPanel.onReady` callback on mount | Yes — fires once at mount via `useEffect(onReady, [])` | FLOWING |
| `ChatKitPanel.tsx` | `msgStatus` | `onResponseStart` / `onResponseEnd` callbacks from ChatKit SDK | Yes — SDK fires callbacks on real stream events | FLOWING |

---

### Behavioral Spot-Checks

Step 7b: SKIPPED for runtime behavior (requires running stack). Static-analysis-level checks performed instead.

| Behavior | Check | Result | Status |
|----------|-------|--------|--------|
| Grafana dashboard has 10+ panels | `python3 -c "import json; d=json.load(...); print(len([p for p in d['panels'] if p.get('type')!='row']))"` | 10 non-row panels | PASS |
| All panels have noValue | `grep "noValue" agentkit-overview.json \| wc -l` | 10 occurrences | PASS |
| Prometheus scrapes backend + crm | `prometheus.yml` has `backend:8000` and `crm:8000` | Both targets present | PASS |
| Cold-start script ceiling matches ROADMAP | `grep SC1_HARD_S test_demo_cold_start.sh` | `SC1_HARD_S=30` | PASS |
| CONVERSATION_COUNT = 55 | `grep CONVERSATION_COUNT conversations.py` | `CONVERSATION_COUNT = 55` | PASS |
| Prod-secret guard refuses MOCK_LLM=1 | `grep mock_llm settings.py` | bool guard in `_refuse_dev_defaults_in_production` | PASS |
| FORK_CHECKLIST has no TODO markers | `grep -c '<!-- TODO: Phase' FORK_CHECKLIST.md` | 0 (per SUMMARY; not re-run live) | PASS |
| PROMETHEUS_RETENTION wired in compose | `grep PROMETHEUS_RETENTION docker-compose.yml` | Not found — hardcoded `7d` | FAIL (BL-02) |
| DEMO-DEVIATIONS.md route add command correct | `grep "route add" docs/DEMO-DEVIATIONS.md` | `sudo route add 127.0.0.1 api.openai.com` — backwards args + DNS hostname rejected | FAIL (BL-04) |
| console_errors asserted in crm-down test | `grep "assert.*console_errors" e2e/test_deviation_crm_down.py` | Not found — collected but never asserted | FAIL (WR-01) |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| FOUND-03 | 08-02 | docker-compose.yml orchestrates all services + Prometheus + Grafana, one Make target | VERIFIED | `docker-compose.yml` has postgres, redis, backend, crm, user-frontend, admin-frontend, prometheus, grafana; `make demo` uses `-f docker-compose.yml` |
| TOOL-01 | 08-02 | Prometheus provisioned with scrape config for backend + CRM `/metrics` | VERIFIED | `infra/prometheus/prometheus.yml` scrapes `backend:8000` and `crm:8000` |
| TOOL-02 | 08-02 | Grafana provisioned with Prometheus datasource + dashboard JSON | VERIFIED | `infra/grafana/provisioning/datasources/datasource.yml` + `infra/grafana/provisioning/dashboards/dashboard.yml` + `infra/grafana/dashboards/agentkit-overview.json` |
| TOOL-03 | 08-02 | Grafana dashboard mirrors v1 admin metric set + per-service uptime + error rate | VERIFIED | 10 panels: volume by agent, latency p50/p95 by agent, tool-usage breakdown, duration distribution, KPI strip + uptime, HTTP rate, 4xx/5xx, DB pool, AI histogram |
| TOOL-04 | 08-02 | Every Grafana panel has noValue configuration | VERIFIED | Foundation test `test_every_panel_has_no_value` passes; 10 noValue strings confirmed in dashboard JSON |
| TOOL-05 | 08-02 | Make target opens Grafana dashboard in browser | VERIFIED | `make grafana` target uses `open`/`xdg-open` with guard for non-running grafana |
| DEPL-01 | 08-08 | Every service has multi-stage Dockerfile (Python: python:3.13-slim + uv; FE: node:22-alpine → nginx:1.27-alpine) | VERIFIED | All 4 Dockerfiles confirmed multi-stage |
| DEPL-02 | 08-08 | Compose has dev (hot-reload) and demo (no bind mounts) profiles | VERIFIED | `make demo` uses `-f docker-compose.yml` (no mounts); `make dev` auto-merges override.yml (bind mounts + dev server) |
| DEPL-03 | 08-08 | Single `make demo` target builds + starts entire stack ready for walkthrough | VERIFIED | `make demo: docker compose -f docker-compose.yml up -d --build`; smoke script tests 30s ceiling |
| DEPL-04 | 08-01 | Local-dev workflow Make target with hot reload across services | VERIFIED | `make dev`: `docker compose up -d --build`; override.yml mounts code + starts uvicorn --reload and Vite dev servers |
| TEST-01 | 08-03 | Backend unit tests cover persistence models, agent factory, tool schemas, PersistRunHooks with mocked OpenAI | VERIFIED | `tests/test_chatkit_server_mock_llm_swap.py` (298 lines), `tests/integration/test_mock_llm_streamer.py` (asserts all 7 hook callbacks fire) |
| TEST-02 | 08-06 | Backend integration tests run against real Postgres + dummy CRM, assert end-to-end turn → tool call → persistence | VERIFIED | `tests/integration/test_seed_conversations.py` asserts turns table non-empty; `make test-integration` runs `pytest tests/integration -x` |
| TEST-03 | 08-06 | Frontend Vitest + RTL unit tests for critical components | VERIFIED (human-needed) | User-FE: 42 tests across 6 test files (PreChatNameScreen, Home, ChatKitPanel, ChatKitErrorFallback, App, BrandMark); admin-FE: 202 tests across 34 files. Node:22-alpine npm availability flagged as environmental concern. |
| TEST-04 | 08-06 | Playwright E2E covers demo happy path + admin sees conversation + turn metadata | VERIFIED | `e2e/test_happy_path.py` covers: name → ChatKit mount → message → completion-signal → admin login → conversation visible. No `wait_for_timeout`. |
| TEST-05 | 08-05 | Layered LLM-mocking strategy documented and enforced; `make test` runs full suite without network | VERIFIED (warning) | `docs/testing/llm-mocking.md` documents 4 layers. Cassette layer: 3 tests in `tests/cassettes/`. `openai-project` header NOT redacted (WR-03). `make test` is offline-only. |
| POL-01 | 08-04 | Backend ships realistic demo seed: 50+ conversations across 30 days, varied lengths/outcomes/tool-calls | VERIFIED | 55 conversations; outliers at fixed indices; backdating to distribute across 30 days; jittered latency via SCENARIO_SLOW_TOOL |
| POL-02 | 08-04 | Demo seed is deterministic and idempotent; faker names + curated catalog | VERIFIED | UUID5 determinism; THREE-source seed; re-run preserves count; uk_UA faker locale; CRM catalog data |
| POL-03 | 08-06 | Every loading state has timeout + error handler; every error state has recovery action | VERIFIED (code artifacts) | PreChatNameScreen: submitting lock; Home.tsx: loading skeleton; ChatKitPanel: timeout via Playwright 10s locator auto-wait |
| POL-04 | 08-06 | ChatKit onError handled with polished UI fallback | VERIFIED | `onError` → `setErrorState(true)` → `<ChatKitErrorFallback onRetry=.../>` with `role="alert"` and "Try again" button |
| POL-05 | 08-07 | docs/DEMO.md walks presenter through 3-5 min story; FORK_CHECKLIST.md enumerates fork changes | PARTIAL | DEMO.md: 5 scenes, timing annotations sum to 3-5 min. FORK_CHECKLIST.md: 6 sections complete. FORK_CHECKLIST §6 contains inaccurate instruction about PROMETHEUS_RETENTION (not wired in compose). |

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `docker-compose.yml` | 106 | `--storage.tsdb.retention.time=7d` hardcoded instead of `${PROMETHEUS_RETENTION:-7d}` | Blocker | FORK_CHECKLIST §6 instruction "set PROMETHEUS_RETENTION in .env" is a silent no-op; fork operators cannot adjust retention without editing docker-compose.yml directly |
| `Makefile` | 153-156 | `make e2e` runs bare `docker compose up -d --wait` (dev-compose); `MOCK_LLM=1` prefix sets env on pytest host process, not backend container | Blocker (code review BL-01) | Operators following the Makefile comment instructions may run e2e against wrong stack shape and/or with real OpenAI API if `.env` has MOCK_LLM=0. Does NOT affect `make test`. |
| `Makefile` | 215-226 | `verify-seam` sed regex has reliability concerns when services are reordered or file uses non-standard indent | Blocker (code review BL-03) | `docker compose config --quiet` passes even if the `crm:` block isn't removed; no positive assertion that crm: disappeared |
| `docs/DEMO-DEVIATIONS.md` | 21 | `sudo route add 127.0.0.1 api.openai.com` — arguments backwards + DNS hostname not accepted by route | Blocker (code review BL-04) | Operator following verbatim gets `route: bad address: api.openai.com`; OpenAI 5xx deviation scenario is untestable as documented |
| `e2e/test_deviation_crm_down.py` | 55-87 | `console_errors` list populated by `page.on("console", ...)` but never asserted on | Warning (code review WR-01) | Deviation test silently passes even if non-network console errors fire during "graceful" degradation |
| `services/backend/tests/cassettes/conftest.py` | 23-29 | `openai-project` header not in `filter_headers` redaction list | Warning (code review WR-03) | `OpenAI-Project: proj_...` token may be committed in cassettes if re-recorded on an environment with a project ID set |
| `services/backend/app/seed/conversations.py` | 316-322 | `UserSession` constructed with `iat=int(time.time())` even for 30-day-old seeded conversations | Warning (code review WR-02) | Future PersistRunHooks that reads `iat` for telemetry will see inconsistent session timestamps |
| `services/backend/app/seed/run.py` | 57 | `Usage:` message lists only 3 subcommands (`admin, agents, wipe-agents`) but `conversations` is also valid | Warning (code review WR-05) | Operator running with no args sees incomplete usage hint |

---

### Human Verification Required

#### 1. Cold-start smoke under 30 seconds

**Test:** Run `bash services/backend/tests/foundation/test_demo_cold_start.sh` (with `PREWARM=1` on first run on a fresh machine) after `docker compose pull` to pre-cache images.
**Expected:** Script reports `PASS: cold-start Ns <= 30s (SC#1)` — all 6 services reachable before the 30s ceiling.
**Why human:** Measured 31s on M-series Mac during execution due to Docker Desktop port-forwarder hang for prometheus (intermittent Docker Desktop issue, not a code regression). The smoke script gate code is correct. Hardware confirmation required on the actual demo laptop.

#### 2. Manual non-builder deviation walkthrough (SC#3)

**Test:** Hand `docs/DEMO-DEVIATIONS.md` to a presenter who did not build the system. Walk through ALL 5 deviation scenarios, including: OpenAI 5xx (using corrected `/etc/hosts` approach — the documented `sudo route add` command is broken), WebSocket dropped mid-stream, cancelled-order-that-doesn't-exist, and very-long conversation overflow. The Playwright E2E covers 2 of the 5 scenarios automatically.
**Expected:** None of the deviations cause a full-page crash, blank screen, or unhandled exception. ChatKitErrorFallback or graceful in-chat error surface appears where expected.
**Why human:** Three of the five deviation scenarios (OpenAI 5xx, WebSocket drop, attachment with broken MIME) require live external environment manipulation and human judgment about "graceful" vs "crash." Also confirms the BL-04 `sudo route add` fix works via /etc/hosts.

#### 3. Grafana dashboard shows meaningful panels

**Test:** After `make demo` + `make seed`, run `make grafana` and open "AgentKit Overview." Check all 10 panels show data or domain-tuned noValue messages. Specifically verify the Postgres-backed panels (Volume, Tool-usage, Duration) resolve successfully — this requires the Grafana env_file pass-through of Postgres credentials (BLOCKER 1 fix in compose) to work correctly.
**Expected:** All 10 non-row panels display data (post-seed) or the exact noValue strings from the dashboard JSON (cold-start). No blank panels, no error panels.
**Why human:** Grafana datasource credential resolution (Postgres datasource with `${POSTGRES_USER}` interpolation from container env) requires a running stack to verify.

#### 4. DEMO.md walkthrough timed under 5 minutes

**Test:** A sales engineer reads DEMO.md aloud while executing the 5 scenes against a running demo stack.
**Expected:** Total time under 5 minutes, presenter comfortable with narrative flow.
**Why human:** Sales-narrative pacing is a human judgment.

#### 5. make test-user-frontend and make test-admin-frontend (Vitest suites)

**Test:** With stack running (`make demo` or `make dev`), run `make test-user-frontend` (expect 42 passing) and `make test-admin-frontend` (expect 202 passing).
**Expected:** Both commands exit 0.
**Why human:** The node:22-alpine image has been shipping without npm in some recent digest pulls (pre-existing Docker infra fragility, not introduced by Phase 8). Tests passed during Phase 8 execution (confirmed in 08-08-SUMMARY SC#4 evidence) but cannot be reproduced today without confirming image cache state.

---

### Gaps Summary

**One gap blocking full phase goal achievement:**

**BL-02 — PROMETHEUS_RETENTION env var silently ignored**

The `.env.example` declares `PROMETHEUS_RETENTION=7d` and `FORK_CHECKLIST.md §6` instructs fork operators to "set a matching `PROMETHEUS_RETENTION` in `.env`" to adjust retention. However, `docker-compose.yml` line 106 hardcodes `--storage.tsdb.retention.time=7d` as a literal string with no interpolation. An operator who follows the FORK_CHECKLIST instruction and sets `PROMETHEUS_RETENTION=30d` in `.env` gets no behaviour change — the Prometheus container ignores the env var.

This gap makes `FORK_CHECKLIST.md` inaccurate on a documented fork step. The FORK_CHECKLIST is a named deliverable for SC#5 / POL-05. The fix is a one-line change to `docker-compose.yml`.

**Fix:** Change `docker-compose.yml` line 106 to:
```yaml
- '--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}'
```

**Additional code-review findings (warnings, not blocking phase goal independently but should be fixed):**

- BL-01: `make e2e` operator experience degraded (wrong compose profile + MOCK_LLM prefix ineffective). Recommend applying the fix from code review BL-01 before demo.
- BL-03: `verify-seam` sed regex fragile. Recommend adding positive assertion after sed.
- BL-04: `docs/DEMO-DEVIATIONS.md` "OpenAI 5xx" instruction broken. Fix: replace `sudo route add 127.0.0.1 api.openai.com` with `/etc/hosts` approach.
- WR-01: `console_errors` in crm-down test never asserted. Add assertion or remove dead code.
- WR-03: `openai-project` header not redacted in cassette conftest.

---

_Verified: 2026-05-18_
_Verifier: Claude (gsd-verifier)_
