# Phase 8: Observability Tooling, Containerisation & Demo Hardening — Pattern Map

**Mapped:** 2026-05-18
**Files analyzed:** 28 (15 NEW + 13 EDIT)
**Analogs found:** 25 / 28 (3 NEW with no in-repo analog — Grafana + Prometheus infra is greenfield)

## File Classification

### NEW files

| New file | Role | Data Flow | Closest Analog | Match Quality |
|----------|------|-----------|----------------|---------------|
| `infra/prometheus/prometheus.yml` | config (scrape) | pull/scrape | `infra/postgres/init.sql` (only sibling infra config) | partial — different domain, same `infra/<svc>/<config>` shape |
| `infra/grafana/provisioning/datasources/datasource.yml` | config (provisioning) | startup-mount | none in repo | greenfield (use RESEARCH §Pattern 1) |
| `infra/grafana/provisioning/dashboards/dashboard.yml` | config (provisioning) | startup-mount | none in repo | greenfield (use RESEARCH §Pattern 1) |
| `infra/grafana/dashboards/agentkit-overview.json` | config (dashboard JSON) | startup-mount | none in repo | greenfield (use RESEARCH §"Recommended Project Structure") |
| `services/backend/app/mock_llm/__init__.py` | package init | n/a | `services/backend/app/seed/__init__.py` (143B sibling) | exact (same shape: package marker) |
| `services/backend/app/mock_llm/streamer.py` | service (LLM-fake) | event-driven async stream | `services/backend/app/agents/hooks.py` (PersistRunHooks — uses same RunHooks interface) | role-match (fake produces events; hooks consume them) |
| `services/backend/app/mock_llm/scenarios.py` | data module (scripted scenarios) | static fixtures | `services/crm/app/seed/orders.py` (deterministic generators w/ outliers) | role-match (deterministic data + planted outliers) |
| `services/backend/app/seed/conversations.py` | seeder (CLI batch) | batch (write) | `services/crm/app/seed/run.py` + `services/crm/app/seed/customers.py` | exact — same batch seeder shape + faker `uk_UA` + `Faker.seed(SEED)` |
| `services/backend/tests/cassettes/__init__.py` | test pkg init | n/a | `services/backend/tests/__init__.py` (empty) | exact |
| `services/backend/tests/cassettes/conftest.py` | test fixture | request-response | `services/backend/tests/conftest.py` (session-scoped pytest fixtures) | role-match (session-scope fixture; vcr_config only addition) |
| `services/backend/tests/cassettes/test_runner_run_streamed_shape.py` | test (cassette) | replay | `services/backend/tests/test_chatkit_endpoint_smoke.py` (smoke) | partial — same `@pytest.mark.asyncio` shape, cassette new |
| `services/backend/tests/cassettes/test_models_discovery.py` | test (cassette) | replay | `services/backend/tests/test_models_catalog.py` | role-match (same OpenAI `/v1/models` surface) |
| `services/backend/tests/cassettes/test_chatkit_attachment_create.py` | test (cassette) | replay | `services/backend/tests/test_attachment_validation.py` | role-match (same attachment-create surface) |
| `services/backend/tests/integration/conftest.py` | test fixture | n/a | `services/backend/tests/conftest.py` | role-match (extends the same fixture shapes for compose-Postgres) |
| `services/backend/tests/integration/test_seed_conversations.py` | test (integration) | CRUD verify | `services/backend/tests/test_seed_agents.py` (idempotent-seed test) | exact — same idempotency check shape |
| `services/backend/tests/integration/test_mock_llm_streamer.py` | test (integration) | event verify | `services/backend/tests/test_persist_run_hooks_lifecycle.py` | exact — verifies hook callback fan-out |
| `services/backend/tests/foundation/test_grafana_dashboard_panels.py` | test (unit) | parse + assert | `services/backend/tests/test_models_catalog.py` (data-shape unit) | role-match (JSON parse + assertion) |
| `services/backend/tests/foundation/test_compose_override_alembic_mount.py` | test (unit) | parse + assert | `Makefile::verify-seam` recipe (YAML mutation test in shell) | partial — Python-side analog new |
| `services/backend/tests/foundation/test_demo_cold_start.sh` | test (smoke) | time-bounded | none — net new | greenfield (bash + `time make demo`) |
| `services/crm/tests/test_metrics_endpoint.py` | test (unit) | request-response | `services/crm/tests/test_health.py` | exact — same `/health`-shaped endpoint test |
| `services/user-frontend/src/components/__tests__/PreChatNameScreen.test.tsx` | test (FE) | render+assert | `services/user-frontend/src/components/__tests__/ChatKitErrorFallback.test.tsx` | exact |
| `services/user-frontend/src/components/__tests__/Home.test.tsx` | test (FE) | render+assert | `services/user-frontend/src/components/__tests__/ChatKitErrorFallback.test.tsx` | exact |
| `e2e/pyproject.toml` | config (Python project) | n/a | `services/backend/pyproject.toml` | role-match (subset deps) |
| `e2e/conftest.py` | test fixture (Playwright) | n/a | `services/backend/tests/conftest.py` (httpx AsyncClient base_url) | role-match (base_url + page fixture) |
| `e2e/test_happy_path.py` | test (E2E) | request-response | `services/backend/tests/test_phase_7_3_identity_e2e.py` | role-match — same end-to-end happy-path shape, browser instead of httpx |
| `e2e/test_deviation_empty_conv_list.py` | test (E2E) | request-response | `services/backend/tests/test_phase_7_3_identity_e2e.py` | role-match |
| `e2e/test_deviation_crm_down.py` | test (E2E) | request-response | `services/backend/tests/test_phase_7_3_identity_e2e.py` | role-match |
| `docs/DEMO.md` | docs (walkthrough) | static | `docs/adr/0001-org-id-convention.md` (only existing markdown convention doc) | partial — different shape (narrative vs ADR) |
| `docs/DOCKER-TROUBLESHOOTING.md` | docs (operator) | static | `docs/branching.md` | role-match |
| `docs/DEMO-DEVIATIONS.md` | docs (checklist) | static | `FORK_CHECKLIST.md` (checklist shape) | role-match |

### EDIT files

| Edit file | Role | Data Flow | Closest Existing Analog | Match Quality |
|-----------|------|-----------|-------------------------|---------------|
| `docker-compose.yml` | config (compose) | startup | self (existing services block) | exact — append two service blocks |
| `docker-compose.override.yml` | config (compose) | dev-only | self (existing backend + crm volume lists) | exact — append two volume entries |
| `Makefile` | automation | shell | self (existing sectioned `##@` targets) | exact — slot new targets into sections |
| `services/crm/app/main.py` | controller | request-response | `services/backend/app/main.py:198-206` (register_metrics call) | exact — one-line addition |
| `services/crm/pyproject.toml` | config (deps) | n/a | `services/backend/pyproject.toml` (Instrumentator already pinned) | exact |
| `services/backend/pyproject.toml` | config (deps) | n/a | self (existing `[project.optional-dependencies] dev`) + `services/crm/pyproject.toml` (polyfactory precedent) | exact |
| `services/backend/app/settings.py` | config (Settings) | startup-validate | self (existing `_refuse_dev_defaults_in_production` validator at L130-154) | exact — extend the gate |
| `services/backend/app/chatkit/server.py` | controller (chatkit) | streaming | self (single Runner.run_streamed call site at L479) | exact — wrap in `if settings.mock_llm` conditional |
| `FORK_CHECKLIST.md` | docs (checklist) | static | self (existing 5 sections; 2 explicit Phase-8 TODO markers at L48 and L63) | exact — replace TODOs |
| `.env.example` | config (env) | n/a | self ([Phase 8] block already declared at L68-71, L77) | exact — extend block |
| `docs/testing/llm-mocking.md` | docs (strategy) | static | self (Phase 1 strategy stub) | exact — expand stub |

## Pattern Assignments

### `services/backend/app/seed/conversations.py` (seeder, batch)

**Analog:** `services/crm/app/seed/run.py` + `services/crm/app/seed/customers.py` (Ukrainian-locale Faker generator with deterministic seed, business-hours clustering, planted outliers).

**Imports pattern** (CRM `run.py` L17-32):
```python
from __future__ import annotations
import asyncio
import random
from faker import Faker
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.models.base import SINGLE_TENANT_ORG_ID
from app.seed.customers import generate_customers
```

**Determinism pattern (THREE-source seed — Additive Pitfall A)** (CRM `run.py` L40-43):
```python
SEED = 42  # locked — same seed twice produces identical data
fake = Faker(["uk_UA"])
Faker.seed(SEED)            # global Faker class seed
fake.seed_instance(SEED)    # instance-level seed
random.seed(SEED)           # stdlib random (used by random.choices, random.sample)
```
**CRITICAL — copy verbatim.** The CRM had Additive Pitfall A: faker-only seeding lets `random.choices` drift. Mirror all three seed calls.

**Engine + sessionmaker bootstrapping** (backend `seed/run.py` L74-90 — `_run_admin`):
```python
engine = create_async_engine(str(settings.backend_database_url))
sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
try:
    async with sessionmaker() as session:
        await upsert_demo_conversations(session)
        await session.commit()
finally:
    try:
        await engine.dispose()
    except Exception as exc:  # noqa: BLE001
        print(f"[seed-conversations] warning: engine.dispose() failed: {exc!r}")
```

**Idempotency pattern (deterministic UUID5 + delete-then-recreate)** (backend `seed/admin.py` L74-107 is the upsert analog; conversations need delete-then-recreate per RESEARCH Example 3):
```python
DEMO_NAMESPACE = uuid.UUID("00000000-0000-0000-0000-000000000d3e")  # "d3e" = demo
conv_id = uuid.uuid5(DEMO_NAMESPACE, f"demo-conv-{recipe.index}")
# 1. SELECT by id; if exists, DELETE rows (children-first: tool_calls -> turns -> conversation)
# 2. INSERT fresh Conversation row with frozen started_at
# 3. Drive MOCK_LLM=1 pipeline to mint turns + tool_calls
```

**Outliers pattern (planted at fixed seed indices)** (CRM `orders.py` L21-28 status distribution; RESEARCH §"Example 3" L1086-1091):
```python
# Outlier planting — explicit indices per docstring
if i == 4:    scenario = SCENARIO_CANCEL_NONEXISTENT
elif i == 7:  scenario = SCENARIO_LONG_MULTI_TURN
elif i == 12: scenario = SCENARIO_ATTACHMENT
elif i == 17: scenario, jitter_ms = SCENARIO_SLOW_TOOL, 2000
elif i == 23: scenario = SCENARIO_RETURN_INITIATE
elif i % 3 == 0: scenario = SCENARIO_SEARCH_PRODUCT
```

**Module docstring shape** (CRM `run.py` L1-15 — block-style with `D-NN` decision anchors):
- Title line
- Decision anchors (`D-01 IDEMPOTENCY`, `D-02 OUTLIERS`, `D-03 TIME DISTRIBUTION`, `D-04 DEPENDENCY ORDER`)
- Cross-references (`Pitfall #17`, `Additive Pitfall A`)
- Security note (no plaintext logging)

**Subcommand wiring** (`services/backend/app/seed/run.py` L47-71):
Add `conversations` arm to the existing `if subcommand == "admin"` dispatcher. Use the local-import pattern from `_run_agents` (L93-119) to avoid future import-cycle risk.

**Anti-patterns to avoid (per CLAUDE.md + Pitfalls):**
- `uuid.uuid4()` for conversation IDs (breaks determinism — CRM `customers.py` L29-32 explicitly warns "uuid.uuid4 is cryptographically random and ignores random.seed").
- `Dict[str, Any]` in seed-time data shapes (CLAUDE.md tool-input invariant).
- Forgetting `SINGLE_TENANT_ORG_ID` on every row (ADR 0001).
- Faker-only seeding (CRM Additive Pitfall A — `random.choices`/`random.sample` drift).

---

### `services/backend/app/mock_llm/streamer.py` (service, event-driven async stream)

**Analog:** `services/backend/app/agents/hooks.py` L174+ (`PersistRunHooks` — uses same Agents SDK `RunHooks[T]` interface; defines `on_agent_start`, `on_llm_end`, `on_handoff`, `on_agent_end`, `on_tool_start`, `on_tool_end`).

**RunHooks callback surface to invoke** (analog hooks.py L197, L236, L260, L282, L361, L414):
```python
# These six methods are the hook callbacks PersistRunHooks listens for.
# The fake MUST invoke them at the right moments (Pitfall #3 in RESEARCH).
await self._hooks.on_agent_start(self._agent_context, agent=triage_agent)
await self._hooks.on_tool_start(self._agent_context, agent=triage_agent, tool=tool)
await self._hooks.on_tool_end(self._agent_context, agent=triage_agent, tool=tool, result=result)
await self._hooks.on_agent_end(self._agent_context, agent=triage_agent, output=text)
```

**Module docstring posture** (analog hooks.py L1-45):
- "Per CLAUDE.md ..." citations explicit at the top
- D-anchor cross-references throughout
- The fake's docstring must explicitly state "NOT a wrapper" (call out CLAUDE.md compliance — single conditional at call site).

**`__future__` + dataclass + slots pattern** (RESEARCH §Pattern 4 L523-555):
```python
from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class MockScenario:
    name: str
    user_text: str
    tool_calls: tuple[tuple[str, dict[str, Any], dict[str, Any]], ...]
    assistant_text: str
    duration_jitter_ms: int = 0
```

**`asyncio.sleep` pacing** — see RESEARCH §Pattern 4 L537 (`DELTA_INTERVAL_S = 0.05`) and L575 (`asyncio.sleep(DELTA_INTERVAL_S * 4)` for the 200ms tool-call latency target in `TOOL_BUCKETS` — see `app/obs/metrics.py:23` `TOOL_BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)`).

**Anti-patterns to avoid (per CLAUDE.md):**
- `class MockRunner(Runner): ...` (subclassing Agents SDK is wrapping; CLAUDE.md forbids).
- `class IRunStreamed: ...` interface (no `BaseAgent`/`IFoo` patterns per CLAUDE.md).
- Skipping `on_tool_start`/`on_tool_end` (RESEARCH Pitfall #3: empty `turns` table after seed).

---

### `services/backend/app/mock_llm/scenarios.py` (data module, static fixtures)

**Analog:** `services/crm/app/seed/orders.py` L7-28 (deterministic data + planted outliers + explicit constant tables).

**Module shape:**
```python
"""Scenarios for MOCK_LLM=1 mode — POL-01 + TEST-04 dual purpose.

Each scenario is a MockScenario tuple consumed by:
- conversations.py seeder (POL-01) — seeded by index
- mock_run_streamed._infer_scenario (TEST-04) — picked by user-text keyword

Locale: Ukrainian (matches mono-agent demo persona).
"""
from app.mock_llm.streamer import MockScenario

SCENARIO_ORDER_STATUS = MockScenario(
    name="order_status",
    user_text="Де мій останній заказ?",
    tool_calls=(("get_order_status", {"order_id": "ORD-1042"}, {...}),),
    assistant_text="Ваш заказ ORD-1042 вже відправлено...",
)
# ... SCENARIO_SEARCH_PRODUCT, SCENARIO_CANCEL_NONEXISTENT, etc.
```

**Constant-table pattern** (CRM `orders.py` L21-28 `STATUS_DISTRIBUTION` is the role analog).

---

### `services/crm/app/main.py` (controller, request-response — EDIT)

**Analog:** `services/backend/app/main.py:198-206` (`register_metrics(app)` mount).

**Excerpt to mirror** (backend main.py L198-206):
```python
# Mount /metrics + Instrumentator (Plan 07 register_metrics).
# MUST run at module level (before any request is served) — Starlette raises
# `RuntimeError: Cannot add middleware after an application has started` if
# Instrumentator().instrument(app) (which calls app.add_middleware()) is
# invoked from inside the lifespan startup.
register_metrics(app)
```

**Target edit** (CRM main.py — after L52 `app = FastAPI(...)`, BEFORE the router includes):
```python
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="AgentKit CRM", lifespan=lifespan)

# TOOL-01 — stock HTTP collectors (request count, duration, in-progress).
# Custom CRM collectors out of scope (CONTEXT.md "Claude's Discretion" §"CRM /metrics").
# MUST run at module level — same Starlette constraint as backend/main.py:198.
Instrumentator().instrument(app).expose(app, include_in_schema=False)
```

**Critical ordering** (matches backend L198-206 → L218 → L230 sequence): Instrumentator BEFORE any middleware. CRM today has no CORS middleware, but the rule still applies for future-proofing.

**Anti-patterns to avoid:**
- Wrapping Instrumentator in a custom class (it's a vendor extension, leave as-is).
- Custom CRM collectors (CONTEXT.md explicitly defers them out of scope for v1).
- Mounting from inside `lifespan` (Starlette raises after startup).

---

### `services/backend/app/chatkit/server.py` (controller, streaming — EDIT @ L479)

**Analog:** self (the single existing Runner.run_streamed call site).

**Existing code at L477-490:**
```python
hooks = PersistRunHooks(context)
try:
    result = Runner.run_streamed(
        triage_agent,
        input_items,
        context=agent_context,
        run_config=RunConfig(
            model_settings=ModelSettings(temperature=0.0),
            handoff_input_filter=handoff_filters.remove_all_tools,
            nest_handoff_history=True,  # D-07 — verified present in 0.15.x
        ),
        hooks=hooks,
        max_turns=MAX_TURNS_PER_RUN,
    )
```

**Target replacement** (RESEARCH §Pattern 4 L460-486):
```python
hooks = PersistRunHooks(context)
try:
    if settings.mock_llm:
        # MOCK_LLM=1 — deterministic-pacing fake; same return-shape contract.
        # No subclassing (CLAUDE.md) — pure function returning .stream_events() iterator.
        from app.mock_llm.streamer import mock_run_streamed
        result = mock_run_streamed(
            triage_agent,
            input_items,
            context=agent_context,
            run_config=RunConfig(...same as below...),
            hooks=hooks,
            max_turns=MAX_TURNS_PER_RUN,
        )
    else:
        result = Runner.run_streamed(
            triage_agent,
            input_items,
            context=agent_context,
            run_config=RunConfig(
                model_settings=ModelSettings(temperature=0.0),
                handoff_input_filter=handoff_filters.remove_all_tools,
                nest_handoff_history=True,
            ),
            hooks=hooks,
            max_turns=MAX_TURNS_PER_RUN,
        )
```

**Critical invariants:**
- The `if/else` is a single conditional — NOT a wrapper class (CLAUDE.md).
- `hooks=hooks` is passed in BOTH branches (RESEARCH Pitfall #3 — bypassing PersistRunHooks empties the turns table).
- All downstream code (L491-547) is unchanged — `result.stream_events()`, `result.new_items`, `result.context_wrapper.usage` must all be supplied by `MockRunResultStreaming`.

---

### `services/backend/app/settings.py` (config, startup-validate — EDIT)

**Analog:** self at L130-154 (existing `_refuse_dev_defaults_in_production` validator).

**Existing pattern** (L130-154):
```python
@model_validator(mode="after")
def _refuse_dev_defaults_in_production(self) -> Settings:
    if self.environment != "production":
        return self
    violations: list[str] = []
    for field_name, dev_default in _DEV_DEFAULTS.items():
        attr = getattr(self, field_name)
        value = attr.get_secret_value()
        if value == dev_default:
            violations.append(field_name.upper())
    if violations:
        raise ValueError(
            f"Refusing to start: ENVIRONMENT=production with dev defaults still set "
            f"for: {', '.join(sorted(violations))}. "
            f"Rotate per FORK_CHECKLIST §2 (vim .env && make seed-admin)."
        )
    return self
```

**Target additions:**

1. Add field (after L77 `openai_api_key`):
```python
# ---- Mock-LLM mode (Phase 8 — TEST-04 + POL-01) ----
mock_llm: bool = False   # MOCK_LLM=1 enables deterministic-pacing fake
```

2. Extend the validator to refuse `mock_llm=True AND environment=production`:
```python
@model_validator(mode="after")
def _refuse_dev_defaults_in_production(self) -> Settings:
    if self.environment != "production":
        return self
    violations: list[str] = []
    for field_name, dev_default in _DEV_DEFAULTS.items():
        ...
    # Phase 8 BEND-08 extension: MOCK_LLM=1 in production is a guaranteed footgun
    # (silent demo-data path). RESEARCH §"Security Domain" recommendation.
    if self.mock_llm:
        violations.append("MOCK_LLM")
    if violations:
        raise ValueError(...)
    return self
```

**Anti-patterns to avoid:**
- Adding GRAFANA_ADMIN_PASSWORD to `_DEV_DEFAULTS` (RESEARCH §"Security Domain" L1340-1346: Grafana is internal-only behind compose; FORK_CHECKLIST §2 covers rotation. The settings docstring L18-19 explicitly states "Phase 8 keeps GRAFANA_ADMIN_PASSWORD out of this dict — Grafana provisioning owns that gate.").
- Substring matching (D-07 — exact string only).

---

### `docker-compose.yml` (config, compose — EDIT)

**Analog:** self (existing `services:` block at L18-100; `networks:` at L14-16; `volumes:` at L102-104).

**Network topology pattern** (existing L63-65 backend; L76-78 crm — every service that talks to data joins both `app` and `data`):
```yaml
networks:
  - app
  - data
```
**Apply to:** `prometheus` and `grafana` (RESEARCH Pitfall #5 — Grafana ↔ Prometheus needs `data` for service-DNS; `app` for browser :3000 access).

**Healthcheck pattern** (existing L32-37 postgres):
```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 30s   # Pitfall E
```
**Apply to:** prometheus + grafana per RESEARCH §"Example 1" L918-922, L942-946.

**Service-block additions** (append to L100 — full block in RESEARCH §"Example 1" L900-953):
```yaml
  prometheus:
    image: prom/prometheus:v3.0.1   # verify with `docker pull` before commit
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.retention.time=7d'  # matches dashboard default range (D-02)
    volumes:
      - ./infra/prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus_data:/prometheus
    ports: ["9090:9090"]
    networks: [app, data]
    healthcheck: {...}

  grafana:
    image: grafana/grafana-oss:11.4.0
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD}
      GF_USERS_ALLOW_SIGN_UP: 'false'
      GF_AUTH_ANONYMOUS_ENABLED: 'false'
    volumes:
      - ./infra/grafana/provisioning:/etc/grafana/provisioning:ro
      - ./infra/grafana/dashboards:/etc/grafana/dashboards:ro
      - grafana_data:/var/lib/grafana
    depends_on:
      prometheus: { condition: service_healthy }
    ports: ["3000:3000"]
    networks: [app, data]
    healthcheck: {...}

volumes:
  pg_data:
  backend_attachments:
  prometheus_data:    # NEW
  grafana_data:       # NEW
```

**Cross-fork invariant:** Verify `make verify-seam` (Makefile L177-188 sed-based CRM removal) still passes after these additions. The seam test scrapes `crm:` service blocks; new services must not match that pattern.

---

### `docker-compose.override.yml` (config, dev-only — EDIT)

**Analog:** self (existing backend volume list at L8-13; crm volume list at L22-26).

**Existing backend volumes pattern** (L8-13):
```yaml
volumes:
  - ./services/backend/app:/app/app
  - ./services/backend/tests:/app/tests
  - ./services/backend/pyproject.toml:/app/pyproject.toml
  - ./services/backend/uv.lock:/app/uv.lock
  - backend_attachments:/app/runtime_attachments
```

**Target edit** (RESEARCH §"Example 2" L967):
```yaml
volumes:
  - ./services/backend/app:/app/app
  - ./services/backend/tests:/app/tests
  - ./services/backend/pyproject.toml:/app/pyproject.toml
  - ./services/backend/uv.lock:/app/uv.lock
  - ./services/backend/alembic:/app/alembic   # NEW — D-04 papercut #1
  - backend_attachments:/app/runtime_attachments
```
**Same shape for crm:** add `./services/crm/alembic:/app/alembic` to L22-26.

**Anti-pattern to avoid:**
- Bind-mounting the entire `services/backend/` directory (Open Question 3 in RESEARCH L1224-1227 explores this; if it shadows `.venv`, ship `make sync-deps` instead).

---

### `Makefile` (automation, shell — EDIT)

**Analog:** self (existing sectioned `##@` targets; L136-140 stubs `test-integration` and `e2e` that Phase 8 fills).

**Section/header pattern** (Makefile L24, L70, L142):
```
##@ Lifecycle
##@ Quality
##@ Data
```

**Container-prereq guard pattern** (L114-115, L122-123, L149-150 — repeated throughout):
```makefile
target: ## docstring on same line — `make help` parses this
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run <cmd>
```

**Specific targets to add** (RESEARCH §"Example 4" L1138-1174 + §"Pitfall 7" L884-891):

```makefile
##@ Quality (extend)

test-integration: ## TEST-02 — Backend integration tests against real Postgres + CRM
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	@docker compose ps -q crm 2>/dev/null | grep -q . || \
	 (echo "ERROR: crm container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run pytest tests/integration -x

e2e: ## TEST-04 — Playwright E2E suite (Chromium; MOCK_LLM=1 backend)
	docker compose up -d --wait        # Compose v2.18+ blocks on healthchecks (RESEARCH Pitfall #7)
	cd e2e && uv run pytest -x

##@ Observability (NEW section)

grafana: ## TOOL-05 — Open Grafana dashboard in default browser
	@docker compose ps -q grafana 2>/dev/null | grep -q . || \
	 (echo "ERROR: grafana container is not running. Run 'make demo' first." && exit 1)
	@if command -v open >/dev/null 2>&1; then open http://localhost:3000/dashboards; \
	 elif command -v xdg-open >/dev/null 2>&1; then xdg-open http://localhost:3000/dashboards; \
	 else echo "Visit http://localhost:3000/dashboards manually"; fi

sync-deps: ## D-04 papercut #2 — restart backend then re-sync dev extras (macOS overlay-fs workaround)
	docker compose restart backend
	@sleep 2
	docker compose exec -T backend uv sync --frozen --extra dev

##@ Data (extend)

seed-conversations: migrate-backend ## POL-01/02 — seed 55 demo conversations via MOCK_LLM=1 (idempotent)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T -e MOCK_LLM=1 backend uv run python -m app.seed.run conversations

# Extend existing target:
seed: seed-crm seed-admin seed-agents seed-conversations  ## Seed all services with demo data
```

**Anti-patterns to avoid (per Makefile L11 + Pitfall #22):**
- Forgetting the `## docstring` (Makefile L20-22 `make help` parses these).
- Missing `-T` flag on `docker compose exec` (Makefile L8 — Pitfall B; loses TTY in CI).
- Long shell scripts inline (offload to `services/backend/scripts/<name>.sh` if > 5 lines).

---

### `services/backend/pyproject.toml` (config, deps — EDIT)

**Analog:** self at L33-46 (existing `[project.optional-dependencies] dev` block) + `services/crm/pyproject.toml` L21 (faker runtime precedent) + L37 (polyfactory dev precedent).

**Target additions** (RESEARCH L146-160):

```toml
# [project] dependencies — add (faker matches CRM precedent; see Open Question 4)
"faker>=40,<41",                      # POL-01 uk_UA seed; runtime so `make seed-conversations` works after `make demo`

# [project.optional-dependencies] dev — add
"polyfactory>=2.22,<4",
"pytest-recording>=0.13",
"vcrpy>=7,<8",
```

**Mypy override pattern** (existing L77-79):
```toml
[[tool.mypy.overrides]]
module = ["asyncpg.*", "alembic.*", "prometheus_fastapi_instrumentator.*", "filetype.*"]
ignore_missing_imports = true
```
**Extend with** (libraries lacking py.typed): `polyfactory.*`, `vcr.*`, `faker.*` (TBD — verify each at plan time before adding).

---

### `services/crm/pyproject.toml` (config, deps — EDIT)

**Analog:** self at L6-22 + backend `pyproject.toml` L18 (Instrumentator pinned at `>=7`).

**Target addition** (RESEARCH L162-167):
```toml
[project]
dependencies = [
  # ... existing ...
  "prometheus-fastapi-instrumentator>=7.1,<8",   # TOOL-01 — mirrors backend pin (D-07 lockstep)
]
```

---

### `e2e/pyproject.toml` (config, new Python project — NEW)

**Analog:** `services/backend/pyproject.toml` (subset — same uv-managed shape, fewer deps).

**Target shape** (RESEARCH L169-179):
```toml
[project]
name = "agentkit-e2e"
version = "0.1.0"
requires-python = ">=3.13,<3.14"
dependencies = [
  "pytest>=8",
  "pytest-asyncio>=1.3",
  "pytest-playwright==0.7.2",
  "playwright==1.59.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["."]
```

**Anti-pattern to avoid:** Putting playwright/chromium in `services/backend/pyproject.toml` (drags ~280MB Chromium into every `make test-backend` container).

---

### `services/backend/tests/cassettes/conftest.py` (test fixture, request-response — NEW)

**Analog:** `services/backend/tests/conftest.py` L1-50 (existing session-scoped fixture shape).

**Required fixtures** (RESEARCH §Pattern 5 L633-678 — copy verbatim):
```python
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
        "filter_query_parameters": [("api_key", "REDACTED")],
        "record_mode": "once",
        "match_on": ["method", "scheme", "host", "port", "path", "query"],
    }

@pytest.fixture(autouse=True, scope="module")
def _enforce_redaction_on_commit(vcr_config):
    """Sanity-check assertion: a future contributor accidentally removing the
    filter would trigger this on every cassette test run."""
    headers = vcr_config.get("filter_headers", [])
    assert any(
        (isinstance(h, tuple) and h[0] == "authorization") or h == "authorization"
        for h in headers
    ), "vcr_config must redact 'authorization' header before commit"
```

**Critical:** Place in `tests/cassettes/conftest.py` NOT `tests/conftest.py` — pytest fixture-scoping ensures the redaction applies only to cassette tests, but the safety belt assertion fires module-scope.

**Anti-patterns to avoid (RESEARCH Pitfall #19 + §"Pitfall 1"):**
- Placing `vcr_config` in a test module instead of conftest.py (too easy to miss).
- Committing a cassette without verifying `authorization: REDACTED` via grep first.
- Using `pytest-vcr` (older; no default redaction) instead of `pytest-recording`.

---

### `services/backend/tests/integration/conftest.py` (test fixture — NEW)

**Analog:** `services/backend/tests/conftest.py` (the existing unit-test fixtures — extends with compose-Postgres + CRM bindings).

**Pattern to extend:** Reuse the existing `httpx.AsyncClient(transport=ASGITransport(app=app))` fixture shape from `tests/conftest.py` L39, then override the DB URL to point at `backend_database_url` (not `backend_test_database_url`) since integration tests run inside the live backend container against the live Postgres.

**Anti-patterns to avoid:**
- Using testcontainers-python (RESEARCH L750-751 + L765 — duplicate Postgres lifecycle).
- Bypassing existing `Base.metadata.create_all` shape — integration tests should run AFTER `make migrate-backend` so they see the real schema.

---

### `services/backend/tests/integration/test_seed_conversations.py` (test integration — NEW)

**Analog:** `services/backend/tests/test_seed_agents.py` (mirrors the idempotency check shape: count before/after re-run).

**Target assertion shape:**
```python
async def test_count_at_least_50(db_session):
    # Run after `make seed-conversations`
    count = await db_session.scalar(select(func.count(Conversation.id)))
    assert count >= 50

async def test_idempotent(db_session):
    # Re-run seeder; count should not change
    before = await db_session.scalar(select(func.count(Conversation.id)))
    await upsert_demo_conversations(db_session)
    await db_session.commit()
    after = await db_session.scalar(select(func.count(Conversation.id)))
    assert before == after
```

---

### `services/backend/tests/integration/test_mock_llm_streamer.py` (test integration — NEW)

**Analog:** `services/backend/tests/test_persist_run_hooks_lifecycle.py` (verifies all 6 hook callbacks fired in the right order with right args).

**Critical assertion** (RESEARCH Pitfall #3 — the empty-turns-table failure mode):
```python
async def test_mock_run_streamed_invokes_all_hooks(db_session, agent_context):
    hook_calls = []
    spy_hooks = SpyRunHooks(parent=PersistRunHooks(...), log=hook_calls)
    result = mock_run_streamed(triage_agent, [...], hooks=spy_hooks, ...)
    async for event in result.stream_events():
        pass
    assert "on_agent_start" in hook_calls
    assert "on_tool_start" in hook_calls    # if scenario has tool_calls
    assert "on_tool_end" in hook_calls
    assert "on_agent_end" in hook_calls
    # Persistence side-effect:
    assert await db_session.scalar(select(func.count(Turn.id))) >= 1
```

---

### `services/backend/tests/foundation/test_grafana_dashboard_panels.py` (test unit — NEW)

**Analog:** `services/backend/tests/test_models_catalog.py` (JSON-parse + assertion shape).

**Target assertions** (RESEARCH §"Phase Requirements → Test Map" L1282-1283):
```python
def test_dashboard_has_at_least_9_panels():
    with open("infra/grafana/dashboards/agentkit-overview.json") as f:
        dash = json.load(f)
    panels = [p for p in dash["panels"] if p["type"] != "row"]
    assert len(panels) >= 9, f"Expected >=9 panels per TOOL-03, got {len(panels)}"

def test_every_panel_has_no_value():
    """TOOL-04 — D-02 LOCKED: per-panel noValue config for cold-start empty state."""
    with open("infra/grafana/dashboards/agentkit-overview.json") as f:
        dash = json.load(f)
    for panel in dash["panels"]:
        if panel["type"] == "row":
            continue
        no_value = panel.get("fieldConfig", {}).get("defaults", {}).get("noValue")
        assert no_value, f"Panel {panel['title']!r} missing noValue config"
```

---

### `services/crm/tests/test_metrics_endpoint.py` (test unit — NEW)

**Analog:** `services/crm/tests/test_health.py` (same `/health`-style endpoint test with TestClient).

**Target shape:**
```python
async def test_metrics_endpoint_exposes_prometheus_format(client):
    resp = await client.get("/metrics")
    assert resp.status_code == 200
    assert "text/plain" in resp.headers["content-type"]
    # Stock Instrumentator collectors:
    assert "http_requests_total" in resp.text or "http_request_duration" in resp.text
```

---

### `services/user-frontend/src/components/__tests__/PreChatNameScreen.test.tsx` + `Home.test.tsx` (test FE — NEW)

**Analog:** `services/user-frontend/src/components/__tests__/ChatKitErrorFallback.test.tsx` (exact shape — Vitest + RTL + describe/it).

**Imports pattern** (analog L1-4):
```typescript
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import PreChatNameScreen from "../PreChatNameScreen";
```

**Test shape** (analog L6-27 — three test cases: copy verbatim, accessibility role, interaction handler):
```typescript
describe("PreChatNameScreen", () => {
  it("renders the pre-chat name input", () => { ... });
  it("has accessible label for the name input", () => { ... });
  it("calls onSubmit with the entered name", async () => { ... });
});
```

---

### `e2e/test_happy_path.py` (test E2E — NEW)

**Analog:** `services/backend/tests/test_phase_7_3_identity_e2e.py` (same end-to-end identity flow; HTTP-side analog of what Playwright does browser-side).

**Test shape** (RESEARCH §"Pattern 6" L711-740 + Pitfall #20 mitigation):
```python
async def test_user_asks_order_and_admin_sees_conversation(page, context):
    # 1. Pre-chat name screen
    await page.goto("http://localhost:5173")
    await page.locator('[data-testid="prechat-name-input"]').fill("Оксана")
    await page.locator('[data-testid="prechat-submit"]').click()
    # 2. Wait for ChatKit panel mount (skeleton → ChatKit DOM)
    await expect(page.locator('[data-testid="chatkit-panel-ready"]')).toBeVisible()
    # 3. Send a message
    await page.locator('[data-testid="chatkit-input"]').fill("Де мій останній заказ?")
    await page.keyboard.press("Enter")
    # 4. Completion-signal assertion (Pitfall #20 — NO waitForTimeout)
    assistant_msg = page.locator('[data-role="assistant"]').last
    await expect(assistant_msg).toHaveAttribute("data-status", "complete", timeout=10_000)
    # 5. Admin sees conversation
    admin_page = await context.new_page()
    await admin_page.goto("http://localhost:5174")
    # ... admin login + conv-row click + turn detail assertion ...
```

**Anti-patterns to avoid (Pitfall #20):**
- `page.waitForTimeout(N)` anywhere.
- Partial-text assertions during streaming.
- Hard-coded sleeps in lieu of `expect(...).toHaveAttribute(...)` which auto-waits.

**Open Question 1 (RESEARCH L1214-1217):** Verify the actual ChatKit DOM signal at plan time. If `data-status` doesn't exist, add a thin wrapper in `services/user-frontend/src/components/ChatKitPanel.tsx` listening to ChatKit's completion event.

---

### `infra/prometheus/prometheus.yml` (config, scrape — NEW)

**Analog:** none in-repo (greenfield). Use RESEARCH §"Pattern 2" L387-411 verbatim:
```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: backend
    metrics_path: /metrics
    static_configs:
      - targets: ['backend:8000']
        labels: { service: backend }

  - job_name: crm
    metrics_path: /metrics
    static_configs:
      - targets: ['crm:8000']
        labels: { service: crm }
```

**Critical:** CRM container internal port is `8000` (not `8001`). `8001` is the host-published port (docker-compose.yml L75 `"8001:8000"`). Use service-DNS port `8000`.

---

### `infra/grafana/provisioning/datasources/datasource.yml` (config, provisioning — NEW)

**Analog:** none in-repo (greenfield). Use RESEARCH §"Pattern 1" L319-342 verbatim.

**Critical (per RESEARCH Open Q#2 L1219-1222):** Provision BOTH Prometheus (for 7d-retention ops metrics) AND Postgres (for 30d Postgres-backed admin-mirror panels) datasources.

```yaml
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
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

---

### `infra/grafana/provisioning/dashboards/dashboard.yml` (config, provisioning — NEW)

**Analog:** none in-repo (greenfield). Use RESEARCH §"Pattern 1" L347-360:
```yaml
apiVersion: 1
providers:
  - name: agentkit-default
    orgId: 1
    folder: ''
    type: file
    disableDeletion: true
    allowUiUpdates: false     # CRITICAL — D-02 + Pitfall #18: dashboards are JSON-as-code
    editable: false           # CRITICAL — read-only in UI
    updateIntervalSeconds: 30
    options:
      path: /etc/grafana/dashboards
      foldersFromFilesStructure: false
```

**Anti-pattern (RESEARCH §"Anti-Patterns to Avoid" L746-747):** `allowUiUpdates: true` — Grafana overwrites the file on UI saves; committed JSON drifts silently.

---

### `infra/grafana/dashboards/agentkit-overview.json` (config, dashboard JSON — NEW)

**Analog:** none in-repo (greenfield). Build per D-01 (5 admin-mirror panels + 5 ops panels + KPI strip = ~9-11 total) + D-02 (`noValue` + custom message every panel) + D-03 (`agent` dimension on every relevant panel).

**Panel checklist per RESEARCH §"Phase Requirements" + D-01:**

Admin-mirror panels:
1. Volume (conversations / day) — Postgres datasource (30d back-data)
2. Latency p50/p95 (by agent) — Prometheus `ai_turn_duration_seconds` (D-03 — `agent` label)
3. Tool-usage breakdown (by tool/status) — Prometheus `tool_calls_total{tool, status}`
4. Duration / messages distribution — Postgres
5. KPI strip — Prometheus counters

Ops panels:
6. Per-service uptime — Prometheus `up{service}`
7. HTTP request rate (by route) — Instrumentator stock collectors
8. 4xx/5xx error rate — Instrumentator stock collectors
9. DB-pool gauge — Prometheus `db_pool_in_use`
10. AI-turn duration histogram — Prometheus `ai_turn_duration_seconds`

**Existing collectors to reference** (`services/backend/app/obs/metrics.py:23-100`):
- `ai_turn_duration_seconds` (labels: `agent`)
- `ai_tool_call_duration_seconds` (labels: `tool`, `status`)
- `conversations_total`
- `turns_total` (labels: `agent`)
- `tool_calls_total` (labels: `tool`, `status`)
- `db_pool_in_use`
- `bus_events_dropped_total`
- `phase74_*` x5 (replay-store + cap-path observability)
- `TURN_BUCKETS = (0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 60.0)` — DO NOT change without coordinating dashboard JSON
- `TOOL_BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)`

**Default time range:** `from=now-7d`, `to=now` per D-02.

**Per-panel `noValue` shape** (Grafana 11+ standard):
```json
"fieldConfig": {
  "defaults": {
    "noValue": "No conversations in this window — try the demo flow"
  }
}
```

---

### `docs/DEMO.md` (docs, walkthrough — NEW)

**Analog:** `docs/adr/0001-org-id-convention.md` (only existing markdown convention doc; gives the docstring/section style).

**Target shape** (CONTEXT.md "Claude's Discretion" §"FORK_CHECKLIST + DEMO.md narrative" L66-73 — 5 scenes, ~3-5 min walkthrough):
```markdown
# AgentKit Scaffold — Demo Walkthrough

**Audience:** Sales engineer / prospective client
**Duration:** 3-5 minutes
**Prerequisites:** `make demo` complete; all containers healthy

## Scene 1 (~30s) — User side
[Ukrainian customer asks about a product]

## Scene 2 (~60s) — Tool flow
[Buy → status check → cancel a non-existent order (deviation #1: handled gracefully)]

## Scene 3 (~30s) — Admin panel
[Conversations list → click into live conversation → expand turn for tool-call metadata + token usage]

## Scene 4 (~30s) — Grafana
[Populated dashboard; point at the ops row]

> **Mono-agent today; commercial forks enable multi-agent handoff via seeded `agent_configs`.**

## Scene 5 (~30s) — Wrap
[Show FORK_CHECKLIST.md; mention "one hour of work to go from demo to commercial deployment"]
```

**Anti-pattern:** Don't recreate FORK_CHECKLIST content; link to it.

---

### `docs/DOCKER-TROUBLESHOOTING.md` (docs, operator — NEW)

**Analog:** `docs/branching.md` (operator-facing markdown). Use simple `## Problem` / `## Workaround` format.

**Target content** (CONTEXT.md D-04 — both papercuts):
1. **Papercut 1 — alembic-versions/host out-of-sync** — fixed in `docker-compose.override.yml`; this doc describes the historical issue for fork operators who may run into it differently.
2. **Papercut 2 — macOS overlay-fs pyproject.toml inode race** — workaround: `make sync-deps` (Makefile section).

---

### `docs/DEMO-DEVIATIONS.md` (docs, checklist — NEW)

**Analog:** `FORK_CHECKLIST.md` (checklist shape; `- [ ]` bullets).

**Target content** (CONTEXT.md Discretion §"Layered test + deviation strategy" — 5 manual scenarios; first 2 are codified as Playwright tests):
- [ ] Empty conversation list pre-seed (codified — `e2e/test_deviation_empty_conv_list.py`)
- [ ] CRM down during a tool call (codified — `e2e/test_deviation_crm_down.py`)
- [ ] OpenAI 5xx during a turn (manual)
- [ ] WebSocket dropped mid-stream (manual)
- [ ] Cancelled-order-that-doesn't-exist (manual; planted at seed index 4)
- [ ] Very-long conversation overflow (manual)
- [ ] Attachment with broken MIME (manual)

---

### `docs/testing/llm-mocking.md` (docs, strategy — EDIT/EXPAND)

**Analog:** self (the existing Phase 1 stub at L1-92).

**Expansion target:** Replace L86-92 ("Phase 1's contract") with the concrete Phase 8 implementations:
- L18-29 Layer 1 — link to `services/backend/tests/conftest.py` actual mock fixture
- L30-39 Layer 2 — link to `services/backend/tests/test_tool_schemas.py` actual test
- L41-56 Layer 3 — link to `services/backend/tests/cassettes/` with redaction fixture
- L58-68 Layer 4 — link to `make test-smoke` target (if added)
- Plus a NEW §5 on `MOCK_LLM=1` env-mode (dual-purpose: Playwright + seed)
- Plus install commands (RESEARCH L1327-1330): `cd e2e && uv sync && uv run playwright install chromium`

---

### `FORK_CHECKLIST.md` (docs, checklist — EDIT)

**Analog:** self (existing 5-section shape).

**Target edits** (CONTEXT.md Discretion §"FORK_CHECKLIST"):
1. **L48** — Replace `<!-- TODO: Phase 3 wires the check; FORK_CHECKLIST cites the exact env var → check mapping after Phase 3 -->` with the actual `_DEV_DEFAULTS` field list from `services/backend/app/settings.py:45-51`:
   ```markdown
   - [ ] Verify: with `ENVIRONMENT=production` set, the backend startup check fails
         loudly if any of `JWT_SECRET`, `ADMIN_PASSWORD`, `OPENAI_API_KEY`,
         `CHATKIT_DOMAIN_KEY`, `USER_SESSION_SECRET`, or `MOCK_LLM=1` still equals
         the dev default (`app/settings.py::_refuse_dev_defaults_in_production`).
   ```

2. **L63** — Replace `<!-- TODO: Phase 8 — list specific tables to truncate alongside the actual seed scripts. -->` with the concrete table list:
   ```markdown
   - [ ] Truncate post-fork: `conversations`, `turns`, `tool_calls`, `run_items`,
         `chatkit_threads`, `chatkit_items`, `chatkit_attachments`, `agent_configs`;
         plus CRM-side `customers`, `orders`, `order_items`, `returns`, `products`
         (if CRM is retained).
   ```

3. **L100-101** — Replace `<!-- TODO: Phase 7 — list exact files to edit. -->` with:
   ```markdown
   - [ ] **Theme tokens** — `services/user-frontend/src/index.css` + `tailwind.config.*`;
         `services/admin-frontend/src/index.css` + `tailwind.config.*`; lucide accent values
         per `docs/dark-mode-walkthrough.md`.
   ```

4. **Add §6 (Grafana ops callout)** — CONTEXT.md D-04 + RESEARCH §"Security Domain":
   ```markdown
   ## 6. Grafana / ops dashboard

   - [ ] Rotate `GRAFANA_ADMIN_PASSWORD` (covered in §2 — call out separately for ops).
   - [ ] Decide on dashboard scope: the demo by-agent panels populate automatically when
         a fork re-enables multi-agent handoff (no JSON edits required).
   - [ ] Review compose-published ports for production (close `9090:9090` Prometheus
         + `3000:3000` Grafana to the public internet if needed).
   ```

---

### `.env.example` (config, env — EDIT)

**Analog:** self (existing `[Phase 8]` block at L68-71, `MOCK_LLM=0` at L77).

**Target additions** (RESEARCH §"Runtime State Inventory" L781):
```
# [Phase 8] Prometheus retention (optional; defaults to compose --storage.tsdb.retention.time=7d).
# Forks that want a longer retention window override here.
PROMETHEUS_RETENTION=7d
```

**Anti-pattern (per CLAUDE.md):** Adding configuration outside `.env` (the convention says `.env` is the only config source).

---

## Shared Patterns

### Authentication / Authorization gate

**Source:** `services/backend/app/settings.py:130-154` (`_refuse_dev_defaults_in_production`)
**Apply to:** Phase 8 extends this gate with `mock_llm` field; no new auth surface introduced.

```python
@model_validator(mode="after")
def _refuse_dev_defaults_in_production(self) -> Settings:
    if self.environment != "production":
        return self
    violations: list[str] = []
    for field_name, dev_default in _DEV_DEFAULTS.items():
        ...
    if violations:
        raise ValueError(
            f"Refusing to start: ENVIRONMENT=production with dev defaults still set "
            f"for: {', '.join(sorted(violations))}. "
            f"Rotate per FORK_CHECKLIST §2 (vim .env && make seed-admin)."
        )
    return self
```

### Engine + sessionmaker bootstrap for seed CLIs

**Source:** `services/backend/app/seed/run.py:74-90` (`_run_admin`)
**Apply to:** `_run_conversations` arm in `seed/run.py` and any new seed dispatcher.

```python
engine = create_async_engine(str(settings.backend_database_url))
sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
try:
    async with sessionmaker() as session:
        await <upsert_function>(session)
        await session.commit()
finally:
    try:
        await engine.dispose()
    except Exception as exc:  # noqa: BLE001
        print(f"[<seed-name>] warning: engine.dispose() failed: {exc!r}")
```

### `SINGLE_TENANT_ORG_ID` invariant (ADR 0001)

**Source:** `services/backend/app/persistence/base.py` (`SINGLE_TENANT_ORG_ID` constant) — every persistence model carries `org_id` (or has a column default).
**Apply to:** Every new seed-time row in `conversations.py` MUST set `org_id=SINGLE_TENANT_ORG_ID` (or rely on column default).

### Container-prereq guard for Make targets

**Source:** `Makefile:114-115, 122-123, 149-150` (repeated pattern).
**Apply to:** Every new Make target that runs `docker compose exec`.

```makefile
target: ## docstring
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run <cmd>
```

### Determinism for Faker-driven seeds (Additive Pitfall A)

**Source:** `services/crm/app/seed/run.py:40-43`.
**Apply to:** `services/backend/app/seed/conversations.py` — ALL THREE seed calls verbatim. Faker-only seeding lets `random.choices` / `random.sample` drift between runs.

```python
fake = Faker(["uk_UA"])
Faker.seed(SEED)            # global class seed
fake.seed_instance(SEED)    # instance seed
random.seed(SEED)           # stdlib random (downstream generators)
```

### CLAUDE.md "Don't wrap ChatKit / Agents SDK primitives"

**Source:** CLAUDE.md §"Conventions" — `services/backend/app/agents/hooks.py:1-13` is the canonical example (`RunHooks[T]` subclass is permitted; that's the SDK's extension point).
**Apply to:** `mock_run_streamed` MUST be a free function (no `MockRunner` class). The conditional at `chatkit/server.py:479` is a single `if/else`. No abstract base classes (`IFoo`, `BaseFoo`) anywhere in Phase 8.

### Module docstring posture for backend Python modules

**Source:** `services/backend/app/seed/admin.py:1-52`, `services/backend/app/seed/run.py:1-35`, `services/backend/app/agents/hooks.py:1-45`.
**Apply to:** All new backend modules. Shape:
- Title + phase ref
- Decision anchors (`D-NN HEADER`) for each invariant
- Cross-references (`Pitfall #NN`, `Plan NN`)
- Security / cross-plan notes if applicable

### Test idempotency assertion

**Source:** `services/backend/tests/test_seed_agents.py` (call seed twice; assert no row count change).
**Apply to:** `tests/integration/test_seed_conversations.py::test_idempotent`.

### Pytest fixture autouse for safety belts

**Source:** RESEARCH §Pattern 5 L669-678 `_enforce_redaction_on_commit` (new pattern Phase 8 introduces).
**Apply to:** Cassette tests only. NOT a generalised pattern — used here because the failure mode (committed `sk-…`) is catastrophic.

---

## No Analog Found

Files with no close in-repo match (use RESEARCH.md patterns verbatim):

| File | Role | Reason |
|------|------|--------|
| `infra/prometheus/prometheus.yml` | scrape config | First Prometheus config in repo. Use RESEARCH §Pattern 2 L387-411. |
| `infra/grafana/provisioning/datasources/datasource.yml` | datasource YAML | First Grafana provisioning in repo. Use RESEARCH §Pattern 1 L319-342. |
| `infra/grafana/provisioning/dashboards/dashboard.yml` | dashboard provider | First Grafana provisioning in repo. Use RESEARCH §Pattern 1 L347-360. |
| `infra/grafana/dashboards/agentkit-overview.json` | dashboard JSON | First committed dashboard. No analog; build per D-01/D-02/D-03 + RESEARCH §"Phase Requirements" + existing collectors in `services/backend/app/obs/metrics.py`. |
| `services/backend/app/mock_llm/streamer.py` | deterministic-pacing fake | First `Runner.run_streamed` fake. Closest is `PersistRunHooks` (the consumer, not a producer). Use RESEARCH §Pattern 4 L505-611. |
| `services/backend/tests/foundation/test_demo_cold_start.sh` | bash timing test | First shell-based timing test. Use `time make demo && curl -f localhost:5174` shape (RESEARCH L1287). |
| `e2e/conftest.py` | Playwright base config | First Playwright test in repo. Standard pytest-playwright fixture (base_url + page). |

## Metadata

**Analog search scope:**
- `services/backend/app/` (all subdirs: chatkit, agents, persistence, obs, pubsub, seed, settings)
- `services/backend/tests/` (all 40 test files)
- `services/crm/app/` (seed/, routers/, models/, main.py)
- `services/crm/tests/`
- `services/user-frontend/src/components/__tests__/`
- `services/admin-frontend/src/` (high-level — admin already has 40 skeleton hits per CONTEXT.md)
- `docker-compose.yml`, `docker-compose.override.yml`, `Makefile`, `FORK_CHECKLIST.md`, `.env.example`
- `docs/` (adr/, testing/, branching.md)
- `infra/` (postgres/, README.md)

**Files scanned:** ~120 (targeted reads on 14 strong analogs; grep + ls inventory for the rest)

**Pattern extraction date:** 2026-05-18

**Confidence:** HIGH — every NEW file except 4 (the greenfield infra/ + 2 entirely-new file types) has a direct in-repo analog with exact-match imports, docstrings, and structure. The 4 greenfield files have RESEARCH.md verbatim recipes.
