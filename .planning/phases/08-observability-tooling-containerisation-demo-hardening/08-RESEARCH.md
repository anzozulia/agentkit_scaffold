# Phase 8: Observability Tooling, Containerisation & Demo Hardening — Research

**Researched:** 2026-05-18
**Domain:** Observability provisioning + containerisation + layered test harness + demo polish (sales-engineer cold-start posture)
**Confidence:** HIGH (most decisions inherit from CONTEXT.md locks + 7 prior phases of accumulated codebase; library versions verified)

## Summary

Phase 8 is execution-heavy, design-light. CONTEXT.md locks D-01..D-04; STACK.md fixes the library set (Grafana provisioning JSON-as-code, polyfactory 2.22+, pytest-recording/vcrpy, pytest-playwright 0.7.2, prometheus-fastapi-instrumentator 7.1.0). The work that remains for the planner is:

1. **Wire** Prometheus + Grafana into `docker-compose.yml` (no new architecture; standard Grafana provisioning shape).
2. **Add CRM `/metrics`** — single-line `Instrumentator().instrument(app).expose(app)` mirroring backend's `register_metrics`.
3. **Implement `MOCK_LLM=1` env-mode** in the backend — a deterministic-pacing fake of `Runner.run_streamed` that produces both Playwright-deterministic streams AND realistic seed-time conversation persistence (single mode, dual use).
4. **Implement the conversation seeder** — `app/seed/conversations.py` driven by faker `uk_UA`, polyfactory for shapes, 50+ conversations across 30 days, idempotent, deterministic, planted outliers.
5. **Fill `make test-integration` + `make e2e`** — compose-spun-up Postgres+CRM for integration; pytest-playwright in a new `e2e/` folder.
6. **Layer the cassette tests** surgically — exactly 3 cassettes (`Runner.run_streamed` post-mono-agent shape; `/v1/models` discovery; ChatKit attachment-create) with redacted `Authorization` header.
7. **Polish FE loading states** — pre-chat skeleton, ChatKit panel-init wait, 2 Playwright deviation tests.
8. **Finalise docs** — replace 4 FORK_CHECKLIST.md TODOs, write `docs/DEMO.md` (5-scene script), write `docs/DOCKER-TROUBLESHOOTING.md` + `docs/DEMO-DEVIATIONS.md`.

**Primary recommendation:** Sequence the work so `MOCK_LLM=1` lands BEFORE the conversation seeder (the seeder consumes it). Land Grafana provisioning + CRM `/metrics` in parallel with cassette tests + Playwright suite (no inter-dependency). Land FORK_CHECKLIST + DEMO.md last (depends on final shape of everything else). Target plan count: 6-8 plans, paralleliseable in 2 waves.

## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01 (LOCKED): Grafana panel set mirrors admin 1:1 PLUS an ops layer.** The dashboard ships the 5 admin chart surfaces (Volume, Latency p50/p95, Tool-usage breakdown, Duration/messages distribution, KPI strip) AND an ops row (per-service uptime, HTTP request rate by route, 4xx/5xx error rate, DB-pool gauge, AI-turn duration histogram). Total panel count ~9-11.
- **D-02 (LOCKED): Default dashboard time range = Last 7d. Per-panel `noValue` config + custom empty-state messages.** No synthetic Prometheus pre-population at seed time. Seed window is 30d (POL-01) but the dashboard opens on 7d for denser visuals. Postgres-backed panels show real seed data immediately; Prometheus-backed panels (ops row) fill in within ~60s — acceptable inside SC#1 30s envelope. Every panel: `noValue` payload + empty-state message.
- **D-03 (LOCKED): Per-agent dimension preserved on every relevant Grafana panel.** Latency-by-agent, Tool-usage-by-agent, Volume-by-agent all carry `agent` dimension. Mono-agent demo shows single stripes; forks re-enabling handoff get populated by-agent view with zero JSON edits.
- **D-04 (LOCKED): Both docker papercuts get code fix + `docs/DOCKER-TROUBLESHOOTING.md`.**
  - Papercut 1: Add `./services/backend/alembic:/app/alembic` + `./services/crm/alembic:/app/alembic` to `docker-compose.override.yml`.
  - Papercut 2: Investigate macOS overlay-fs `pyproject.toml` inode race. If unfixable, ship `make sync-deps` wrapper.

### Claude's Discretion

- **Demo seed strategy (POL-01/02) — DELEGATED.** Sensible default: run conversations through agent at seed time with `MOCK_LLM=1`. Locale `uk_UA`, faker-driven names, 50+ conversations across 30d, deterministic + idempotent. Plant outliers per Pitfall #17.
- **Layered test + deviation strategy (TEST-05, POL-03/04) — DELEGATED.** Three layers (unit-mocks + cassettes + manual smoke) + deviation manual.
- **FORK_CHECKLIST + DEMO.md narrative (POL-05) — DELEGATED.** Defaults documented in CONTEXT.md.

### Deferred Ideas (OUT OF SCOPE)

- Synthetic Prometheus pre-population at seed time
- Loki for log aggregation
- Postgres LISTEN/NOTIFY or Redis pub/sub swap for ConversationBus
- CI pipeline (GitHub Actions)
- Per-tenant rate limits
- CRM custom Prometheus collectors (stock HTTP only)
- Compose `profiles:` keyword migration
- Pre-populating admin / agent_configs as multi-agent at seed time

## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| FOUND-03 | `docker-compose.yml` orchestrates all services + Prometheus + Grafana, runnable via Make for dev + demo profiles | Workstream 1 + 2 — Grafana/Prometheus added; existing two-file pattern preserved (D-05 locked Phase 1) |
| TOOL-01 | Prometheus provisioned with scrape config covering backend `/metrics` + CRM `/metrics` | Workstream 1 — `infra/prometheus/prometheus.yml`; CRM gets `Instrumentator()` mount |
| TOOL-02 | Grafana provisioned with Prometheus datasource + dashboard JSON committed to `infra/grafana/` | Workstream 1 — `infra/grafana/provisioning/{datasources,dashboards}/*.yaml` + `infra/grafana/dashboards/*.json` |
| TOOL-03 | Dashboard mirrors v1 admin metric set + per-service uptime + error rate | D-01 locked: 5 admin-mirror panels + 5 ops panels; ~9-11 total |
| TOOL-04 | Every Grafana panel sets `noValue` for cold-start empty state | D-02 locked: per-panel `noValue` + custom empty-state messages |
| TOOL-05 | Make target opens Grafana dashboard in browser | `make grafana` — `open http://localhost:3000` (macOS) / `xdg-open` (Linux) |
| DEPL-01 | Every service has a Dockerfile (multi-stage Python + uv; node-alpine → nginx-alpine FE) | Already shipped Phase 1 (52MB backend, 20MB FE); Phase 8 audits + hardens |
| DEPL-02 | Compose has separate dev (hot-reload + mounts) and demo (no mounts, optimized) profiles | Two-file pattern: `docker-compose.yml` + `docker-compose.override.yml` (D-05 locked Phase 1) |
| DEPL-03 | Single `make demo` builds + starts entire stack ready for walkthrough | Already shipped Phase 1; Phase 8 adds Prometheus + Grafana to base file |
| DEPL-04 | Local-dev workflow has its own Make target with hot reload | Already shipped Phase 1; Phase 8 adds two papercut code fixes per D-04 |
| TEST-01 | Backend unit tests cover models / agent factory / tool schemas / PersistRunHooks with mocked OpenAI | Already largely in place from Phases 3-7 (253 passed + 1 skipped per Phase 6 state) |
| TEST-02 | Backend integration tests against real Postgres + dummy CRM (testcontainers or compose) | Workstream 3 — compose-spun-up Postgres+CRM (recommendation: NOT testcontainers; see §Integration Layer below) |
| TEST-03 | Frontend (admin + user) Vitest + RTL unit tests for critical components | Admin already has 40 skeleton/loading instances + tests; user FE adds tests for PreChatNameScreen, ChatKitErrorFallback, Home |
| TEST-04 | Playwright E2E covers demo happy path (user → name → AI tool call → admin sees conversation) | Workstream 3 — pytest-playwright in `e2e/`; `MOCK_LLM=1` backend pacing |
| TEST-05 | Layered LLM-mocking strategy documented + enforced; `make test` runs entire suite offline | Workstream 3 — three layers (unit-mocks + cassettes + manual smoke) + `MOCK_LLM=1` for Playwright |
| POL-01 | Backend ships realistic demo seed: 50+ conversations across 30 days | Workstream 4 — `app/seed/conversations.py` via `MOCK_LLM=1` agent runs, faker `uk_UA` |
| POL-02 | Demo seed is deterministic + idempotent | Faker seeded; conversations keyed by deterministic UUID5 so re-run upserts not duplicates |
| POL-03 | Every loading state has timeout + recovery | Workstream 4 — pre-chat skeleton (new), ChatKit panel-init wait (new), existing ChatKitErrorFallback (POL-04 baseline) |
| POL-04 | ChatKit `onError` handled with polished UI fallback | Existing `ChatKitErrorFallback.tsx` — verify coverage; lightly polish if needed |
| POL-05 | `docs/DEMO.md` walkthrough; FORK_CHECKLIST.md finalised | Workstream 4 — 4 TODO markers replaced; 5-scene DEMO.md per CONTEXT.md narrative |

## Project Constraints (from CLAUDE.md)

The planner MUST honor these directives:

- **No CI in v1.** All test running is Makefile + local; no GitHub Actions.
- **`.env` is the only config source.** Every variable goes through `pydantic-settings`. `.env.example` documents every variable. No alternate config files.
- **`org_id` on every persistence model from day one.** Seed conversations carry `SINGLE_TENANT_ORG_ID`.
- **Don't wrap ChatKit / Agents SDK primitives.** The `MOCK_LLM=1` switch must NOT introduce a wrapper class — it should be a module-level `Runner.run_streamed` swap behind an env-var check (see §`MOCK_LLM=1` design).
- **Backend Postgres is source of truth.** Seeded conversations write to normalised `conversations` + `turns` + `tool_calls` + `run_items` rows via the same `PersistRunHooks` seam used in production.
- **Tool input models use concrete typed fields with `extra='forbid'`.** Polyfactory factories must respect this; do NOT use `Dict[str, Any]`.
- **Models loaded dynamically from `/v1/models` at startup.** Seed should pick the same model IDs the real production startup discovers (already cached in `app.state.available_models`).
- **Single-worker uvicorn in v1.** Demo profile keeps `--workers 1`. Documented swap path to Redis pub/sub.
- **REST default; WS only for admin live conversation-detail stream.** Phase 8 does NOT add new WS endpoints.
- **Dummy CRM lives in its own Postgres schema with its own `Base` and its own Alembic.** CRM `/metrics` mount lives inside `services/crm/`, NOT in backend.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Prometheus scraping | Infra (Compose service) | — | Standard observability tier; not in app code |
| Grafana provisioning (datasources + dashboards) | Infra (Compose service) + Repo (JSON-as-code) | — | TOOL-02 explicitly requires JSON committed to `infra/grafana/` |
| Backend `/metrics` | API / Backend | — | Already shipped Phase 3 via `prometheus_fastapi_instrumentator` |
| CRM `/metrics` | API / Backend (CRM service) | — | TOOL-01 explicitly covers CRM; same Instrumentator pattern |
| Custom Prometheus collectors | API / Backend | — | Already shipped Phase 5/7.4 in `app/obs/metrics.py` (9 custom + Instrumentator) |
| `MOCK_LLM=1` env-mode swap | API / Backend | — | Swap point inside `app/chatkit/server.py::respond()` at the `Runner.run_streamed(...)` call site |
| Demo conversation seeder | API / Backend (seed CLI) | — | `app/seed/conversations.py` invoked via `python -m app.seed.run conversations` |
| Faker `uk_UA` data generation | API / Backend (seed CLI) | — | Same pattern as `services/crm/app/seed/` already shipped Phase 2 |
| Polyfactory test/seed factories | API / Backend (test + seed) | — | Pydantic-aware; mirrors `services/crm/` precedent (polyfactory in dev there) |
| pytest-recording cassettes | Test layer | — | Surgical L2; pytest fixture-config drives the 3 cassettes |
| Playwright E2E orchestration | Test layer (cross-tier) | — | New `e2e/` folder; drives both FE through real backend in compose |
| `make test` aggregation | Project automation (Makefile) | — | Existing target shape: `test: test-backend test-crm test-user-frontend test-admin-frontend` + add integration + e2e |
| Pre-chat skeleton + panel-init wait | Browser / Client (user FE) | — | POL-03; existing `App.tsx` + `PreChatNameScreen.tsx` + `Home.tsx` need skeleton wrappers |
| FORK_CHECKLIST + DEMO.md + DOCKER-TROUBLESHOOTING + DEMO-DEVIATIONS | Repo (docs) | — | Pure markdown; consumed by fork operators + sales engineers |

## Standard Stack

### Core (already in pyproject.toml; verify versions)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `prometheus-fastapi-instrumentator` | 7.1.0 | Stock HTTP collectors + `/metrics` endpoint | Already in backend pyproject; CRM needs it added. Latest verified version 7.1.0 [CITED: https://pypi.org/project/prometheus-fastapi-instrumentator/] |
| `prometheus-client` | 0.21+ | Custom collectors (9 already live in backend) | Already in backend pyproject. Stays as-is. |
| `pytest` | 8.x | Backend test runner | Already in backend dev extras |
| `pytest-asyncio` | 1.3+ | Async test fixtures | Already in backend dev extras |
| `httpx-ws` | 0.9.0 | WS testing (Phase 6) | Already in backend dev extras; reused by integration layer if needed |

### Supporting (Phase 8 adds)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `polyfactory` | >=2.22,<4 | Pydantic-aware test data factories | Add to backend dev extras; CRM already has it. Used in `app/seed/conversations.py` for user names + product picks. [VERIFIED: services/crm/pyproject.toml] |
| `faker` | >=40,<41 | Locale-aware name/email/address generation (`uk_UA`) | Add to backend dev extras (NOT runtime — only seed CLI runs faker; production never needs it). CRM already pinned `faker>=40,<41` in runtime — but reasoning: CRM seed runs against the production image which is built with `uv sync --no-dev`; backend seed runs the same way. Recommendation: put faker in backend runtime to match CRM precedent. [VERIFIED: services/crm/pyproject.toml] |
| `pytest-recording` | >=0.13 | VCR.py-powered pytest plugin for cassettes | Add to backend dev extras. Latest stable. [CITED: https://github.com/kiwicom/pytest-recording] |
| `vcrpy` | >=7,<8 | Underlying HTTP recording library | Pulled in as transitive by pytest-recording. Explicit pin avoids surprises. [CITED: https://vcrpy.readthedocs.io/en/latest/advanced.html] |
| `pytest-playwright` | 0.7.2 | Playwright + pytest glue | Add to backend dev extras OR new `e2e/pyproject.toml` (recommendation: own toml in `e2e/` so backend test runs don't drag in Chromium dep). [VERIFIED: .planning/research/STACK.md L139] |
| `playwright` | 1.59.0 | Browser automation | Locked by kickoff. In `e2e/pyproject.toml`. [VERIFIED: .planning/research/STACK.md L140] |
| `prometheus/prometheus` | latest LTS or `v3.x` | Prometheus server | Docker image; pin in compose. Verify current Prometheus tag. |
| `grafana/grafana-oss` | `11.x` or current LTS | Grafana server | Docker image; pin in compose. |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| polyfactory | factory-boy | factory-boy lacks Pydantic-native support; STACK.md explicitly bans it ("you re-declare every field"). polyfactory is the chosen idiom. |
| pytest-recording / vcrpy | pytest-vcr (older) | pytest-vcr does NOT redact `Authorization` headers by default; pytest-recording's fixture-based `vcr_config` is the modern pattern (Pitfall #19). |
| testcontainers-python | docker-compose-spun-up Postgres+CRM | **Recommendation: docker-compose.** Phase 6 established `make test-backend` execs INTO the existing backend container against the existing docker-compose Postgres. Adding testcontainers would introduce a second Postgres lifecycle (one Compose, one test-managed) — wasted complexity for a single-developer scaffold. See §Integration Layer. |
| Compose `profiles:` keyword | Two-file pattern (`docker-compose.yml` + `docker-compose.override.yml`) | D-05 LOCKED in Phase 1; not revisiting. |
| Synthetic Prometheus pre-pop at seed | Live data fills histo within ~60s | Pitfall #18 mentions pre-pop as an option; CONTEXT.md D-02 explicitly defers it. Real activity is sufficient. |

**Installation (Phase 8 adds):**

```toml
# services/backend/pyproject.toml — runtime deps (faker per CRM precedent)
[project]
dependencies = [
  # ... existing ...
  "faker>=40,<41",   # uk_UA names for app/seed/conversations.py
]

[project.optional-dependencies]
dev = [
  # ... existing ...
  "polyfactory>=2.22,<4",
  "pytest-recording>=0.13",
  "vcrpy>=7,<8",
]

# services/crm/pyproject.toml — add Instrumentator (already in backend)
[project]
dependencies = [
  # ... existing ...
  "prometheus-fastapi-instrumentator>=7.1,<8",
]

# e2e/pyproject.toml (NEW)
[project]
name = "agentkit-e2e"
requires-python = ">=3.13,<3.14"
dependencies = [
  "pytest>=8",
  "pytest-asyncio>=1.3",
  "pytest-playwright==0.7.2",
  "playwright==1.59.0",
]
```

**Version verification (pre-write):**
```bash
# Verify before committing pyproject.toml edits:
pip index versions polyfactory
pip index versions pytest-recording
pip index versions vcrpy
pip index versions faker
pip index versions prometheus-fastapi-instrumentator
# Web docker hub:
docker pull prom/prometheus:latest
docker pull grafana/grafana-oss:latest
```

## Architecture Patterns

### System Architecture Diagram

```
                              ┌─────────────────────┐
                              │   make demo (host)  │
                              │  docker compose -f  │
                              │  docker-compose.yml │
                              │       up -d         │
                              └──────────┬──────────┘
                                         │
                  ┌──────────────────────┼──────────────────────┐
                  │                      │                      │
        ┌─────────▼────────┐  ┌──────────▼─────────┐  ┌─────────▼────────┐
        │   user-frontend  │  │   admin-frontend   │  │     Grafana      │
        │   (nginx:5173)   │  │    (nginx:5174)    │  │     (:3000)      │
        └─────────┬────────┘  └──────────┬─────────┘  └─────────┬────────┘
                  │                      │                      │
                  │ POST /api/chatkit    │ REST + WS            │ provisioned via
                  │                      │                      │ infra/grafana/
                  └──────────┬───────────┘                      │ datasources +
                             │                                  │ dashboards
                  ┌──────────▼─────────┐                        │
                  │      backend       │                        │
                  │   (uvicorn:8000)   │◄───────── /metrics ────┤
                  │  ChatKit + Agents  │                        │
                  │   PersistRunHooks  │                        │
                  │  ConversationBus   │            ┌───────────▼─────────┐
                  └──────────┬─────────┘            │    Prometheus       │
                             │                      │      (:9090)        │
                             │ httpx                │  scrapes every 15s  │
                             │                      └─────────┬───────────┘
                  ┌──────────▼─────────┐                      │
                  │       crm          │◄────── /metrics ─────┘
                  │   (uvicorn:8001)   │
                  │  Instrumentator    │
                  └──────────┬─────────┘
                             │
                  ┌──────────▼─────────┐
                  │    postgres        │
                  │   schema:public    │  ◄── source of truth for
                  │   schema:agentkit  │      Postgres-backed Grafana panels
                  │   _crm             │      (Volume, Tool-usage, Duration)
                  └────────────────────┘

Cold-start data flow:
  T=0s:    docker compose up -d builds all images, starts containers
  T=15s:   Postgres healthy; migrations + seed run (make migrate + make seed)
  T=20s:   conversations.py seeder runs through `MOCK_LLM=1` agent pipeline
           → 50+ conversations + turns + tool_calls in Postgres
  T=22s:   Backend + CRM serving /metrics; Prometheus scrapes both
  T=25s:   Grafana provisions Prometheus datasource + dashboard JSON from
           infra/grafana/provisioning/ at startup
  T=28s:   Postgres-backed panels show seed data; ops-row panels show
           noValue messages (real traffic begins to populate within ~60s)
  T=30s:   SC#1 envelope closes — populated admin panel + working user chat
           + Grafana dashboard with meaningful (not 'No data') panels.
```

### Recommended Project Structure (additions)

```
infra/
├── prometheus/                          # NEW
│   └── prometheus.yml                   # scrape config: backend:8000/metrics, crm:8000/metrics
└── grafana/                             # NEW
    ├── provisioning/
    │   ├── datasources/
    │   │   └── datasource.yml           # Prometheus + (optional) Postgres datasources
    │   └── dashboards/
    │       └── dashboard.yml            # Dashboard provider (foldersFromFilesStructure: false)
    └── dashboards/
        └── agentkit-overview.json       # ~9-11 panel dashboard JSON

services/
├── backend/
│   ├── app/
│   │   ├── chatkit/
│   │   │   └── server.py                # MOCK_LLM=1 swap point at L479 Runner.run_streamed
│   │   ├── mock_llm/                    # NEW
│   │   │   ├── __init__.py
│   │   │   ├── streamer.py              # deterministic-pacing Runner.run_streamed replacement
│   │   │   └── scenarios.py             # named scripted scenarios for seed (search_product, place_order, etc.)
│   │   └── seed/
│   │       └── conversations.py         # NEW — POL-01/02 seeder
│   └── tests/
│       ├── cassettes/                   # NEW (.gitignored .yaml not committed; redaction config IS committed)
│       │   ├── conftest.py              # vcr_config fixture (Authorization redaction)
│       │   ├── test_runner_run_streamed_shape.py
│       │   ├── test_models_discovery.py
│       │   └── test_chatkit_attachment_create.py
│       └── conftest.py                  # extended for cassette fixtures

e2e/                                     # NEW (separate pyproject)
├── pyproject.toml                       # pytest-playwright + playwright
├── conftest.py                          # base_url fixture (http://localhost:5173, http://localhost:5174)
├── test_happy_path.py                   # name → ask order → AI tool call → admin sees conversation
├── test_deviation_empty_conv_list.py    # Pitfall #16 deviation #1
└── test_deviation_crm_down.py           # Pitfall #16 deviation #2

docs/
├── DEMO.md                              # NEW — 3-5 minute walkthrough
├── DOCKER-TROUBLESHOOTING.md            # NEW — both papercuts + workarounds
├── DEMO-DEVIATIONS.md                   # NEW — manual deviation-test checklist
└── testing/
    └── llm-mocking.md                   # EXPAND — Phase 1 stub → canonical layered-strategy doc

FORK_CHECKLIST.md                        # EDIT — replace 4 Phase-8 TODOs + Grafana ops callout
.env.example                             # EDIT — add PROMETHEUS_RETENTION (optional); MOCK_LLM already declared
Makefile                                 # EDIT — fill make test-integration, make e2e; add make grafana, make sync-deps
docker-compose.yml                       # EDIT — add prometheus + grafana services on `app` + `data` networks
docker-compose.override.yml              # EDIT — add ./services/{backend,crm}/alembic:/app/alembic bind-mounts
```

### Pattern 1: Grafana JSON-as-code Provisioning

**What:** Dashboards live as `.json` files in `infra/grafana/dashboards/`; provisioning YAML in `infra/grafana/provisioning/dashboards/dashboard.yml` instructs Grafana to scan that directory at startup. Datasources similarly in `infra/grafana/provisioning/datasources/datasource.yml`.

**When to use:** Always for committed dashboards. UI-driven edits break version-controlled state.

**Avoid `allowUiUpdates: true`:** Grafana will overwrite the file on UI saves. Set `allowUiUpdates: false` and `editable: false` so the dashboard renders as read-only — operators can fork the dashboard if they want to experiment, but the committed JSON stays canonical.

**Example datasource.yml:**

```yaml
# infra/grafana/provisioning/datasources/datasource.yml
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
  # Optional — if Postgres-backed panels need direct SQL (not via Prometheus):
  - name: Postgres
    type: postgres
    access: proxy
    url: postgres:5432
    database: agentkit
    user: ${POSTGRES_USER}
    secureJsonData:
      password: ${POSTGRES_PASSWORD}
    jsonData:
      sslmode: disable
      postgresVersion: 1700
    editable: false
```

**Example dashboard.yml:**

```yaml
# infra/grafana/provisioning/dashboards/dashboard.yml
apiVersion: 1
providers:
  - name: agentkit-default
    orgId: 1
    folder: ''
    type: file
    disableDeletion: true
    allowUiUpdates: false
    editable: false
    updateIntervalSeconds: 30
    options:
      path: /etc/grafana/dashboards
      foldersFromFilesStructure: false
```

**Example compose service:**

```yaml
grafana:
  image: grafana/grafana-oss:11.4.0
  environment:
    GF_SECURITY_ADMIN_USER: admin
    GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD}
    GF_USERS_ALLOW_SIGN_UP: 'false'
    GF_AUTH_ANONYMOUS_ENABLED: 'false'
    GF_INSTALL_PLUGINS: ''                  # none — keep image small
  volumes:
    - ./infra/grafana/provisioning:/etc/grafana/provisioning:ro
    - ./infra/grafana/dashboards:/etc/grafana/dashboards:ro
    - grafana_data:/var/lib/grafana
  depends_on:
    prometheus: { condition: service_started }
  ports:
    - "3000:3000"
  networks: [app, data]
```

**Source:** [Grafana provisioning docs](https://grafana.com/docs/grafana/latest/administration/provisioning/) [CITED]

### Pattern 2: Prometheus scrape config

**Example prometheus.yml:**

```yaml
# infra/prometheus/prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: backend
    metrics_path: /metrics
    static_configs:
      - targets: ['backend:8000']
        labels:
          service: backend

  - job_name: crm
    metrics_path: /metrics
    static_configs:
      - targets: ['crm:8000']
        labels:
          service: crm
```

**Compose service:**

```yaml
prometheus:
  image: prom/prometheus:v3.0.1
  command:
    - '--config.file=/etc/prometheus/prometheus.yml'
    - '--storage.tsdb.retention.time=7d'      # 7d default matches dashboard time range (D-02)
    - '--web.enable-lifecycle'
  volumes:
    - ./infra/prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
    - prometheus_data:/prometheus
  ports:
    - "9090:9090"
  networks: [app, data]
```

### Pattern 3: CRM `/metrics` mount

**One-line addition to `services/crm/app/main.py`** — after `app = FastAPI(...)`:

```python
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="AgentKit CRM", lifespan=lifespan)

# TOOL-01 — stock HTTP collectors (request count, duration, in-progress).
# Custom CRM collectors out of scope (CONTEXT.md "Claude's Discretion" §"CRM /metrics").
Instrumentator().instrument(app).expose(app, include_in_schema=False)
```

Mirrors the backend's `register_metrics(app)` pattern in `services/backend/app/main.py:198`. Order: BEFORE CORS middleware (Phase 4 D-19 plan 04-09 established `register_metrics` is called BEFORE the CORS middleware so `/metrics` doesn't go through CORS preflight).

**Source:** [prometheus-fastapi-instrumentator README](https://github.com/trallnag/prometheus-fastapi-instrumentator) [CITED]

### Pattern 4: `MOCK_LLM=1` env-mode swap (CRITICAL DESIGN)

**Goal:** A single env-var-toggled mode that:
1. Replaces `Runner.run_streamed(...)` at the call site (only one in production: `services/backend/app/chatkit/server.py:479`) with a deterministic-pacing fake.
2. Produces the same return shape (`RunResultStreaming` with `.stream_events()` async iterator) so `stream_agent_response(agent_context, result)` works unchanged.
3. Honors `hooks=PersistRunHooks(context)` so the persistence + ConversationBus pipeline runs end-to-end (this is what makes the mode dual-purpose for Playwright AND seeder).

**File placement:**
- `services/backend/app/mock_llm/streamer.py` — the fake.
- `services/backend/app/mock_llm/scenarios.py` — named scenarios (e.g., `scenario_order_status`, `scenario_search_product`, `scenario_cancel_nonexistent`) consumed by `conversations.py`.
- Swap point: a single import-guarded conditional in `app/chatkit/server.py::respond()` at line 479:

```python
# services/backend/app/chatkit/server.py L470-ish
from app.settings import settings

# ...

if settings.mock_llm:
    from app.mock_llm.streamer import mock_run_streamed
    result = mock_run_streamed(
        triage_agent,
        input_items,
        context=agent_context,
        run_config=run_config,
        hooks=hooks,
        max_turns=MAX_TURNS_PER_RUN,
        scenario=context.mock_scenario,   # optional — set by seeder; None for Playwright defaults
    )
else:
    result = Runner.run_streamed(
        triage_agent,
        input_items,
        context=agent_context,
        run_config=run_config,
        hooks=hooks,
        max_turns=MAX_TURNS_PER_RUN,
    )
```

**Settings change:**

```python
# services/backend/app/settings.py — add to class Settings:
mock_llm: bool = False   # MOCK_LLM=1 enables deterministic-pacing fake (TEST-04, POL-01)
```

(`.env.example` already declares `MOCK_LLM=0` per Phase 5 forward-declaration.)

**Deterministic-pacing strategy:**

The fake must emit the same `RawResponsesStreamEvent` / `ResponseOutputItemDoneEvent` / `RunItemStreamEvent` sequence that real Agents SDK does so `chatkit.agents.stream_agent_response` builds the same `ThreadStreamEvent` sequence downstream.

Key insight from Phase 4 plan 04-09: at the SDK level, `stream_agent_response` consumes `RawResponsesStreamEvent` wrapping `ResponseOutputItemDoneEvent` → calls `Store.add_thread_item` per finalized item. So the fake needs to yield those low-level events with `asyncio.sleep(0.05)` between deltas.

**Pseudocode for `mock_run_streamed`:**

```python
# services/backend/app/mock_llm/streamer.py
"""MOCK_LLM=1 — deterministic-pacing Runner.run_streamed fake.

Dual-purpose:
1. Playwright streaming tests (TEST-04) — fixed delta intervals make the
   "Sending..." indicator transition deterministic. Test asserts on the
   completion-signal data attribute the FE sets when complete=true.
2. Demo conversation seed (POL-01) — runs through the full PersistRunHooks
   + ConversationBus pipeline so seeded conversations have realistic
   turn shapes (turns, tool_calls, run_items rows populated).

DO NOT wrap Agents SDK. This module emits the same RawResponsesStreamEvent
shape the real Runner emits; it does NOT abstract over Runner. The swap
is a single conditional at the call site (chatkit/server.py L479) and a
single import. Forks turning MOCK_LLM=0 (the default) get production
behaviour with zero code change.
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from agents import RunHooks, RunConfig
from openai.types.responses import (
    RawResponsesStreamEvent,
    ResponseCompletedEvent,
    ResponseOutputItemDoneEvent,
)

DELTA_INTERVAL_S = 0.05   # 50ms between deltas — deterministic + visible to Playwright auto-wait

@dataclass(frozen=True, slots=True)
class MockScenario:
    """A scripted conversation scenario for seed + Playwright.

    Each scenario yields:
    - User message text (already in input_items)
    - 0 or more tool calls (deterministic — name + args + result)
    - Final assistant text (deltas at DELTA_INTERVAL_S)

    Scenarios live in app/mock_llm/scenarios.py keyed by name. Seeder picks
    by deterministic-rng index (faker.seed = conversation_id_hash).
    """
    name: str
    user_text: str
    tool_calls: tuple[tuple[str, dict[str, Any], dict[str, Any]], ...]
    assistant_text: str
    duration_jitter_ms: int = 0   # Add +N ms to total run to surface in latency histogram

class MockRunResultStreaming:
    """Stand-in for agents.run.RunResultStreaming. Implements only the surface
    chatkit.agents.stream_agent_response touches: .stream_events() async iter +
    .new_items list at end-of-run."""

    def __init__(self, scenario: MockScenario, hooks: RunHooks, agent_context):
        self._scenario = scenario
        self._hooks = hooks
        self._agent_context = agent_context
        self.new_items: list = []  # Phase 7.4 D-01 — read by respond() at end

    async def stream_events(self) -> AsyncIterator[RawResponsesStreamEvent]:
        # 1. Fire on_agent_start hook (PersistRunHooks opens a Turn row).
        await self._hooks.on_agent_start(self._agent_context, agent=None)

        # 2. Tool calls (if any) — each fires on_tool_start + on_tool_end.
        for tool_name, tool_args, tool_result in self._scenario.tool_calls:
            await self._hooks.on_tool_start(...)
            await asyncio.sleep(DELTA_INTERVAL_S * 4)  # 200ms — tool call latency in TOOL_BUCKETS
            await self._hooks.on_tool_end(...)
            # Emit RawResponsesStreamEvent for the function_call + function_call_output
            yield self._build_raw_event_for_tool(tool_name, tool_args, tool_result)

        # 3. Assistant text deltas — char-by-char or word-by-word.
        for delta in self._scenario.assistant_text.split():
            yield self._build_raw_event_for_delta(delta + " ")
            await asyncio.sleep(DELTA_INTERVAL_S)

        # 4. Final ResponseCompletedEvent + on_agent_end hook (closes Turn row).
        yield ResponseCompletedEvent(...)
        await self._hooks.on_agent_end(self._agent_context, agent=None, output=self._scenario.assistant_text)


def mock_run_streamed(
    agent,
    input_items,
    *,
    context,
    run_config: RunConfig,
    hooks: RunHooks,
    max_turns: int,
    scenario: MockScenario | None = None,
) -> MockRunResultStreaming:
    """Drop-in replacement for Runner.run_streamed.

    If scenario is None: pick a deterministic default based on user_message text
    (e.g., contains "order" → scenario_order_status; contains "повернення" →
    scenario_return). Used by Playwright (no scenario passed; defaults inferred).

    If scenario is passed: seeder controls exact shape. Lets POL-01 seeder mint
    50+ varied conversations from a curated scenarios.py library.
    """
    if scenario is None:
        scenario = _infer_scenario(input_items)
    return MockRunResultStreaming(scenario, hooks, context)
```

**Why this design:**

- **No wrapper.** `mock_run_streamed` is a function returning an object with `.stream_events()` — same shape as `RunResultStreaming.stream_events()`. The call site in `respond()` is unchanged except for the `if settings.mock_llm:` branch. CLAUDE.md's "Don't wrap ChatKit / Agents SDK primitives" stays intact.
- **PersistRunHooks runs end-to-end.** Hooks are passed in; the fake fires the same `on_agent_start` / `on_tool_start` / `on_tool_end` / `on_agent_end` callbacks. This is what makes the seeder produce realistic `turns` + `tool_calls` + `run_items` rows — the same rows that production conversations produce.
- **ConversationBus runs end-to-end.** PersistRunHooks publishes events to the bus on each callback. Seeded conversations therefore exercise the admin WS path identically to live ones (zero seed-vs-live drift).
- **Per-scenario duration jitter** — `scenario.duration_jitter_ms` adds variance so the seed produces Pitfall #17's "small jitter on each conversation plus a deliberate slow outlier."

**Source:** Pattern derived from `services/backend/app/chatkit/server.py:479` (Phase 7.4 `Runner.run_streamed` call site) [VERIFIED: codebase grep] and Phase 4 plan 04-09 ContextNote (RawResponsesStreamEvent → stream_agent_response → Store.add_thread_item). [VERIFIED: STATE.md]

### Pattern 5: pytest-recording cassettes — surgical scope

**Three cassettes ONLY:**

1. **`test_runner_run_streamed_shape.py`** — records one real `Runner.run_streamed` call against `gpt-5.4-mini` to assert the SDK's `RawResponsesStreamEvent` shape hasn't changed post-mono-agent. Schema-drift sentinel.
2. **`test_models_discovery.py`** — records one real GET `https://api.openai.com/v1/models` call to assert the response shape feeding `app.state.available_models` hasn't changed.
3. **`test_chatkit_attachment_create.py`** — records one real ChatKit attachment-create flow to assert the multipart upload + response shape hasn't changed.

**vcr_config fixture (committed; redacts Authorization BEFORE first record):**

```python
# services/backend/tests/cassettes/conftest.py
"""VCR config for the surgical cassette layer (Pitfall #19 + TEST-05).

CRITICAL: filter_headers redacts the Authorization header BEFORE the cassette
is written to disk. NEVER record a real OpenAI call without this fixture
active — a leaked API key in a cassette is a catastrophe.

The pre-commit gitleaks hook is the second line of defence; this fixture is
the first.
"""
from __future__ import annotations

import pytest


@pytest.fixture(scope="session")
def vcr_config():
    return {
        "filter_headers": [
            ("authorization", "REDACTED"),
            ("openai-organization", "REDACTED"),
            ("x-api-key", "REDACTED"),
            "cookie",
            "set-cookie",
        ],
        "filter_query_parameters": [
            ("api_key", "REDACTED"),
        ],
        # Only re-record on intentional model upgrade. Default: replay existing.
        "record_mode": "once",
        # Match on method + URL only — body might contain timestamps.
        "match_on": ["method", "scheme", "host", "port", "path", "query"],
    }


@pytest.fixture(autouse=True, scope="module")
def _enforce_redaction_on_commit(vcr_config):
    """Sanity check: assert vcr_config has filter_headers set with authorization.
    A future contributor removing the filter accidentally would trigger this."""
    headers = vcr_config.get("filter_headers", [])
    assert any(
        (isinstance(h, tuple) and h[0] == "authorization") or h == "authorization"
        for h in headers
    ), "vcr_config must redact 'authorization' header before commit"
```

**Test shape:**

```python
# services/backend/tests/cassettes/test_runner_run_streamed_shape.py
import pytest

@pytest.mark.vcr
@pytest.mark.asyncio
async def test_runner_run_streamed_shape_unchanged(monkeypatch):
    """Schema-drift sentinel for the mono-agent Runner.run_streamed return shape.

    Re-record (delete cassette + set OPENAI_API_KEY + run pytest) on intentional
    model upgrade. Default (no env, cassette present) replays the recorded shape.
    """
    monkeypatch.setenv("MOCK_LLM", "0")    # ensure real path
    # ... drive a real Runner.run_streamed; assert event sequence shape ...
```

**Source:** [Simon Willison's pytest-recording TIL](https://til.simonwillison.net/pytest/pytest-recording-vcr) [CITED] + [vcrpy advanced features](https://vcrpy.readthedocs.io/en/latest/advanced.html) [CITED] + Pitfall #19 mitigation.

### Pattern 6: Playwright completion-signal pattern

**The signal:** ChatKit sets `data-status="complete"` (or equivalent) on the message DOM element when `ThreadItemDoneEvent` fires. Playwright asserts on that attribute appearing — auto-wait handles the polling.

**Verification needed:** The exact `data-*` attribute or class name ChatKit-React 1.5 sets on the completed message. The planner should grep the user-frontend bundle / inspect a rendered message during a real run BEFORE writing the Playwright assertion. Three candidates to check (rank-ordered by likelihood):
1. The `<ChatKitPanel>`'s message renderer sets `data-status="complete"` or `data-streaming="false"` on the message wrapper.
2. The "Sending..." indicator (which has its own DOM presence during streaming) is REMOVED at completion → assert on `expect(page.getByText(/sending/i)).toHaveCount(0)`.
3. Network layer: `page.waitForResponse(resp => resp.url().includes('/api/chatkit') && resp.headers()['content-type']?.includes('event-stream'))` — wait for the SSE response to end. Less reliable; UI signal preferred.

**Recommended test shape (Pitfall #20 compliant):**

```python
# e2e/test_happy_path.py
async def test_user_asks_order_and_admin_sees_conversation(page, context):
    # 1. User FE — pre-chat name screen
    await page.goto("http://localhost:5173")
    await page.locator('[data-testid="prechat-name-input"]').fill("Оксана")
    await page.locator('[data-testid="prechat-submit"]').click()

    # 2. Wait for ChatKit panel to mount (skeleton → ChatKit DOM).
    await expect(page.locator('[data-testid="chatkit-panel-ready"]')).toBeVisible()

    # 3. Type a message; submit.
    await page.locator('[data-testid="chatkit-input"]').fill("Де мій останній заказ?")
    await page.keyboard.press("Enter")

    # 4. Completion-signal assertion (Pitfall #20).
    # Wait for the assistant message wrapper to have status=complete.
    # MOCK_LLM=1 backend emits the final ResponseCompletedEvent deterministically
    # ~500ms after submit (5 word deltas × 50ms + 200ms tool call).
    assistant_msg = page.locator('[data-role="assistant"]').last
    await expect(assistant_msg).toHaveAttribute("data-status", "complete", timeout=10_000)
    # NO page.waitForTimeout. NO partial-text assertion.

    # 5. Admin FE — second browser context, login, see the conversation.
    admin_page = await context.new_page()
    await admin_page.goto("http://localhost:5174")
    # ... admin login flow ...
    await admin_page.locator('[data-testid="conv-row-Оксана"]').click()
    await expect(admin_page.locator('[data-testid="turn-detail-tool-call"]')).toBeVisible()
```

**Source:** [Playwright web-first assertions](https://playwright.dev/docs/test-assertions) [CITED] + Pitfall #20 mitigation.

### Anti-Patterns to Avoid

- **Wrapping `Runner.run_streamed` in a class.** CLAUDE.md forbids wrapping Agents SDK primitives. The `MOCK_LLM=1` swap is a single conditional at the call site — not a `class MockRunner: ...`.
- **UI-edit-and-export Grafana dashboards.** Per Pitfall #18 and CONTEXT.md D-02, dashboards MUST be committed as JSON, never UI-edited. Set `allowUiUpdates: false` + `editable: false`.
- **Recording cassettes without verifying the redaction fixture is active.** Pitfall #19 catastrophic failure. The `_enforce_redaction_on_commit` autouse fixture is the safety belt.
- **`page.waitForTimeout(N)` in Playwright tests.** Pitfall #20. Use completion-signal assertions or `expect(...).toHaveAttribute()` with default polling.
- **`testcontainers-python` for integration tests.** Adds a parallel Postgres lifecycle. The existing docker-compose Postgres is already running — exec into it.
- **Compose `profiles:` migration.** D-05 LOCKED Phase 1 on two-file pattern.
- **Multiple workers in demo profile.** BEND-07 invariant. ConversationBus is single-worker.
- **Mock-everything `conftest.py`.** Pitfall #19 — layered, not blanket. Existing Phase 5 unit tests mock at `openai.AsyncOpenAI`; keep that surface.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| HTTP scrape collection | Custom Prometheus client + endpoint exposition | `prometheus-fastapi-instrumentator` 7.1 | Backend already uses it; CRM adds it. Stock HTTP metrics (request count, duration, in-progress) cover TOOL-03 ops-row needs without custom collectors. [CITED: https://pypi.org/project/prometheus-fastapi-instrumentator/] |
| Pydantic-aware test factories | Custom `make_fake_*` functions | `polyfactory` 2.22 | One-decorator-per-Pydantic-model; STACK.md explicitly bans factory-boy. CRM already uses it. |
| Locale-aware fake data | Custom Ukrainian name lists | `faker` with `Faker('uk_UA')` | Ships uk_UA locale; CRM already uses it. Names + addresses for free. |
| HTTP cassette recording | Custom `_record_or_replay` wrappers | `pytest-recording` + `vcrpy` | `filter_headers` for Authorization redaction is built-in; pytest-vcr (older) does NOT redact by default. Pitfall #19 catastrophe avoidance. |
| Browser automation | Selenium-WebDriver / Puppeteer | `playwright` 1.59 + `pytest-playwright` 0.7.2 | Locked by kickoff. Auto-wait + web-first assertions handle streaming UX better than Selenium. |
| Grafana dashboard config | Inline JSON in compose env | `infra/grafana/provisioning/` YAML + JSON | Standard Grafana provisioning shape; documented + supported. [CITED: https://grafana.com/docs/grafana/latest/administration/provisioning/] |
| Integration test Postgres lifecycle | testcontainers-python | docker-compose-spun-up Postgres (already running) | Phase 6 established `make test-backend` execs INTO the existing container. Adding testcontainers = duplicate Postgres lifecycle. |
| ChatKit completion detection | Custom event-bus subscription | DOM attribute or `data-testid` from FE side | Pitfall #20 — auto-wait on DOM attribute presence is Playwright-idiomatic. |
| Deterministic streaming for tests | `time.sleep` in real Agents SDK | `MOCK_LLM=1` env-mode swap | Real OpenAI streaming is non-deterministic by design. Mock-streamed deltas at fixed intervals are the only way to make Playwright pass reliably. |
| Conversation seed data | `for i in range(50): conn.execute("INSERT ...")` | Run `MOCK_LLM=1` agent pipeline through `app/seed/conversations.py` | Pitfall #17 — fake-looking seed. Running through agent exercises persistence + ConversationBus end-to-end; gives realistic tool_calls + run_items for free. |

**Key insight:** Phase 8 is "wire well-known parts together" not "invent new infrastructure." Every workstream has a textbook idiom (Grafana provisioning, Instrumentator, polyfactory + faker, pytest-recording, pytest-playwright). The custom design surface area is small: `MOCK_LLM=1` streamer + scenarios + the conversation seeder's idempotency strategy. Everything else is glue.

## Runtime State Inventory

**Phase 8 is greenfield additions (no rename/refactor).** This section is included for completeness but most categories don't apply.

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | Seeded conversations (POL-01) write to `conversations`, `turns`, `tool_calls`, `run_items`, `chatkit_threads`, `chatkit_items` in Postgres. Idempotency strategy: deterministic UUID5 keys per `(SINGLE_TENANT_ORG_ID, "demo-conv", seed_index)` so re-runs upsert by id. | Implement upsert in `app/seed/conversations.py` mirroring `app/seed/admin.py` idempotency pattern. |
| Live service config | Grafana dashboard provisioned from `infra/grafana/dashboards/agentkit-overview.json` at startup. If an operator UI-edits, set `allowUiUpdates: false` so changes don't persist to the file (file stays canonical). | None — dashboard is read-only per provisioning config. Operators can fork the dashboard inside Grafana UI but the JSON-as-code stays the source of truth. |
| OS-registered state | None — Phase 8 doesn't register anything with the OS. | None. |
| Secrets / env vars | `GRAFANA_ADMIN_PASSWORD` already declared (Phase 1 .env.example L68-71). `MOCK_LLM` already declared. Possibly add `PROMETHEUS_RETENTION` to `.env.example` if we want to surface the retention config there (recommended: hardcode `7d` in compose since dashboard time range is 7d). | Verify .env.example has both vars; add `PROMETHEUS_RETENTION=7d` optional. |
| Build artifacts | New `e2e/pyproject.toml` introduces a second Python lockfile. Make sure `make test` runs through `cd e2e && uv run pytest` or equivalent. | Sequence: planner adds `e2e/uv.lock` to git in the same plan that adds `e2e/pyproject.toml`. |

## Common Pitfalls

### Pitfall 1: Recording a cassette without the redaction fixture active

**What goes wrong:** A first-time pytest-recording user runs `OPENAI_API_KEY=sk-... pytest tests/cassettes/test_models_discovery.py` to seed a cassette. If the `vcr_config` fixture isn't loaded at module scope, the cassette captures `Authorization: Bearer sk-...` and commits it.

**Why it happens:** pytest-vcr's default (no redaction) is the dangerous one. pytest-recording fixes this via the `vcr_config` fixture — but only if the fixture is in `conftest.py` adjacent to the cassette tests.

**How to avoid:**
- Place `vcr_config` in `services/backend/tests/cassettes/conftest.py` (NOT at test-module level — too easy to miss).
- Add the `_enforce_redaction_on_commit` autouse fixture above that asserts `vcr_config["filter_headers"]` includes `authorization`. This makes accidentally removing it a test failure.
- The gitleaks pre-commit hook (FOUND-05) is the second line of defence — any `sk-...` token in a committed file fails the commit.

**Warning signs:** A cassette YAML file viewable in editor; grep `Authorization:` in `tests/cassettes/` returns any non-`REDACTED` value.

### Pitfall 2: Grafana panels show "No data" on cold-start despite the seed

**What goes wrong:** Seed runs at T=20s; Grafana provisions at T=25s; Postgres-backed panels (Volume, Tool-usage) show data immediately. BUT Prometheus-backed panels (HTTP request rate, p95 latency by route, 4xx/5xx) show "No data" because Prometheus hasn't seen 15s of scrapes yet.

**Why it happens:** Per Pitfall #18, Grafana cold-start vs. seed-data alignment is the canonical demo-day disaster.

**How to avoid:**
- D-02 mitigation: per-panel `noValue` payload + custom empty-state message ("Backend metrics warm up within ~60s of activity").
- Default dashboard time range = Last 7d (D-02). Seed window = 30d. So Postgres-backed panels see seed data on first frame.
- For the Prometheus panels: accept the ~60s warmup. Demo script's Scene 1 (~30s user chat) generates real traffic; by Scene 4 (Grafana tab) the ops panels are populated.
- DO NOT pre-populate Prometheus via synthetic samples — CONTEXT.md defers it; not worth seed-script complexity.

**Warning signs:** Default time range is "Last 1 hour" (mismatch with 30d seed window). Panels lack `noValue` config (raw "No data" text).

### Pitfall 3: `MOCK_LLM=1` mode bypasses PersistRunHooks → empty `turns` table after seed

**What goes wrong:** A naive `mock_run_streamed` implementation returns a result object whose `.stream_events()` yields events without calling `hooks.on_agent_start` / `on_tool_start` / `on_tool_end` / `on_agent_end`. Result: turns + tool_calls rows never get inserted; seed completes "successfully" but admin sees empty conversations.

**Why it happens:** PersistRunHooks is the only seam writing those tables. The real `Runner.run_streamed` calls the hooks internally; a fake that forgets to do so silently breaks persistence.

**How to avoid:**
- The fake's `stream_events()` async generator MUST invoke each hook callback at the right moment.
- Integration test: assert that after `make seed`, `SELECT count(*) FROM turns` is `>= 50` (one per conversation minimum).
- Plan verification step: a unit test for `mock_run_streamed` asserts each hook was called with right args.

**Warning signs:** Admin Conversations table shows rows but Conversation Detail is empty. `SELECT count(*) FROM turns` is 0.

### Pitfall 4: macOS overlay-fs `pyproject.toml` inode race re-bites Phase 8 work

**What goes wrong:** Plan that edits `services/backend/pyproject.toml` (to add `polyfactory`, `pytest-recording`, `faker`) and immediately runs `uv sync --extra dev` inside the container hits the same pyproject TOML parse error documented in Phase 4 plan 04-06 and Phase 6 plan 06-01.

**Why it happens:** Docker Desktop overlay-fs on macOS sometimes doesn't propagate inode changes when the host file is rewritten in-place. Container sees a stale or truncated view of pyproject.toml.

**How to avoid:**
- Either run `docker compose restart backend` BEFORE `uv sync --extra dev` in any plan that edits pyproject.toml.
- Or implement D-04 papercut #2 (`make sync-deps` wrapper) FIRST and use it in subsequent plans.
- Plan ordering recommendation: the DEPL-04 plan that adds `make sync-deps` runs early (it's small + independent); later plans that add deps use `make sync-deps` instead of bare `uv sync`.

**Warning signs:** "TOML parse error at line N col M" in `uv sync` output despite valid host file.

### Pitfall 5: Grafana datasource YAML uses Compose service-DNS but Grafana container can't reach Prometheus

**What goes wrong:** `datasource.yml` says `url: http://prometheus:9090` but Grafana fails to connect: "Bad Gateway" on every panel.

**Why it happens:** Grafana service in compose isn't on the same network as Prometheus. Existing topology: backend + crm on `app` + `data`; user-fe + admin-fe on `app` only.

**How to avoid:**
- Place `prometheus:` and `grafana:` on BOTH `app` (for browser → grafana on port 3000) and `data` (for grafana → prometheus over service DNS).
- Actually: `data` network is sufficient for grafana ↔ prometheus communication; `app` is needed only for the browser's port-mapped access to grafana on :3000. Verify port-mapping doesn't require `app` membership (it doesn't — `ports:` is host-published, not network-routed).
- Recommendation: put both `prometheus` and `grafana` on `data` for scraping + DB access; expose grafana on `app` too if we want the FE to be able to embed dashboards (probably not in v1).

**Warning signs:** Grafana logs "context deadline exceeded" or "no such host: prometheus" on datasource provisioning.

### Pitfall 6: Seeded conversations end up identical because faker.seed isn't set deterministically

**What goes wrong:** First `make seed` produces 50 conversations with varied names. Second `make seed` produces a different 50 with different names. POL-02 idempotency requirement breaks.

**Why it happens:** Faker's RNG is process-global; without an explicit seed, each Python process gets a different starting state.

**How to avoid:**

```python
# services/backend/app/seed/conversations.py
from faker import Faker

FAKER_SEED = 42   # Locked. Changing this is a breaking change to the demo seed.

def build_seeder():
    fake = Faker("uk_UA")
    Faker.seed(FAKER_SEED)
    # Now fake.name() returns deterministic sequence on every call.
    ...
```

- Pair with deterministic UUID5 conversation IDs: `uuid.uuid5(NAMESPACE_DEMO, f"demo-conv-{seed_index}")`. Upsert by id so re-runs don't duplicate.
- Plant outliers at known seed indices (e.g., index 17 = slow-tool turn; index 42 = attachment turn; index 4 = cancelled-order). Documented in `app/seed/conversations.py` docstring.

**Warning signs:** `make seed` twice in a row produces different `user_name` values. `SELECT count(*) FROM conversations` grows on each run instead of staying at 50.

### Pitfall 7: Playwright tests pass locally but flake in `make e2e`

**What goes wrong:** `pytest-playwright` test runs fine when launched manually; fails in `make e2e` because the FE service isn't actually ready when the test starts (returns 503 or connection refused).

**Why it happens:** `docker compose up -d` returns when containers are STARTED, not when they're SERVING. Backend's `/ready` returns 503 until DB connection + lifespan complete; nginx in front of FE returns 503 until upstream is ready.

**How to avoid:**
- `make e2e` shape: wait for healthchecks BEFORE running pytest.
  ```makefile
  e2e: ## Run Playwright E2E suite
      docker compose up -d --wait                 # --wait blocks until healthchecks pass
      cd e2e && uv run pytest -x
  ```
- Use `docker compose up --wait` (Compose v2.18+) which blocks until all `healthcheck:` blocks report healthy. Backend's healthcheck is already on `/ready`; CRM's is on `/health`.
- Add a healthcheck to user-fe + admin-fe nginx services if not already present (verify Phase 1 baseline).

**Warning signs:** First `make e2e` after `make demo` passes; subsequent runs after `make down` then `make e2e` fail because health hasn't recovered.

## Code Examples

### Example 1: `docker-compose.yml` Prometheus + Grafana addition

```yaml
# Append to existing services: block in docker-compose.yml

services:
  # ... existing postgres, redis, backend, crm, user-frontend, admin-frontend ...

  prometheus:
    image: prom/prometheus:v3.0.1                  # Verify current; v3.0.1 is recent stable
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.retention.time=7d'         # Match dashboard default range (D-02)
      - '--web.enable-lifecycle'
    volumes:
      - ./infra/prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus_data:/prometheus
    ports:
      - "9090:9090"
    networks: [app, data]
    healthcheck:
      test: ["CMD", "wget", "--quiet", "--tries=1", "--spider", "http://localhost:9090/-/healthy"]
      interval: 10s
      timeout: 3s
      retries: 5

  grafana:
    image: grafana/grafana-oss:11.4.0              # Verify; 11.x is current LTS
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD}
      GF_USERS_ALLOW_SIGN_UP: 'false'
      GF_AUTH_ANONYMOUS_ENABLED: 'false'
      GF_FEATURE_TOGGLES_ENABLE: ''
      GF_INSTALL_PLUGINS: ''
    volumes:
      - ./infra/grafana/provisioning:/etc/grafana/provisioning:ro
      - ./infra/grafana/dashboards:/etc/grafana/dashboards:ro
      - grafana_data:/var/lib/grafana
    depends_on:
      prometheus: { condition: service_healthy }
    ports:
      - "3000:3000"
    networks: [app, data]
    healthcheck:
      test: ["CMD-SHELL", "wget --quiet --tries=1 --spider http://localhost:3000/api/health || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 5

volumes:
  pg_data:
  backend_attachments:
  prometheus_data:                                 # NEW
  grafana_data:                                    # NEW
```

### Example 2: `docker-compose.override.yml` papercut #1 fix (D-04)

```yaml
# Add to existing backend + crm volume lists in docker-compose.override.yml:

services:
  backend:
    volumes:
      - ./services/backend/app:/app/app
      - ./services/backend/tests:/app/tests
      - ./services/backend/pyproject.toml:/app/pyproject.toml
      - ./services/backend/uv.lock:/app/uv.lock
      - ./services/backend/alembic:/app/alembic    # NEW — D-04 papercut #1: keep autogen migrations on host
      - backend_attachments:/app/runtime_attachments
    # ... rest unchanged ...

  crm:
    volumes:
      - ./services/crm/app:/app/app
      - ./services/crm/tests:/app/tests
      - ./services/crm/pyproject.toml:/app/pyproject.toml
      - ./services/crm/uv.lock:/app/uv.lock
      - ./services/crm/alembic:/app/alembic        # NEW — D-04 papercut #1: symmetric with backend
    # ... rest unchanged ...
```

### Example 3: Conversation seeder (POL-01/02) — interface sketch

```python
# services/backend/app/seed/conversations.py
"""Demo conversation seeder — POL-01/02.

Seeds 50+ Ukrainian-locale conversations across the last 30 days through the
real ChatKit + Agents pipeline (with MOCK_LLM=1) so admin observability sees
realistic turn shapes, tool calls, and per-agent metrics.

D-01 IDEMPOTENCY
================
Conversation IDs are deterministic UUID5 of (SINGLE_TENANT_ORG_ID, "demo-conv-{i}")
for i in [0, 50). Re-running `make seed-conversations` UPSERTS each row:
  - Found by id → DELETE existing + recreate (clean shape).
  - Missing → INSERT new.
Faker is seeded with FAKER_SEED = 42 so user_name + timestamps are reproducible.

D-02 OUTLIERS (Pitfall #17)
============================
Specific seed indices plant deliberate outliers to make the demo
"obviously real":
  - i=4   → cancelled-order-that-doesn't-exist (graceful CRM 404 path)
  - i=7   → very-long conversation (12 turns)
  - i=12  → attachment turn (image upload)
  - i=17  → slow-tool turn (CRM 2s latency simulated)
  - i=23  → returns flow (multi-step)
  - i=31..34 → weekend cluster (timestamps land Sat/Sun)
  - all others → 1-3 turn happy path picked from app/mock_llm/scenarios.py

D-03 TIME DISTRIBUTION
=======================
Conversation `started_at` distributed across the last 30 days, weighted
toward business hours (9-18) and weekdays (Mon-Fri) with smaller weekend
clusters. Cron-like distribution makes Grafana time-series look human-shaped
(Pitfall #17 — flat line is the failure mode).

D-04 DEPENDENCY ORDER
======================
This seeder REQUIRES:
  1. CRM seeded first (`make seed-crm`) — agents reference real product/order/customer IDs.
  2. Admin + agents seeded (`make seed-admin && make seed-agents`).
  3. MOCK_LLM=1 in the backend container's environment for the duration of the seed run.

Makefile target sequences this:
  seed: seed-crm seed-admin seed-agents seed-conversations
  seed-conversations:
      docker compose exec -T -e MOCK_LLM=1 backend uv run python -m app.seed.run conversations
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

from faker import Faker
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.mock_llm.scenarios import (
    SCENARIO_ORDER_STATUS,
    SCENARIO_SEARCH_PRODUCT,
    SCENARIO_CANCEL_NONEXISTENT,
    SCENARIO_RETURN_INITIATE,
    SCENARIO_ATTACHMENT,
    SCENARIO_LONG_MULTI_TURN,
    SCENARIO_SLOW_TOOL,
)

FAKER_SEED = 42
CONVERSATION_COUNT = 55   # ≥50 per POL-01
DEMO_NAMESPACE = uuid.UUID("00000000-0000-0000-0000-000000000d3e")   # "d3e" = demo


class SeedRecipe(NamedTuple):
    """One conversation's deterministic recipe."""
    index: int
    started_at: datetime
    user_name: str
    scenario_name: str   # key into app.mock_llm.scenarios
    duration_jitter_ms: int


def build_recipes(now: datetime) -> list[SeedRecipe]:
    """Build the 55-conversation recipe list deterministically.

    Outliers planted at specific indices per D-02 docstring.
    Time distribution: ~80% business hours weekdays, ~20% other (D-03).
    """
    Faker.seed(FAKER_SEED)
    fake = Faker("uk_UA")
    recipes: list[SeedRecipe] = []
    for i in range(CONVERSATION_COUNT):
        # Time distribution: jitter within last 30 days, weight to business hours.
        days_ago = (i * 31) % 30   # spread but deterministic
        hour = 9 + (i % 9)          # 9-17 default
        if i in (31, 32, 33, 34):  # weekend cluster
            days_ago = 6 + (i - 31) * 7
            hour = 11 + (i % 4)
        started_at = now - timedelta(days=days_ago, hours=hour)

        # Outlier planting.
        scenario = SCENARIO_ORDER_STATUS.name   # default
        jitter_ms = 0
        if i == 4: scenario = SCENARIO_CANCEL_NONEXISTENT.name
        elif i == 7: scenario = SCENARIO_LONG_MULTI_TURN.name
        elif i == 12: scenario = SCENARIO_ATTACHMENT.name
        elif i == 17: scenario, jitter_ms = SCENARIO_SLOW_TOOL.name, 2000
        elif i == 23: scenario = SCENARIO_RETURN_INITIATE.name
        elif i % 3 == 0: scenario = SCENARIO_SEARCH_PRODUCT.name

        recipes.append(SeedRecipe(
            index=i,
            started_at=started_at,
            user_name=fake.first_name(),
            scenario_name=scenario,
            duration_jitter_ms=jitter_ms,
        ))
    return recipes


async def upsert_demo_conversations(session: AsyncSession) -> None:
    """For each recipe: delete-and-recreate the conversation row, then drive
    the MOCK_LLM=1 pipeline as if the user sent the scenario's first message.

    The MOCK_LLM pipeline does the rest: PersistRunHooks writes turns +
    tool_calls; PgChatKitStore writes chatkit_threads + chatkit_items;
    ConversationBus publishes events (no subscribers during seed — events are
    discarded, which is correct behaviour).

    After this function returns: 55 conversations live in Postgres, each with
    the appropriate turn/tool_call shape for its scenario, distributed
    across the last 30 days.
    """
    now = datetime.now(timezone.utc)
    recipes = build_recipes(now)

    for recipe in recipes:
        conv_id = uuid.uuid5(DEMO_NAMESPACE, f"demo-conv-{recipe.index}")
        # 1. Delete existing (idempotency).
        await _delete_if_exists(session, conv_id)
        # 2. Insert Conversation row with frozen started_at + customer.
        await _insert_conversation_row(session, conv_id, recipe)
        # 3. Drive the MOCK_LLM pipeline (mints the turn + tool_call rows).
        await _drive_scenario(session, conv_id, recipe)
        await session.commit()
        print(f"[seed-conversations] upserted {recipe.index}: "
              f"{recipe.user_name} @ {recipe.started_at.isoformat()} "
              f"({recipe.scenario_name})")
```

### Example 4: `make grafana` target

```makefile
# Append to Quality / Lifecycle section of Makefile

grafana: ## TOOL-05 — Open the Grafana dashboard in the default browser
	@docker compose ps -q grafana 2>/dev/null | grep -q . || \
	 (echo "ERROR: grafana container is not running. Run 'make demo' first." && exit 1)
	@echo "Opening Grafana at http://localhost:3000 (admin / $${GRAFANA_ADMIN_PASSWORD:-admin-change-me})"
	@if command -v open >/dev/null 2>&1; then \
		open http://localhost:3000/dashboards; \
	elif command -v xdg-open >/dev/null 2>&1; then \
		xdg-open http://localhost:3000/dashboards; \
	else \
		echo "No 'open' or 'xdg-open' found; visit http://localhost:3000/dashboards manually"; \
	fi

sync-deps: ## D-04 papercut #2 — restart backend then re-sync dev extras (macOS overlay-fs workaround)
	docker compose restart backend
	@sleep 2
	docker compose exec -T backend uv sync --frozen --extra dev
	@echo "Dev deps re-synced. Continue with your edits."

test-integration: ## TEST-02 — Backend integration tests against real Postgres + CRM (via docker compose)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	@docker compose ps -q crm 2>/dev/null | grep -q . || \
	 (echo "ERROR: crm container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run pytest tests/integration -x

e2e: ## TEST-04 — Playwright E2E suite (Chromium; mocked-LLM backend)
	docker compose up -d --wait                       # Compose v2.18+ blocks on healthchecks
	cd e2e && uv run pytest -x

seed-conversations: migrate-backend ## POL-01/02 — seed 55 demo conversations via MOCK_LLM=1 (idempotent)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T -e MOCK_LLM=1 backend uv run python -m app.seed.run conversations

# Update the existing `seed:` target to include conversations:
seed: seed-crm seed-admin seed-agents seed-conversations ## Seed all services with demo data
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Grafana UI-edit + manual export | Provisioning YAML + JSON-as-code | Grafana 7+ (2020-) | Forks get reproducible dashboards; no "I edited it and forgot to export" |
| pytest-vcr (no redaction default) | pytest-recording + vcrpy 7 with `filter_headers` | pytest-recording 0.10+ (2022-) | Authorization redaction is opt-in but explicit; pytest-recording's fixture model is idiomatic |
| factory-boy for Pydantic models | polyfactory 2.22 (Pydantic-native) | polyfactory 2.x (2024-) | Zero per-field declarations; auto-derives factories from Pydantic schemas |
| Selenium-WebDriver for streaming UI | Playwright 1.59 + auto-wait + web-first assertions | Playwright 1.0+ (2020-); 1.59 current | Auto-wait removes 90% of the `waitForTimeout` calls; web-first assertions are auto-retrying |
| Compose `version: '3.8'` key | No `version:` key (Compose Spec deprecated it) | Compose v2 (2022-) | Already deprecated — no need to revisit; current docker-compose.yml is correct |
| Testcontainers for ephemeral Postgres | Compose-managed long-lived Postgres + truncate-between-tests | Phase 6 (this codebase, 2026-05) | Established by Phase 6 plan 06-01; no parallel lifecycle |
| Synthetic Prometheus pre-pop at seed | Real activity fills histo within ~60s | This phase (CONTEXT.md D-02) | Defers complexity; demo Scene 4 (Grafana) happens after Scenes 1-3 generated traffic anyway |

**Deprecated/outdated:**
- pytest-vcr (use pytest-recording)
- factory-boy for Pydantic (use polyfactory)
- Inline JSON in compose env vars for Grafana dashboards (use provisioning directory)

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | ChatKit-React 1.5 sets `data-status="complete"` (or similar) on completed message DOM elements | Pattern 6 — Playwright completion-signal | Planner must verify via DOM inspection BEFORE writing assertions; if no DOM attribute exists, fall back to network-layer `page.waitForResponse` on SSE-end. Plan should include an explicit "verify DOM signal" wave-0 task. |
| A2 | `Runner.run_streamed` returns a `RunResultStreaming` with `.stream_events()` async iterator that emits `RawResponsesStreamEvent` | Pattern 4 — MOCK_LLM design | If Agents SDK 0.15.x return shape differs, the fake's interface must match. Mitigation: implement the fake against the real shape (write a probe test first that introspects the real return type). |
| A3 | `chatkit.agents.stream_agent_response` consumes `RawResponsesStreamEvent` and invokes `Store.add_thread_item` exactly per finalized `ThreadItem` | Pattern 4 — MOCK_LLM design + Pattern 5 — cassette `test_runner_run_streamed_shape.py` | Already verified Phase 4 plan 04-09 ContextNote. Low risk. |
| A4 | Prometheus v3.0.x is current stable; Grafana 11.4.x is current LTS | Code Example 1 — compose addition | Planner should `docker pull` both BEFORE committing the pinned tag; bump if newer LTS exists. Low risk — both projects ship semver-stable. |
| A5 | `prometheus-fastapi-instrumentator` 7.1.0 is the current stable version | Standard Stack | Verified via WebSearch [CITED: https://pypi.org/project/prometheus-fastapi-instrumentator/]. Low risk. |
| A6 | macOS overlay-fs `pyproject.toml` inode race is unfixable at the Docker Desktop level (a structural Docker quirk) | Pitfall 4 / D-04 papercut #2 | If a root-cause fix is identifiable (e.g., bind-mount the directory not the file), the `make sync-deps` wrapper is unnecessary. Planner should attempt the bind-mount-directory variant first before resorting to the wrapper. |
| A7 | `docker compose up --wait` is available in the dev box's Compose version (v2.18+) | Pattern 7 / `make e2e` | Verify with `docker compose version` in plan 0 (foundation task). Compose v2.18 released 2023; modern installs have it. |
| A8 | Faker `uk_UA` locale supports `first_name()` + `last_name()` adequately | Pattern 7 / Example 3 — seeder | Verified via STACK.md L134 + services/crm precedent (CRM already uses Faker uk_UA in production seed). Low risk. |
| A9 | Total dashboard panel count is 9-11 (5 admin-mirror + 5 ops + KPI strip as one panel) | Standard Stack / D-01 | D-01 locked the upper bound at 11; planner decides exact split. Low risk. |
| A10 | The mock_llm `mock_run_streamed` function can run the same hooks the real `Runner.run_streamed` runs without subclassing | Pattern 4 — MOCK_LLM design | Hooks are passed in as a parameter; the fake calls them directly. Verified the hook protocol from Agents SDK 0.15.x is callable-from-anywhere. Medium risk — confirm by inspecting `PersistRunHooks` for any "must be invoked from Runner-internal context" assumptions. |
| A11 | Postgres-backed Grafana panels do NOT need a separate Postgres datasource (Prometheus exposes everything we need via custom collectors + admin REST stats are the alternative) | Pattern 1 / Example 1 — datasource.yml | The dashboard's Volume + Tool-usage + Duration panels can be sourced from Prometheus custom collectors (`conversations_total`, `turns_total`, etc.) — but for "Volume by day" with 30d back-fill, only Postgres has the data (Prometheus retention is 7d). Recommendation: provision BOTH datasources; planner decides per-panel which to use. The example YAML shows both. |
| A12 | The 4 FORK_CHECKLIST.md TODO markers correspond to the 4 items in CONTEXT.md Discretion §"FORK_CHECKLIST + DEMO.md narrative" | POL-05 | Verified via grep of `<!-- TODO: Phase 8 -->` in FORK_CHECKLIST.md. Low risk. |

**If this table has many high-risk rows:** Treat A1 (DOM signal), A2 (Runner return shape), and A10 (hooks-from-anywhere) as a single "foundation probe" plan-zero task — write a small introspection script that verifies all three BEFORE writing scenario / streamer code. Otherwise downstream plans rework when assumptions break.

## Open Questions (RESOLVED)

All five questions were answered substantively during /gsd-discuss-phase + downstream plan creation. Each carries an inline **RESOLVED:** marker citing the plan/file that closed it (Dimension 11 compliance).

1. **Exact DOM signal ChatKit-React emits at message completion.**
   - **RESOLVED:** Plan 01 Probe 1 documents the chosen DOM signal in `docs/testing/llm-mocking.md` §"Phase 8 Wave 0 Probes" §"Decisions for Plans 03 and 06" BEFORE Plan 06 writes Playwright assertions against it. Default assumption (per Plan 06 interfaces L120-122): Option B — thin attribute wrapper in `services/user-frontend/src/components/ChatKitPanel.tsx` setting `data-msg-status="complete"` on the assistant message wrapper.
   - What we know: Pitfall #20 + STACK.md recommend completion-signal assertions; existing code has no `data-status` attribute we can find in the user-frontend grep.
   - What's unclear: Whether ChatKit-React 1.5 sets a deterministic data-attribute or whether we need to add one via a wrapper component.
   - Recommendation: Plan 0 task — render a streaming message in dev, inspect Chrome DevTools, document the actual attribute. If none exists, add a thin wrapper component in `services/user-frontend/src/components/ChatKitPanel.tsx` that listens to `ChatKit`'s internal completion event and sets `data-msg-status="complete"` on the message wrapper. The wrapper is allowed by CLAUDE.md (it's a UI integration concern, not an Agents/ChatKit primitive wrapper).

2. **Whether to provision a Postgres datasource alongside Prometheus in Grafana.**
   - **RESOLVED:** Yes — per CONTEXT.md D-01 admin-mirror panels (Volume / Tool-usage / Duration) need 30d back-data, which exceeds Prometheus's 7d retention. Plan 02 Task 1 Step 4 provisions both Prometheus + Postgres datasources with stable UIDs (`prometheus-main`, `postgres-main`) and env-var pass-through to the grafana service block per BLOCKER 1 fix.
   - What we know: D-01 locks the 5 admin-mirror panels. The admin-side panels query the backend's REST `/api/admin/stats/overview`, which queries Postgres.
   - What's unclear: Whether the Grafana version of those panels queries the same backend (defeating the purpose — duplicating the admin), Prometheus custom collectors (limited to 7d retention), or directly Postgres via a Postgres datasource.
   - Recommendation: Provision the Postgres datasource. For Volume + Tool-usage + Duration panels (which need 30d-back data), point directly at Postgres. For Latency p50/p95 + KPI strip, point at Prometheus custom collectors. Document the per-panel datasource choice in the dashboard JSON's panel descriptions.

3. **Whether `make sync-deps` is needed or whether bind-mounting `services/backend/` (directory, not pyproject.toml file) closes the race.**
   - **RESOLVED:** Ship `make sync-deps` wrapper (`uv sync --extra dev && docker compose restart backend crm`) per Plan 01; directory bind-mount documented as a fallback in `docs/DOCKER-TROUBLESHOOTING.md`. Plan 01 chose the lower-risk path (wrapper does not change override.yml bind-mount semantics that other phases depend on).
   - What we know: Phase 4 plan 04-06 and Phase 6 plan 06-01 documented the race; current `docker-compose.override.yml` bind-mounts `pyproject.toml` and `uv.lock` as files (NOT the directory).
   - What's unclear: Whether changing to a directory bind-mount (`./services/backend:/app` minus exclusion of `.venv`) would resolve the inode race.
   - Recommendation: DEPL-04 plan tries the directory-bind variant first; if it works, ditch `make sync-deps`. If not (e.g., the directory mount shadows `.venv`), ship `make sync-deps` as documented in CONTEXT.md.

4. **Whether faker should be promoted to backend runtime deps (matching CRM) or stay in dev.**
   - **RESOLVED:** Yes — Plan 01 Task 2 promotes `faker` from the `dev` extra to base dependencies in `services/backend/pyproject.toml`, mirroring CRM precedent. The seed CLI (`docker compose exec -T backend uv run python -m app.seed.run conversations`) needs faker available in the production image (no `dev` extra installed in `make demo` path).
   - What we know: CRM has faker in runtime because `make seed-crm` runs the seeder inside the production image (built with `uv sync --no-dev`). Backend's seed CLI runs the same way (`docker compose exec -T backend uv run python -m app.seed.run admin`).
   - What's unclear: Is the backend seeder being run against the dev container (with `dev` extra installed by `make dev` startup command) or against the production image?
   - Recommendation: Verify by inspecting `docker-compose.override.yml`'s backend `command:` — it runs `uv sync --frozen --extra dev` at container startup. So in `make dev`, dev extras are present. In `make demo` (no override), the production image has NO dev extras → faker must be in runtime deps for `make seed-conversations` to work after `make demo`. **Recommendation: promote faker to backend runtime deps (mirrors CRM precedent).**

5. **Whether the cassette tests should be a separate `pytest` mark/folder or inline with other tests.**
   - **RESOLVED:** Separate folder `services/backend/tests/cassettes/` with `@pytest.mark.vcr` opt-in; Plan 05 Task 1 creates the directory + an autouse redaction conftest (`vcr_config` fixture session-scoped). `make test-backend` skips marked tests unless explicitly invoked with `pytest -m vcr`.
   - What we know: They need network calls (during recording) and the redaction fixture loaded at the right scope.
   - Recommendation: Separate folder `services/backend/tests/cassettes/` with its own `conftest.py` for the `vcr_config` fixture. Use a pytest marker (`@pytest.mark.vcr`) to make them opt-in (so `make test-backend` doesn't try to record without an API key).

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker | All services | ✓ (assumed from FOUND-08) | (any 24+) | None — blocking. Documented in README. |
| Docker Compose v2.18+ | `--wait` flag in `make e2e` | ✓ likely (modern installs) | v2.18+ | `sleep 30` between up and test as worse fallback. Verify in plan 0. |
| `prom/prometheus:v3.0.1` image | TOOL-01 | Pullable from Docker Hub | v3.0.x | Pin to v2.55 LTS if v3 has issues; verify v3 stable. |
| `grafana/grafana-oss:11.4.0` image | TOOL-02 | Pullable from Docker Hub | 11.4.x | Pin to 11.3 if 11.4 has issues. |
| `python:3.13-slim-bookworm` | Backend + CRM Dockerfiles | ✓ (Phase 1 baseline) | 3.13 | None. |
| `node:22-alpine` | FE Dockerfiles | ✓ (Phase 1 baseline) | 22 LTS | None. |
| Chromium for Playwright | `make e2e` | Installed via `playwright install chromium` post-deps | 1.59-bundled | None. Plan must include playwright install step. |
| OpenAI API key for cassette recording | One-time cassette re-record | ✗ (operator-provided) | n/a | Cassettes are committed → tests replay without key. Re-record only on intentional model upgrade. |
| macOS `open` / Linux `xdg-open` | `make grafana` | ✓ (one of two) | n/a | Print URL to stdout if neither exists. |

**Missing dependencies with no fallback:** None blocking for v1.

**Missing dependencies with fallback:**
- OpenAI API key for cassette recording: cassettes committed → no key needed for replay. Only re-record on intentional model upgrade.

## Validation Architecture

Phase 8 ships against `nyquist_validation: true` (verified `.planning/config.json` workflow.nyquist_validation true).

### Test Framework

| Property | Value |
|----------|-------|
| Framework (backend) | pytest 8.x + pytest-asyncio 1.3 |
| Framework (CRM) | pytest 8.x + pytest-asyncio 1.3 |
| Framework (frontends) | Vitest 4.x + RTL 16.x |
| Framework (E2E) | pytest-playwright 0.7.2 + playwright 1.59.0 |
| Backend config | `services/backend/pyproject.toml` `[tool.pytest.ini_options]` (asyncio_mode = "auto") |
| Quick run command (backend) | `make test-backend` (execs in container) |
| Full suite command | `make test` (aggregates all) |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| FOUND-03 | docker-compose orchestrates Prometheus + Grafana via `make demo` | smoke | `make demo && curl -f localhost:9090 && curl -f localhost:3000` | ❌ Wave 0 (compose-cold-start smoke test) |
| TOOL-01 | Prometheus scrapes backend + CRM `/metrics` | integration | `curl -f localhost:9090/api/v1/targets \| jq '.data.activeTargets[] \| .health == "up"'` | ❌ Wave 0 |
| TOOL-01 | CRM exposes `/metrics` | unit (CRM) | `pytest services/crm/tests/test_metrics_endpoint.py` | ❌ Wave 0 (test_metrics_endpoint.py) |
| TOOL-02 | Grafana provisioned with Prometheus datasource at startup | smoke | `curl -f -u admin:$$PASS localhost:3000/api/datasources \| jq '.[] \| select(.type == "prometheus")'` | ❌ Wave 0 |
| TOOL-02 | Dashboard JSON loads without errors | smoke | `curl -f -u admin:$$PASS localhost:3000/api/search?type=dash-db` returns ≥1 dashboard | ❌ Wave 0 |
| TOOL-03 | Dashboard has ≥9 panels mirroring admin + ops layer | unit | `pytest tests/foundation/test_grafana_dashboard_panels.py` — JSON-parse, assert panel count + titles | ❌ Wave 0 |
| TOOL-04 | Every panel has `noValue` config + custom empty-state message | unit | `pytest tests/foundation/test_grafana_dashboard_panels.py::test_every_panel_has_no_value` | ❌ Wave 0 |
| TOOL-05 | `make grafana` opens browser (best-effort) | manual | Run `make grafana`; verify browser opens. Document in DEMO-DEVIATIONS.md. | manual |
| DEPL-01 | Every service has multi-stage Dockerfile | already-shipped | `pytest tests/foundation/test_dockerfiles_multistage.py` (Phase 1) | already exists |
| DEPL-02 | Compose has dev + demo profiles | already-shipped | manual: `docker compose -f docker-compose.yml config` vs `docker compose config` | already exists |
| DEPL-03 | `make demo` boots populated stack in <30s | smoke | Bash time-bounded cold-start script: `make clean && time make demo && sleep 5 && curl -f localhost:5174` should complete < 30s | ❌ Wave 0 (`tests/foundation/test_demo_cold_start.sh`) |
| DEPL-04 | Both papercuts fixed (alembic bind-mount + make sync-deps) | unit | `pytest tests/foundation/test_compose_override_alembic_mount.py`; `make sync-deps` in CI-equivalent local run | ❌ Wave 0 |
| TEST-01 | Unit tests cover persistence + agent factory + tool schemas + PersistRunHooks with mocked OpenAI | already-shipped | `make test-backend` (already 253 passed + 1 skipped per STATE.md) | already exists |
| TEST-02 | Integration tests against real Postgres + CRM | integration | `make test-integration` | ❌ Wave 0 (`services/backend/tests/integration/` folder + first test) |
| TEST-03 | Frontend Vitest + RTL for critical components | unit | `make test-frontends` (admin already has tests; add user-fe tests for PreChatNameScreen, ChatKitErrorFallback, Home) | partial — admin exists; ❌ user-fe |
| TEST-04 | Playwright E2E covers happy path | e2e | `make e2e` | ❌ Wave 0 (`e2e/test_happy_path.py`) |
| TEST-05 | Layered LLM-mocking strategy documented + `make test` offline | smoke | `make test` runs fully without internet access (`docker network disconnect ...` then re-run) | ❌ Wave 0 |
| POL-01 | 50+ conversations seeded across 30 days | integration | `pytest services/backend/tests/integration/test_seed_conversations.py::test_count_at_least_50` | ❌ Wave 0 |
| POL-02 | Seed is idempotent (`make seed` twice → same data) | integration | `pytest services/backend/tests/integration/test_seed_conversations.py::test_idempotent` | ❌ Wave 0 |
| POL-03 | Every loading state has timeout + recovery (user-fe pre-chat + panel-init + admin already done) | unit + e2e | Vitest tests for pre-chat skeleton + panel-init wait; Playwright test for empty-conversation-list (deviation test) | ❌ Wave 0 |
| POL-04 | ChatKit `onError` handled with polished UI fallback | unit | `pytest services/user-frontend/src/components/__tests__/ChatKitErrorFallback.test.tsx` | partial — component exists; ❌ test for it |
| POL-05 | DEMO.md walkthrough + FORK_CHECKLIST.md finalised | manual | Markdown lint + manual read-through | manual |

### Sampling Rate

- **Per task commit:** `make test-backend` (or just the affected test file: `pytest services/backend/tests/test_<module>.py -x`)
- **Per wave merge:** `make test` (backend + crm + user-fe + admin-fe unit suites) AND `make test-integration`
- **Phase gate:** Full suite green: `make test && make test-integration && make e2e && make demo` cold-start completes < 30s

### Wave 0 Gaps

- [ ] `services/backend/tests/foundation/test_grafana_dashboard_panels.py` — parses `infra/grafana/dashboards/agentkit-overview.json`, asserts panel count + per-panel `noValue` (TOOL-03 + TOOL-04)
- [ ] `services/backend/tests/foundation/test_demo_cold_start.sh` — bash script measuring cold-start time (DEPL-03 SC#1 contract)
- [ ] `services/backend/tests/foundation/test_compose_override_alembic_mount.py` — parses YAML, asserts override has `./services/backend/alembic:/app/alembic` (DEPL-04 papercut #1)
- [ ] `services/backend/tests/integration/conftest.py` — integration-suite fixtures (shared TestClient bound to docker compose Postgres + CRM)
- [ ] `services/backend/tests/integration/test_seed_conversations.py` — POL-01/02 integration tests
- [ ] `services/backend/tests/integration/test_mock_llm_streamer.py` — MOCK_LLM=1 end-to-end test asserting PersistRunHooks fires correctly
- [ ] `services/backend/tests/cassettes/conftest.py` — vcr_config fixture (TEST-05 cassette layer)
- [ ] `services/backend/tests/cassettes/test_runner_run_streamed_shape.py`
- [ ] `services/backend/tests/cassettes/test_models_discovery.py`
- [ ] `services/backend/tests/cassettes/test_chatkit_attachment_create.py`
- [ ] `services/crm/tests/test_metrics_endpoint.py` — TOOL-01 CRM-side
- [ ] `services/user-frontend/src/components/__tests__/PreChatNameScreen.test.tsx` — TEST-03 + POL-03 skeleton coverage
- [ ] `services/user-frontend/src/components/__tests__/ChatKitErrorFallback.test.tsx` — POL-04
- [ ] `services/user-frontend/src/components/__tests__/Home.test.tsx` — panel-init wait test
- [ ] `e2e/conftest.py` — base_url fixture + Playwright config
- [ ] `e2e/test_happy_path.py` — TEST-04 happy path
- [ ] `e2e/test_deviation_empty_conv_list.py` — Pitfall #16 deviation #1
- [ ] `e2e/test_deviation_crm_down.py` — Pitfall #16 deviation #2
- [ ] `e2e/pyproject.toml` + `e2e/uv.lock` — separate Python project for E2E deps
- [ ] Framework install commands (one-time, documented in `docs/testing/llm-mocking.md`):
  ```bash
  cd e2e && uv sync && uv run playwright install chromium
  ```

## Security Domain

`security_enforcement: true` per `.planning/config.json`; `security_asvs_level: 1`. Phase 8 surface area is mostly infra; security touchpoints are:

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes (Grafana admin) | Strong `GRAFANA_ADMIN_PASSWORD` from `.env`; `GF_USERS_ALLOW_SIGN_UP: 'false'` + `GF_AUTH_ANONYMOUS_ENABLED: 'false'` |
| V3 Session Management | no | Phase 8 adds no new session surfaces |
| V4 Access Control | yes (Grafana dashboard) | Provisioned dashboard is `editable: false` + `allowUiUpdates: false` — UI cannot mutate the canonical JSON |
| V5 Input Validation | no | Phase 8 adds no new user-facing input surfaces |
| V6 Cryptography | no | No new crypto |
| V7 Error Handling / Logging | yes (cassette redaction) | `vcr_config.filter_headers` redacts Authorization BEFORE write to disk; gitleaks pre-commit is second line; `_enforce_redaction_on_commit` autouse fixture is the test-time assertion |
| V14 Configuration | yes | BEND-08 prod-secret guard already covers `JWT_SECRET`, `ADMIN_PASSWORD`, `OPENAI_API_KEY`, `CHATKIT_DOMAIN_KEY`, `USER_SESSION_SECRET`. Phase 8 audits whether `GRAFANA_ADMIN_PASSWORD` should join the guarded set (recommendation: **no** for v1 — Grafana is internal-only behind compose network; commercial forks rotate via FORK_CHECKLIST §2) |

### Known Threat Patterns for {Prometheus + Grafana + cassette layer}

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Authorization header leaked in committed cassette | Information Disclosure | `vcr_config.filter_headers` + autouse redaction-fixture assertion + gitleaks pre-commit |
| Grafana admin defaults left at `admin/admin-change-me` in production | Authentication Bypass | FORK_CHECKLIST §2 rotates `GRAFANA_ADMIN_PASSWORD`; BEND-08-style guard NOT added in v1 (Grafana is internal-only) |
| Prometheus exposed to internet via port-publish in production | Information Disclosure | Compose ports `9090:9090` published in v1 for dev convenience. FORK_CHECKLIST §4 callout: remove the published port for production forks. |
| Grafana dashboard UI edited and forgotten | Tampering | `allowUiUpdates: false` + `editable: false` in `dashboard.yml` |
| MOCK_LLM accidentally enabled in production (silent demo data) | Tampering | BEND-08-style guard recommended: in `_refuse_dev_defaults_in_production`, add `mock_llm == True` to the violation list. Forks deploy with ENVIRONMENT=production → mock-mode refused. **Recommendation: add to BEND-08 guard.** |
| Seed-generated conversations carry sensitive demo PII into production database | Information Disclosure | FORK_CHECKLIST §3 truncates `conversations` + `turns` + `tool_calls` post-fork. POL-01 seed uses faker — no real PII. |

**New security requirements Phase 8 introduces:**
1. Extend BEND-08 prod-secret guard to refuse boot when `MOCK_LLM=True` AND `ENVIRONMENT=production`.
2. FORK_CHECKLIST §2 callout: rotate `GRAFANA_ADMIN_PASSWORD`.
3. FORK_CHECKLIST §4 callout: review compose-published ports for production (consider closing `9090:9090` Prometheus + `3000:3000` Grafana to public internet).

## Sources

### Primary (HIGH confidence)
- [Grafana Provisioning docs](https://grafana.com/docs/grafana/latest/administration/provisioning/) — datasource + dashboard YAML shape, `allowUiUpdates: false`, file structure conventions [VERIFIED]
- [Grafana — Provision dashboards and data sources tutorial](https://grafana.com/tutorials/provision-dashboards-and-data-sources/) — provisioning directory structure [VERIFIED]
- [prometheus-fastapi-instrumentator README](https://github.com/trallnag/prometheus-fastapi-instrumentator) — `Instrumentator().instrument(app).expose(app)` pattern [VERIFIED]
- [prometheus-fastapi-instrumentator on PyPI](https://pypi.org/project/prometheus-fastapi-instrumentator/) — version 7.1.0 confirmed [VERIFIED]
- [vcrpy Advanced Features](https://vcrpy.readthedocs.io/en/latest/advanced.html) — filter_headers, record_mode, match_on [VERIFIED]
- [pytest-recording on PyPI](https://pypi.org/project/pytest-recording/) — version + fixture pattern [VERIFIED]
- [Playwright Test Assertions](https://playwright.dev/docs/test-assertions) — auto-retry assertions, completion-signal pattern [VERIFIED]
- `.planning/research/STACK.md` (this repo) — pinned versions for polyfactory, pytest-playwright, playwright, faker [VERIFIED]
- `.planning/research/PITFALLS.md` §§16-20, §22, §26 — full pitfall catalog with mitigations [VERIFIED]
- `.planning/research/ARCHITECTURE.md` — single-worker uvicorn invariant, ConversationBus rationale [VERIFIED]
- `services/backend/app/obs/metrics.py` (codebase) — existing 9 custom collectors + Instrumentator [VERIFIED via Read]
- `services/backend/app/chatkit/server.py:479` (codebase) — the single `Runner.run_streamed` call site for MOCK_LLM swap [VERIFIED via Read]
- `services/backend/app/settings.py:130-154` (codebase) — BEND-08 `_refuse_dev_defaults_in_production` [VERIFIED via Read]
- `docker-compose.yml` + `docker-compose.override.yml` (codebase) — two-file pattern, two-network topology [VERIFIED via Read]
- `Makefile` (codebase) — `test-integration` + `e2e` already stubbed; existing target inventory [VERIFIED via Read]

### Secondary (MEDIUM confidence — verified against multiple sources)
- [Simon Willison — Using VCR and pytest with pytest-recording](https://til.simonwillison.net/pytest/pytest-recording-vcr) — fixture-scope example [VERIFIED — author is high-credibility Python practitioner]
- [Illya Moskvin — Redacting secrets and PII from VCR.py cassettes](https://imoskvin.com/blog/redacting-vcrpy-cassettes/) — `filter_headers` callable variant [CITED]
- [Playwright docs — Best practices for test stability](https://playwright.dev/docs/best-practices) — web-first assertions [CITED]
- [DZone — Playwright testing WebSockets and live data streams](https://dzone.com/articles/playwright-for-real-time-applications-testing-webs) — streaming completion patterns [CITED — pitfall #20 reference]
- [Grafana Issue #4470 — Hide empty / no-data panels](https://github.com/grafana/grafana/issues/4470) — `noValue` workaround context [CITED]

### Tertiary (LOW confidence — to verify during execution)
- Prometheus image tag `v3.0.1` — verify with `docker pull` at plan time
- Grafana image tag `11.4.0` — verify with `docker pull` at plan time
- ChatKit-React's DOM signal for completed messages — verify with dev-console inspection at plan time

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — versions verified; STACK.md alignment confirmed; library choices are industry-standard and locked by CONTEXT.md
- Architecture (Compose additions, MOCK_LLM swap point, Grafana provisioning): HIGH — existing infra is well-documented in this codebase; swap point is a single line at L479; provisioning is textbook
- Conversation seeder design: MEDIUM — interface sketch is solid; the exact PersistRunHooks invocation sequence needs probe verification before final implementation (Open Question 1 + Assumption A10)
- Cassette layer: HIGH — pattern is textbook; surgical scope (3 cassettes) explicit
- Playwright pattern: MEDIUM — needs DOM-signal verification (Open Question 1)
- Pitfalls: HIGH — direct mapping to PITFALLS.md §16-20 + Phase 4/6 historical Docker quirks

**Research date:** 2026-05-18
**Valid until:** 2026-06-17 (30 days; library versions are stable; only Docker image tags + ChatKit DOM-signal verification have shelf-life concerns)
