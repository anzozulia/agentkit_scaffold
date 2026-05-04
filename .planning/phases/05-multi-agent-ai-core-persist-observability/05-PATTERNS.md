# Phase 5: Multi-Agent AI Core + Persist Observability — Pattern Map

**Mapped:** 2026-05-04
**Files analyzed:** 26 (15 NEW production + 4 EXTENDED production + 7 NEW test + 2 EXTENDED test) — note: count of mapped target files
**Analogs found:** 26 / 26 (every file has at least a partial analog inside `services/backend/` or `services/crm/`)

> **Reading order:** §"File Classification" first (planner pass), then §"Pattern Assignments" per file (executor pass), then §"Shared Patterns" (cross-cutting). Files with NO analog are listed at the end.

---

## File Classification

| New / Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---------------------|------|-----------|----------------|---------------|
| `services/backend/app/agents/factory.py` | factory (DB-read service) | request-response | `services/backend/app/seed/admin.py` (single-SELECT-keyed-by-key shape) | role-match |
| `services/backend/app/agents/repo.py` | repository (read-only) | request-response | `services/backend/app/api/admin/auth.py:41-45` (single SELECT pattern) | role-match |
| `services/backend/app/agents/triage.py` | factory function (Agent builder) | NA (pure construction) | (none — first Agent builder; closest reference is RESEARCH §"Subagent builders" sketch + Phase 4 echo agent at `app/chatkit/server.py:79-90`) | partial |
| `services/backend/app/agents/subagents/order_lookup.py` | factory function + import surface | NA (pure construction) | `app/chatkit/server.py:79-90` (Agent ctor) + RESEARCH §"Subagent builders" sketch | partial |
| `services/backend/app/agents/subagents/catalog.py` | factory function + import surface | NA (pure construction) | same as `order_lookup.py` | partial |
| `services/backend/app/agents/subagents/returns.py` | factory function + import surface | NA (pure construction) | same as `order_lookup.py` | partial |
| `services/backend/app/agents/hooks.py` | observability lifecycle (RunHooks subclass) | event-driven (per-turn lifecycle) | `services/backend/app/chatkit/store.py` (only existing site that writes to backend tables via `context.db_session.execute(...)`) — NEW SDK seam, no perfect analog. Closest write-pattern analog: `app/api/admin/auth.py:41-49` for SELECT-then-mutate | partial |
| `services/backend/app/agents/constants.py` | module of literal constants | NA | `services/backend/app/chatkit/attachments.py` constants block (`ATTACHMENT_DIR`, `ALLOWED_MIME`, `SNIFF_BUFFER_BYTES` at top) | role-match |
| `services/backend/app/agents/seed.py` (`upsert_agents`) | seed function (idempotent upsert) | batch (4-row upsert) | `services/backend/app/seed/admin.py` (verbatim shape — same upsert-by-key pattern) | exact |
| `services/backend/app/crm/client.py` | HTTP client wrapper (CrmClient class around httpx.AsyncClient) | request-response | (NEW capability — closest existing call shape: `services/crm/app/routers/orders.py:112-120` for a typed-response GET; client-side analog is the openai-python SDK pattern referenced in RESEARCH §6.2) | partial |
| `services/backend/app/crm/schemas.py` | Pydantic v2 response models | NA | `services/crm/app/schemas/orders.py` + `products.py` + `returns.py` (these are the SERVER side; client mirrors the shape with `extra='forbid'`) | exact (mirror) |
| `services/backend/app/pubsub/bus.py` | in-process pub/sub primitive | event-driven (fan-out) | (NEW primitive — closest reference is `app/main.py:60-71` `_db_pool_tick` task pattern for asyncio + dict-of-set state; ARCHITECTURE §3.7 is the canonical sketch) | partial |
| `services/backend/app/pubsub/events.py` | Pydantic discriminated-union event models | NA | `services/backend/app/api/admin/schemas.py` + `services/backend/app/api/chatkit.py:65-93` (Pydantic v2 `BaseModel` + `model_config = ConfigDict(extra="forbid")` + literal type fields) | role-match |
| `services/backend/app/observability/metrics.py` *(see correction)* | Prometheus collector consumers | NA | **NOT a new file** — Phase 3 already shipped `services/backend/app/obs/metrics.py`; Phase 5 only fires `.labels(...).observe()` / `.inc()` calls from `app/agents/hooks.py` and `app/api/chatkit.py`. The original prompt names `app/observability/metrics.py` but the actual existing path is `app/obs/metrics.py` and Phase 5 must write to that name. | path-correction |
| `services/backend/alembic/versions/<rev>_phase5_turn_error.py` | Alembic migration (column add) | schema-DDL | `services/backend/alembic/versions/6e31ce6ff11f_chatkit_attachments_fk_cascade.py` (one-off, no autogenerate) | exact |
| `services/backend/app/main.py` (extension) | lifespan additions | startup/shutdown lifecycle | `services/backend/app/main.py` (the file itself, lines 74-122) — extend in place | exact (self) |
| `services/backend/app/chatkit/server.py` (extension) | respond() body swap | streaming async-iter | `services/backend/app/chatkit/server.py:92-141` — extend in place per Phase 4 docstring contract | exact (self) |
| `services/backend/app/chatkit/context.py` (extension) | dataclass field addition | NA | `services/backend/app/chatkit/context.py:48-55` — extend dataclass in place | exact (self) |
| `services/backend/app/api/chatkit.py` (extension) | inject 2 fields into `AgentKitContext` ctor + `conversations_total.inc()` | request-response | `services/backend/app/api/chatkit.py:172-220` — extend in place | exact (self) |
| `services/backend/tests/test_tool_schemas.py` | unit (schema introspection) | NA | `services/backend/tests/test_chatkit_server.py` (parametrize + introspection style) | role-match |
| `services/backend/tests/test_agent_factory.py` | unit + DB integration | request-response | `services/backend/tests/test_seed_admin.py` (function under test reads DB; assertions on returned object + row count) | role-match |
| `services/backend/tests/test_subagent_tools.py` | unit (tool registration) | NA | `services/backend/tests/test_chatkit_server.py:84-108` (instantiate then introspect attributes) | role-match |
| `services/backend/tests/test_persist_run_hooks.py` | integration (hook → DB row + bus event + Prom counter) | event-driven | `services/backend/tests/test_chatkit_endpoint_smoke.py` (monkeypatch `Runner.run_streamed` + DB row count assertion) + `test_seed_admin.py` (direct INSERT/UPDATE assertion) | role-match |
| `services/backend/tests/test_conversation_bus.py` | unit (asyncio primitive) | event-driven | `services/backend/tests/test_jwt.py` (pure-Python primitive, no DB; multiple parametrized cases) | role-match |
| `services/backend/tests/test_models_catalog.py` | integration (lifespan + monkeypatched OpenAI SDK) | request-response | `services/backend/tests/test_chatkit_endpoint_smoke.py` (monkeypatch external SDK + read `app.state`) | role-match |
| `services/backend/tests/test_seed_agents.py` | integration (seed function + DB) | batch | `services/backend/tests/test_seed_admin.py` (verbatim shape — same fixture, same upsert-call pattern, same idempotency assertions) | exact |
| `services/backend/tests/test_crm_client.py` | unit (httpx client + mocked transport) | request-response | `services/crm/tests/test_*.py` HTTP-level tests + RESEARCH §"Code Examples" (httpx-MockTransport convention) | role-match |
| `services/backend/tests/test_chatkit_server.py` (extension) | unit (source-grep + sig introspection) | NA | itself — extend in place per `test_phase_5_swap_point_is_two_lines` precedent | exact (self) |
| `services/backend/tests/test_chatkit_endpoint_smoke.py` (extension) | integration (HTTP smoke + DB count) | request-response | itself — extend the existing `test_post_chatkit_persists_thread_and_item_exactly_once` body | exact (self) |

> **Correction note for the planner:** The upstream prompt lists `services/backend/app/observability/metrics.py` as a NEW file. The existing path is `services/backend/app/obs/metrics.py` (Phase 3, lines 36–65 — see citation in 05-RESEARCH.md). Phase 5 does **not** create a new module; it only fires observations against the already-registered collectors. Listed under "No Analog Found / Path Correction" below for explicit planner attention.

---

## Pattern Assignments

### `app/agents/factory.py` (factory, request-response)

**Analog:** `app/seed/admin.py:53-107` — single-SELECT-keyed-by-name shape; AsyncSession passed in; no internal commit; returns the resolved object. The factory's role differs (BUILD vs UPSERT) but the AsyncSession + single SELECT shape is the same.

**Imports pattern** (mirror `app/seed/admin.py:53-60` style — `from __future__ import annotations`, then stdlib, then SQLAlchemy, then app):

```python
from __future__ import annotations

from agents import Agent
from chatkit.agents import AgentContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.repo import AgentRepo
from app.agents.subagents.catalog import build_catalog_agent
from app.agents.subagents.order_lookup import build_order_agent
from app.agents.subagents.returns import build_returns_agent
from app.agents.triage import build_triage_agent
from app.chatkit.context import AgentKitContext
```

**Core pattern** — direct from RESEARCH §"Code Examples §1" lines 1474-1501, verbatim:

```python
class AgentFactory:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def build_triage(self) -> Agent[AgentContext[AgentKitContext]]:
        cfgs = await AgentRepo(self._db).get_all_by_key()
        order   = build_order_agent(cfgs["order"].model,   cfgs["order"].instructions)
        catalog = build_catalog_agent(cfgs["catalog"].model, cfgs["catalog"].instructions)
        returns = build_returns_agent(cfgs["returns"].model, cfgs["returns"].instructions)
        return build_triage_agent(
            cfgs["triage"].model, cfgs["triage"].instructions,
            order=order, catalog=catalog, returns=returns,
        )
```

**Differences from analog:**
- AgentFactory does NOT mutate or commit (the analog `upsert_admin` writes); it only reads.
- AgentFactory returns a constructed `Agent[...]` graph, not a DB row.
- No `print(...)` lines (the analog logs `[seed-admin] ...` for operator visibility; factory is on the request hot path — silent).
- No idempotency concerns — every call rebuilds (D-17 SC3 — no caching).

---

### `app/agents/repo.py` (repository, request-response)

**Analog:** `app/api/admin/auth.py:41-45` (single-SELECT idiom) and `app/seed/admin.py:86-88` (same idiom, slightly different keying):

**Imports pattern:**

```python
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.agent_config import AgentConfig
```

**Core pattern** (single-SELECT for all 4 rows, returned as dict by `key`):

```python
class AgentRepo:
    """Single-SELECT-for-all-4-rows repo. Per-request, no caching (AI-05 SC3)."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_all_by_key(self) -> dict[str, AgentConfig]:
        stmt = select(AgentConfig).where(
            AgentConfig.org_id == SINGLE_TENANT_ORG_ID,
        )
        result = await self._db.execute(stmt)
        rows = result.scalars().all()
        return {row.key: row for row in rows}
```

**Reference SELECT shape** from `app/api/admin/auth.py:41-45`:

```python
admin = (
    await session.execute(
        select(AdminUser).where(AdminUser.email == email_normalized),
    )
).scalar_one_or_none()
```

**Differences from analog:**
- Returns multiple rows (`.scalars().all()`) keyed into a dict, not `.scalar_one_or_none()`.
- Filters by `org_id` (ADR 0001), not by a domain-level key.
- The 4 expected keys (`triage`, `order`, `catalog`, `returns`) are NOT validated here — if `make seed-agents` was never run the dict has < 4 keys and `factory.build_triage` will `KeyError`. Plan should add a defensive `if missing := {"triage", "order", "catalog", "returns"} - cfgs.keys(): raise RuntimeError(...)` line per AI-05 robustness.

---

### `app/agents/triage.py` (factory function)

**Analog:** Phase 4 `app/chatkit/server.py:79-90` (the `_echo_agent` Agent constructor is the closest existing site that instantiates `Agent[AgentContext[AgentKitContext]]`):

```python
self._echo_agent: Agent[AgentContext[AgentKitContext]] = Agent[
    AgentContext[AgentKitContext]
](
    name="EchoAgent",
    model=settings.echo_stub_model,
    instructions=(
        "You are a Phase 4 echo stub. Return the user's last message verbatim, "
        "prefixed with '[Phase 4 echo] '. Phase 5 will replace you with a real "
        "triage agent."
    ),
    tools=[],
)
```

**Core pattern** (RESEARCH §"Subagent builders" lines 420-437, verbatim):

```python
from __future__ import annotations

from agents import Agent
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext


def build_triage_agent(
    model: str,
    instructions: str,
    *,
    order: Agent[AgentContext[AgentKitContext]],
    catalog: Agent[AgentContext[AgentKitContext]],
    returns: Agent[AgentContext[AgentKitContext]],
) -> Agent[AgentContext[AgentKitContext]]:
    return Agent[AgentContext[AgentKitContext]](
        name="TriageAgent",
        model=model,
        instructions=instructions,
        handoffs=[order, catalog, returns],   # NATIVE Agents SDK handoff list
        tools=[],                              # triage has NO tools — only routes
    )
```

**Differences from analog:**
- `model` and `instructions` are caller-provided (DB-driven via `AgentFactory`), not from `settings.*`.
- Adds `handoffs=[...]` (Phase 4 echo agent had no handoffs).
- `tools=[]` (same as Phase 4 echo).
- The function is a factory, NOT a class field — admin-edit-on-next-message (D-17) requires per-request reconstruction.

---

### `app/agents/subagents/order_lookup.py` (factory function + tool import surface)

**Analog:** Same Phase 4 `_echo_agent` constructor; data-shape analog is RESEARCH §"Subagent builders" + §"Subagent Tool Registration Map" tables.

**Imports pattern:**

```python
from __future__ import annotations

from agents import Agent
from chatkit.agents import AgentContext

from app.chatkit.context import AgentKitContext
from app.crm_tools.order import (
    get_order_status,
    get_order_tracking,
    list_orders_for_customer,
)
```

**Core pattern** (RESEARCH lines 392-418):

```python
def build_order_agent(
    model: str, instructions: str,
) -> Agent[AgentContext[AgentKitContext]]:
    return Agent[AgentContext[AgentKitContext]](
        name="OrderLookupAgent",
        handoff_description=(
            "Use for order status, tracking, listing a customer's orders by name."
        ),
        model=model,
        instructions=instructions,
        tools=[get_order_status, list_orders_for_customer, get_order_tracking],
        # NO mutating tools — Pitfall #10 least-privilege.
    )
```

**Differences from analog:**
- Adds `handoff_description=...` (D-01) — Phase 4 echo agent doesn't use this; the Triage SDK reads it for routing.
- `tools=[...]` carries 3 read-only function_tools (NOT a constant).
- File is dual-purpose: agent factory + the symbolic surface that `app/agents/subagents/__init__.py` does NOT need to re-export (each subagent imports the module directly).

---

### `app/agents/subagents/catalog.py` (factory function + tool import surface)

Identical shape to `order_lookup.py` above. Differences:
- `name="CatalogAgent"`.
- `handoff_description="Use for product search, catalog browsing, availability lookups."`
- Imports `from app.crm_tools.catalog import search_products, get_product, check_availability`.
- All 3 tools are read-only (Pitfall #10 / D-13).

---

### `app/agents/subagents/returns.py` (factory function + tool import surface — ONLY mutating subagent)

Identical shape to `order_lookup.py` above. Differences:
- `name="ReturnsAgent"`.
- `handoff_description="Use for cancellations, return requests, return-status lookups, and policy questions."`
- Imports `from app.crm_tools.returns import cancel_order, create_return, get_return_status`.
- The ONLY subagent with mutating tools (D-13 / Pitfall #10): `cancel_order` + `create_return`.
- Instructions string carries the D-02 30-day return policy text + D-03 anti-hallucination directive (planner: source the literal text from `app/seed/agents.py` constants — single source of truth).

---

### `app/agents/hooks.py` (observability lifecycle — `RunHooks[AgentContext[AgentKitContext]]` subclass)

**Analog:** No prior `RunHooks` subclass exists in the repo. Closest write-pattern analog is `app/chatkit/store.py` (uses `context.db_session.add(...)` + `context.db_session.execute(update(...))`); closest async-context-binding analog is `app/obs/logging.py:30-32` (the `turn_id_var` ContextVar pre-staged).

**Imports pattern** (mirror RESEARCH §"PersistRunHooks Skeleton" lines 532-568, verbatim):

```python
from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from agents import (
    Agent,
    AgentHookContext,
    ModelResponse,
    RunContextWrapper,
    RunHooks,
    Tool,
)
from chatkit.agents import AgentContext
from sqlalchemy import update

from app.chatkit.context import AgentKitContext
from app.obs.logging import turn_id_var
from app.obs.metrics import (
    ai_tool_call_duration_seconds,
    ai_turn_duration_seconds,
    tool_calls_total,
    turns_total,
)
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn
from app.pubsub.events import (
    Handoff,
    ToolCallCompleted,
    ToolCallStarted,
    TurnCompleted,
    TurnStarted,
)
```

**Core pattern (on_agent_start — INSERT Turn row + set turn_id contextvar + bus publish):**

```python
async def on_agent_start(
    self,
    context: AgentHookContext[AgentContext[AgentKitContext]],
    agent: Agent[AgentContext[AgentKitContext]],
) -> None:
    turn_id = uuid.uuid4()
    self._open = _OpenTurn(turn_id=turn_id, agent_name=agent.name, model=agent.model)
    self._turn_var_token = turn_id_var.set(str(turn_id))    # D-20
    self._ctx.db_session.add(Turn(
        id=turn_id,
        org_id=SINGLE_TENANT_ORG_ID,
        conversation_id=self._ctx.user_session.conversation_id,
        agent_name=agent.name,
        role="assistant",
        content="",
        started_at=self._open.started_at,
        model=agent.model,
    ))
    await self._ctx.db_session.flush()
    await self._ctx.bus.publish(TurnStarted(
        turn_id=turn_id,
        conversation_id=self._ctx.user_session.conversation_id,
        agent_name=agent.name,
        model=agent.model,
        started_at=self._open.started_at,
    ))
```

**ContextVar reset pattern** (mirror `app/obs/logging.py:86-92`):

```python
# In app/obs/logging.py:86-92 (analog) — request_id ContextVar set/reset:
request_id = uuid.uuid4().hex
token = request_id_var.set(request_id)
try:
    response = await call_next(request)
    return response
finally:
    request_id_var.reset(token)

# In hooks.py (mirror):
self._turn_var_token = turn_id_var.set(str(turn_id))   # set in on_agent_start
# ... reset in on_agent_end / close_open_turn_with_error finally:
if self._turn_var_token is not None:
    turn_id_var.reset(self._turn_var_token)
    self._turn_var_token = None
```

**UPDATE pattern** (mirror `app/api/admin/auth.py:49` mutate-then-flush — but use `sqlalchemy.update()` because the Turn row identity is the only reference held; on_agent_end below):

```python
from sqlalchemy import update
await self._ctx.db_session.execute(
    update(Turn).where(Turn.id == self._open.turn_id).values(
        content=str(output),
        completed_at=completed_at,
        duration_ms=duration_ms,
        input_tokens=self._open.input_tokens or None,
        ...
    )
)
ai_turn_duration_seconds.labels(agent=agent.name).observe(duration_ms / 1000.0)
turns_total.labels(agent=agent.name).inc()
```

**ToolCall INSERT pattern** (`session.add(...)` shape — same as `Turn` INSERT in `on_agent_start` above):

```python
self._ctx.db_session.add(ToolCall(
    id=uuid.uuid4(),
    org_id=SINGLE_TENANT_ORG_ID,
    turn_id=ot.turn_id,
    tool_name=tool.name,
    arguments_json=ot.arguments_json,
    result_json=result_json,
    started_at=ot.started_at,
    completed_at=completed_at,
    duration_ms=duration_ms,
    error=error_text,
))
```

**Differences from analogs:**
- The hook fires OUTSIDE a request handler's normal try/except — it's invoked by the SDK Runner. The session passed in via `self._ctx.db_session` IS the per-request `SessionDep` session (per Phase 3 D-14); commit happens at request end via the async-generator. No standalone session lifecycle management here.
- Per-instance state via `_OpenTurn` / `_OpenTool` `__slots__` carriers (NOT in the analog — pure event-state).
- Crash-cleanup helper `close_open_turn_with_error` is the public API for the `respond()` finally block (D-10) — no analog.
- ORG_ID defaulting via `SINGLE_TENANT_ORG_ID` constant (ADR 0001).

---

### `app/agents/constants.py` (module of literal constants)

**Analog:** `app/chatkit/attachments.py` top-of-module constants block — `ATTACHMENT_DIR`, `ALLOWED_MIME`, `SNIFF_BUFFER_BYTES` (verified live in `tests/test_attachment_validation.py:64-69` as the pinning convention).

**Core pattern:**

```python
"""Phase 5 agents constants — D-06 max_turns, D-03 anti-hallucination directives.

DO NOT change MAX_TURNS_PER_RUN without re-discussion; user-locked at D-06.
DO NOT change the anti-halluc directive wording without re-discussion (D-03 user-locked).
"""
from __future__ import annotations

# D-06 user-locked. Applied via Runner.run_streamed(..., max_turns=MAX_TURNS_PER_RUN).
MAX_TURNS_PER_RUN: int = 20

# D-03 anti-hallucination directive — appended verbatim to every subagent's instructions.
ANTI_HALLUC_SUBAGENT: str = (
    "If you don't know an answer or the tools don't return the data needed, "
    "say so plainly — do not invent order IDs, prices, customer names, or "
    "return policies."
)

# D-03 triage variant — different failure mode (wrong-routing rather than fact-fabrication).
ANTI_HALLUC_TRIAGE: str = (
    "If you're unsure which specialist should handle the request, ask one "
    "short clarifying question rather than guess."
)

# D-04 default seed model IDs — referenced by app/agents/seed.py and the D-14 fallback list.
DEFAULT_TRIAGE_MODEL: str = "gpt-5.4"
DEFAULT_SUBAGENT_MODEL: str = "gpt-5.4-mini"
```

**Differences from analog:**
- All-uppercase module-level constants (matches the `attachments.py` convention).
- Explicit type annotations (`int`, `str`) — the `attachments.py` analog uses `frozenset` for `ALLOWED_MIME`; we use plain types.
- The docstring names the locked decisions (`D-06`, `D-03`, `D-04`) so a future commit can grep for the locked tag.

---

### `app/agents/seed.py` (`upsert_agents` — idempotent batch upsert)

**Analog:** `app/seed/admin.py` — verbatim shape. Same: AsyncSession passed in, no internal commit, idempotent upsert by unique key, returns nothing meaningful, prints `[seed-agents] {action}: {key}` per row.

**Imports pattern** (mirror `app/seed/admin.py:53-60`):

```python
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.constants import (
    ANTI_HALLUC_SUBAGENT,
    ANTI_HALLUC_TRIAGE,
    DEFAULT_SUBAGENT_MODEL,
    DEFAULT_TRIAGE_MODEL,
)
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.agent_config import AgentConfig
```

**Core pattern** (verbatim mirror of `app/seed/admin.py:63-107`):

```python
async def upsert_agents(session: AsyncSession) -> None:
    """Upsert the 4 default agent_configs rows (idempotent, keyed by `key`).

    Mirrors `app/seed/admin.py:upsert_admin` shape: caller commits; this
    function only mutates the in-memory session. Re-running is safe — UPDATEs
    existing rows by `key`, INSERTs missing.
    """
    seeds = [
        ("triage", "Triage", DEFAULT_TRIAGE_MODEL, _triage_instructions()),
        ("order", "Order Lookup", DEFAULT_SUBAGENT_MODEL, _order_instructions()),
        ("catalog", "Catalog", DEFAULT_SUBAGENT_MODEL, _catalog_instructions()),
        ("returns", "Returns", DEFAULT_SUBAGENT_MODEL, _returns_instructions()),
    ]
    for key, display_name, model, instructions in seeds:
        stmt = select(AgentConfig).where(AgentConfig.key == key)
        existing: AgentConfig | None = (await session.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            existing.model = model
            existing.instructions = instructions
            existing.display_name = display_name
            print(f"[seed-agents] updated: {key}")
            continue
        session.add(AgentConfig(
            key=key,
            display_name=display_name,
            model=model,
            instructions=instructions,
        ))
        print(f"[seed-agents] inserted: {key}")
```

**Differences from analog:**
- 4 rows in a loop (analog: 1 row).
- No password / argon2 hashing concern; pure text upsert.
- `display_name` is part of the upsert (analog has only email + password_hash).
- Helper functions `_triage_instructions()`, etc. compose D-01 handoff_description hints + D-02 returns policy + D-03 anti-halluc directive (single source of truth — agents don't redefine instructions inline; planner: pin the literal text in helpers here, NOT in `app/agents/triage.py`).

---

### `app/crm/client.py` (HTTP client wrapper — CrmClient)

**Analog:** No prior HTTP-client wrapper exists in `services/backend/`. The closest call-shape analog is the openai-python AsyncOpenAI usage in RESEARCH §"Code Examples §3" lines 1564-1576. The closest ERROR-HANDLING analog is `services/crm/app/routers/orders.py:151-159` (raise HTTPException with code + detail; we'll catch on the client side and convert to `{"error": code, "message": text}`).

**Imports pattern:**

```python
from __future__ import annotations

import uuid
from typing import Any

import httpx

from app.crm.schemas import (
    OrderResponse,
    ProductsPage,
    ProductResponse,
    ReturnResponse,
    TrackingResponse,
)
```

**Core pattern** (per D-15: thin wrapper, error-as-tool-result, no automatic retries):

```python
class CrmClient:
    """Thin wrapper around httpx.AsyncClient — D-15 + Pitfall #14 single-file
    swap point for commercial forks. Error semantics: HTTPStatusError is
    converted to {"error": status_code, "message": text[:200]} so the LLM
    can apologise and recover; PersistRunHooks captures the same error in
    tool_calls.error.
    """

    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def get_order(self, order_id: uuid.UUID) -> dict[str, Any]:
        try:
            resp = await self._http.get(f"/api/orders/{order_id}")
            resp.raise_for_status()
            return OrderResponse.model_validate(resp.json()).model_dump(mode="json")
        except httpx.HTTPStatusError as exc:
            return {
                "error": exc.response.status_code,
                "message": exc.response.text[:200],
            }
        except httpx.HTTPError as exc:
            return {"error": "transport_error", "message": str(exc)[:200]}

    async def list_orders_by_customer_name(
        self, customer_name: str,
    ) -> dict[str, Any]:
        # GET /api/orders?customer_name=... per Phase 2 D-02 ILIKE
        ...

    # ... similar methods for: get_order_tracking, search_products, get_product,
    # check_availability, cancel_order (POST), create_return (POST),
    # get_return_status — one method per row in the D-13 tool registration map.
```

**Differences from analog:**
- New shape — first HTTP-client wrapper in the backend.
- Constructor takes a pre-built `httpx.AsyncClient` (lifespan-owned per D-15) — does NOT construct its own.
- Error returns are `dict[str, Any]` (consumed by `function_tool`s); the typed Pydantic response models are unwrapped to dicts before returning so the JSON-serialisable dict is what the LLM sees.
- `mode="json"` on `model_dump` ensures `UUID` / `datetime` are stringified (the LLM wire format is JSON, not Python).

---

### `app/crm/schemas.py` (hand-written Pydantic response models)

**Analog:** `services/crm/app/schemas/orders.py` + `products.py` + `returns.py` — verbatim mirror, but the BACKEND owns its own copy (NO codegen per REQUIREMENTS Out of scope).

**Imports pattern** (mirror `services/crm/app/schemas/orders.py:1-12`):

```python
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict
```

**Core pattern** (verbatim shape from `services/crm/app/schemas/orders.py:35-44`):

```python
class OrderStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_slug: str
    quantity: int
    price_cents_snapshot: int


class OrderResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    customer_email: str
    status: OrderStatus
    total_cents: int
    placed_at: datetime
    items: list[OrderItemResponse]
```

**Differences from analog:**
- Drop `from_attributes=True` from the `model_config` — backend-side these models are validated from JSON dicts, NOT from SQLAlchemy ORM rows.
- Models are read-only (no `*Create` shapes — backend NEVER creates a CRM-side Customer; `CreateReturnInput` uses a separate Pydantic on the tool side, NOT here).
- `OrderStatus` enum is duplicated literally (CRM ships its own copy in `services/crm/app/models/order.py`); backend's copy is hand-coded — the enum values must match exactly. Planner: add a comment pointing to the CRM file as the source-of-truth contract; an integration test in `test_crm_client.py` should round-trip a real CRM response (or a fixture from CRM's tests) to catch drift.

---

### `app/pubsub/bus.py` (`ConversationBus` — in-process pub/sub primitive)

**Analog:** `app/main.py:60-71` `_db_pool_tick` (the only existing `asyncio.create_task` + asyncio-state-on-app-state pattern in the backend). ARCHITECTURE §3.7 has the canonical sketch. RESEARCH §"ConversationBus Implementation" lines 882-941 has the fully verified version.

**Imports pattern** (per RESEARCH lines 884-892):

```python
from __future__ import annotations

import asyncio
import logging
import uuid
from collections import defaultdict

from app.pubsub.events import ConversationEvent

logger = logging.getLogger(__name__)
```

**Core pattern** (verbatim from RESEARCH lines 896-941, drop-in):

```python
class ConversationBus:
    """In-process pub/sub keyed by conversation_id. Single-worker uvicorn
    dependency (BEND-07 / Pitfall #3); swappable to Redis pub/sub via the
    same interface for commercial forks (ARCHITECTURE §11 Pattern 4).

    `maxsize=256` per subscriber queue; drop-on-full publish per D-21.
    """

    def __init__(self) -> None:
        self._subs: dict[uuid.UUID, set[asyncio.Queue[ConversationEvent]]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def subscribe(self, conv_id: uuid.UUID) -> asyncio.Queue[ConversationEvent]:
        q: asyncio.Queue[ConversationEvent] = asyncio.Queue(maxsize=256)
        async with self._lock:
            self._subs[conv_id].add(q)
        return q

    async def unsubscribe(
        self, conv_id: uuid.UUID, q: asyncio.Queue[ConversationEvent],
    ) -> None:
        async with self._lock:
            self._subs[conv_id].discard(q)
            if not self._subs[conv_id]:
                del self._subs[conv_id]

    async def publish(self, event: ConversationEvent) -> None:
        conv_id = event.conversation_id      # D-12 — every event carries this
        async with self._lock:
            queues = list(self._subs.get(conv_id, ()))
        for q in queues:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                logger.warning(
                    "ConversationBus drop-on-full",
                    extra={
                        "conversation_id": str(conv_id),
                        "event_type": event.type,
                    },
                )
```

**Differences from analog:**
- The `_db_pool_tick` analog is a module-level coroutine; ConversationBus is a class with state.
- New asyncio-Lock + dict-of-set pattern (no analog).
- Returns the `asyncio.Queue` to the subscriber (Phase 6 admin WS handler) — analog has no return.

---

### `app/pubsub/events.py` (Pydantic discriminated-union event models)

**Analog:** `app/api/admin/schemas.py` and `app/api/chatkit.py:65-93` — Pydantic v2 `BaseModel` + `model_config = ConfigDict(extra="forbid")` + literal type fields. The discriminated-union pattern is new to the codebase but is standard Pydantic v2.

**Imports pattern:**

```python
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field
```

**Core pattern** (RESEARCH §"Discriminated-union event surface" lines 951-1015, verbatim):

```python
class _BaseEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    conversation_id: uuid.UUID            # D-12 + bus.publish() requirement


class TurnStarted(_BaseEvent):
    type: Literal["turn_started"] = "turn_started"
    turn_id: uuid.UUID
    agent_name: str
    model: str | None
    started_at: datetime


class TurnCompleted(_BaseEvent):
    type: Literal["turn_completed"] = "turn_completed"
    turn_id: uuid.UUID
    agent_name: str
    completed_at: datetime
    duration_ms: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    error: str | None = None


class ToolCallStarted(_BaseEvent):
    type: Literal["tool_call_started"] = "tool_call_started"
    turn_id: uuid.UUID
    tool_call_id: str
    tool_name: str
    started_at: datetime


class ToolCallCompleted(_BaseEvent):
    type: Literal["tool_call_completed"] = "tool_call_completed"
    turn_id: uuid.UUID
    tool_call_id: str
    tool_name: str
    completed_at: datetime
    duration_ms: int
    error: str | None = None


class Handoff(_BaseEvent):
    type: Literal["handoff"] = "handoff"
    from_agent: str
    to_agent: str
    at: datetime


ConversationEvent = Annotated[
    Union[TurnStarted, TurnCompleted, ToolCallStarted, ToolCallCompleted, Handoff],
    Field(discriminator="type"),
]
```

**Differences from analog:**
- `frozen=True` (events are immutable after construction). The admin/chatkit schemas use `extra="forbid"` only.
- Discriminated union via `Field(discriminator="type")` — new pattern; Phase 6 WS handler uses `event.model_dump_json()` directly without manual dispatch.
- Literal default for the `type` field (`Literal["turn_started"] = "turn_started"`) — Pydantic enforces serialised match.

---

### `services/backend/app/obs/metrics.py` (path correction — NOT a new file)

**Analog:** itself — Phase 3 already shipped the file with all 5 collectors at `app/obs/metrics.py:36-65`. Phase 5 makes ZERO edits to this file. The Phase 5 calls into it look like:

```python
# app/agents/hooks.py:on_agent_end
from app.obs.metrics import (
    ai_tool_call_duration_seconds,
    ai_turn_duration_seconds,
    tool_calls_total,
    turns_total,
)
ai_turn_duration_seconds.labels(agent=agent.name).observe(duration_ms / 1000.0)
turns_total.labels(agent=agent.name).inc()
```

```python
# app/api/chatkit.py:create_session — single new line addition (RESEARCH Open Question #5)
from app.obs.metrics import conversations_total
# ... after `await session.flush()` (line 156):
conversations_total.inc()
```

> **Planner note:** the upstream prompt's `app/observability/metrics.py` is a path typo. Use `app/obs/metrics.py` (existing). NO NEW FILE.

---

### `alembic/versions/<rev>_phase5_turn_error.py` (Alembic migration — column add)

**Analog:** `alembic/versions/6e31ce6ff11f_chatkit_attachments_fk_cascade.py` (one-off non-autogenerate migration; manual upgrade/downgrade body).

**Imports pattern** (verbatim from analog lines 20-32):

```python
"""Phase 5: add Turn.error column for D-08/D-10 error tagging.

Revision ID: <generated by alembic revision>
Revises: 6e31ce6ff11f
Create Date: 2026-05-04 ...

Phase 5 D-08 + D-10 require a sentinel-free error tag on the Turn row:
- max_turns_exceeded → caught in respond() try/except, hooks write Turn.error
- crash/cancel → hooks.close_open_turn_with_error writes Turn.error

NULL means "no error" (the success path). NOT NULL would force a sentinel like
"none" / "ok" — fragile; NULL is the canonical "no value" in SQL.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "<rev>"     # set via alembic revision --autogenerate
down_revision: str | Sequence[str] | None = "6e31ce6ff11f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
```

**Core pattern** (mirror analog lines 39-61 — manual op.add_column + op.drop_column):

```python
def upgrade() -> None:
    """Add nullable error TEXT column to turns."""
    op.add_column(
        "turns",
        sa.Column("error", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    """Remove the error column."""
    op.drop_column("turns", "error")
```

**Differences from analog:**
- Add column instead of drop-and-recreate FK constraint.
- Single op per upgrade/downgrade (analog does 2 ops).
- Generated by `make migrate-backend-revision MSG="phase5 turn error column"` then hand-edited (or fully hand-written).

**SQLAlchemy model edit** (parallel — `app/persistence/models/turn.py`):

Add the column after line 43 (`model:`):

```python
error: Mapped[str | None] = mapped_column(Text, nullable=True)
```

The Phase 3 `Turn` model imports already have `Text` (line 11) — no import addition needed.

---

### `app/main.py` (lifespan extension)

**Analog:** itself — `app/main.py:74-122` is the existing lifespan. Phase 5 inserts ConversationBus + CrmClient + `/v1/models` fetch BETWEEN the existing `app.state.chatkit_server = AgentKitServer()` line and the `db_pool_task = asyncio.create_task(_db_pool_tick(engine))` line.

**Insertion point** — after line 97 (`app.state.chatkit_server = AgentKitServer()`):

```python
# 4. Phase 5 — D-25 in-process bus (no DB dep), D-15 CRM HTTP client.
from app.crm.client import CrmClient
from app.pubsub.bus import ConversationBus

app.state.bus = ConversationBus()

crm_http = httpx.AsyncClient(
    base_url=str(settings.crm_base_url),
    timeout=10.0,
)
app.state.crm_client = CrmClient(crm_http)

# 5. Phase 5 — D-14 dynamic /v1/models load with fallback.
from openai import AsyncOpenAI
openai_client = AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value())
try:
    page = await openai_client.models.list()
    all_ids = [m.id async for m in page]
    available = sorted(m for m in all_ids if m.startswith("gpt-5"))
    if not available:
        raise RuntimeError("No GPT-5 models in /v1/models")
    app.state.available_models = available
except Exception as exc:
    logger.warning("OpenAI /v1/models fetch failed; using fallback: %s", exc)
    app.state.available_models = ["gpt-5.4", "gpt-5.4-mini"]
finally:
    await openai_client.close()
```

**Shutdown additions** — extend the existing `finally:` block (line 107-122):

```python
# After the existing db_pool_task.cancel() block, before engine.dispose():
try:
    await crm_http.aclose()
except Exception:
    logger.warning("crm_http.aclose failed during shutdown", exc_info=True)
```

**Imports** — add to the top (after the existing `import` block ~line 25-37):

```python
import httpx
from openai import AsyncOpenAI

from app.crm.client import CrmClient
from app.pubsub.bus import ConversationBus
```

**Differences from analog:**
- Adds 3 new app.state fields (`bus`, `crm_client`, `available_models`).
- Adds the `/v1/models` fetch with a try/except/finally — exhibits the D-14 "fallback so demos boot offline" posture.
- New import block (httpx, openai) — these are already pinned in pyproject (httpx via openai-chatkit transitively; openai 2.33+ is direct).

---

### `app/chatkit/server.py` (respond() body swap — TWO LINES per Phase 4 docstring)

**Analog:** itself — `app/chatkit/server.py:92-141`. The Phase 4 module docstring (lines 24-27) is a load-bearing contract that the swap is exactly two changed lines.

**Edit set** (TWO LINES per D-18 contract; the surrounding refactor is bookkeeping):

**Before** (current lines 129-134 + delete the `_echo_agent` field):

```python
result = Runner.run_streamed(
    self._echo_agent,                                              # ← swap target 1
    input_items,
    context=agent_context,
    run_config=RunConfig(model_settings=ModelSettings(temperature=0.0)),  # ← swap target 2
)
```

**After** (RESEARCH §"Code Examples §2" lines 1518-1541, verbatim):

```python
from agents.exceptions import MaxTurnsExceeded
from agents.extensions import handoff_filters

from app.agents.constants import MAX_TURNS_PER_RUN
from app.agents.factory import AgentFactory
from app.agents.hooks import PersistRunHooks

# ... lines 108-125 unchanged ...

triage_agent = await AgentFactory(context.db_session).build_triage()  # SWAP LINE 1
hooks = PersistRunHooks(context)
try:
    result = Runner.run_streamed(                                     # SWAP LINE 2 (kwarg expansion)
        triage_agent,
        input_items,
        context=agent_context,
        run_config=RunConfig(
            model_settings=ModelSettings(temperature=0.0),
            handoff_input_filter=handoff_filters.remove_all_tools,
            nest_handoff_history=True,                               # D-07 — verify exact name
        ),
        hooks=hooks,
        max_turns=MAX_TURNS_PER_RUN,
    )
    async for event in stream_agent_response(agent_context, result):
        yield event
except MaxTurnsExceeded as exc:
    await hooks.close_open_turn_with_error(exc)
    # D-08: append polite cap message via the Store (NOT via stream — the stream errored)
    await self.store.add_thread_item(thread.id, _build_cap_message(), context)
except BaseException as exc:                                         # D-10
    await hooks.close_open_turn_with_error(exc)
    raise
```

**Companion edits to `app/chatkit/server.py`:**
- DELETE `self._echo_agent` field initialization (lines 79-90).
- DELETE the import of `Agent` from `agents` if no longer used; KEEP the `Runner`, `RunConfig` imports.
- ADD a private `_build_cap_message()` factory function — the SDK 0.15 surface for an `AssistantMessageItem` builder; researcher flagged this for plan-write verification.
- The Phase 4 invariant test `test_phase_5_swap_point_is_two_lines` (`tests/test_chatkit_server.py:302-314`) must continue to pass — `Runner.run_streamed(` count == 1 AND `stream_agent_response(` count == 1.

**Differences from analog:**
- Adds 4 new imports at module top.
- Adds try/except/except wrapping (currently absent — Phase 4 has no failure path).
- Adds a dependency on `AgentFactory` + `PersistRunHooks` (which is a controlled BREAK of Pitfall #2 — these are NOT wrappers; they ARE Agents-SDK-native subclasses + a factory).

---

### `app/chatkit/context.py` (extend dataclass with 2 new fields)

**Analog:** itself — `app/chatkit/context.py:48-55`. Lines 18-26 explicitly announce the Phase 5 additions; the docstring extension is part of the work.

**Imports** — add to the top (after line 45):

```python
from app.crm.client import CrmClient
from app.pubsub.bus import ConversationBus
```

**Field additions** (extend the dataclass body, lines 48-55):

```python
@dataclass(slots=True)
class AgentKitContext:
    """Per-request context — D-09 / RESEARCH §4.2.

    Phase 5 (D-19) adds `bus` and `crm` per the module docstring announcement
    above. Existing 3 fields stay UNCHANGED for forward compat.
    """

    request: Request
    db_session: AsyncSession
    user_session: UserSession
    bus: ConversationBus           # NEW Phase 5 (D-19)
    crm: CrmClient                 # NEW Phase 5 (D-19)
```

**Module docstring update** — change lines 18-26 from "Phase 5 will EXTEND" to "Phase 5 EXTENDED" + drop the bulleted list (replaced by the in-place fields).

**Differences from analog:**
- Two new fields — pure addition.
- The `test_agentkit_context_is_dataclass_with_three_typed_fields` test in `tests/test_chatkit_context.py:25-33` MUST be updated in lockstep to expect 5 fields (NOT 3) — this is a Phase 5 test edit.
- `slots=True` stays (Phase 5 forward-compat — never `frozen`); the existing `test_agentkit_context_uses_slots_not_frozen` test continues to pass.

---

### `app/api/chatkit.py` (extend `chatkit_endpoint` AgentKitContext ctor + `conversations_total.inc()`)

**Analog:** itself — `app/api/chatkit.py:172-220`. Two minimal edits.

**Edit 1 — `chatkit_endpoint` AgentKitContext construction** (lines 199-203):

**Before:**
```python
context = AgentKitContext(
    request=request,
    db_session=session,
    user_session=user_session,
)
```

**After:**
```python
context = AgentKitContext(
    request=request,
    db_session=session,
    user_session=user_session,
    bus=request.app.state.bus,                  # NEW D-19
    crm=request.app.state.crm_client,           # NEW D-19
)
```

The same 2-line addition lands in the `upload_attachment` (lines 293-297) and `download_attachment` (lines 348-352) handlers — both build an `AgentKitContext`, so consistent.

**Edit 2 — `create_session` `conversations_total.inc()`** (RESEARCH Open Question #5; after line 156):

**Before:**
```python
session.add(conversation)
await session.flush()  # populate conversation.id

# 3. + 4. Encode JWT + set Set-Cookie
token, _exp = encode_user_session(conversation.id, user_name)
```

**After:**
```python
from app.obs.metrics import conversations_total

session.add(conversation)
await session.flush()
conversations_total.inc()                      # CHAT-03 — Phase 5 wires this

token, _exp = encode_user_session(conversation.id, user_name)
```

**Differences from analog:**
- 2 line additions in 3 places (the `AgentKitContext` ctor in 3 handlers).
- 1 new import + 1 line addition in `create_session`.
- No deletions.

---

### `tests/test_tool_schemas.py` (NEW — AI-04 schema introspection)

**Analog:** `tests/test_chatkit_server.py:51-77` (parametrize + grep + module-import idiom). The closest parametrize-over-collected-objects pattern is `test_chatkit_context.py:113-122` (parametrize over a list of strings); we parametrize over `FunctionTool` objects.

**Imports pattern** (mirror RESEARCH §"Tool Schema Validation Test" lines 1047-1066):

```python
from __future__ import annotations

import pytest

import app.crm_tools.catalog
import app.crm_tools.order
import app.crm_tools.returns
```

**Core pattern** — verbatim from RESEARCH lines 1080-1141 (4 parametrized tests):

```python
ALL_TOOLS = [
    *_collect_function_tools(app.crm_tools.order),
    *_collect_function_tools(app.crm_tools.catalog),
    *_collect_function_tools(app.crm_tools.returns),
]


@pytest.mark.parametrize("tool", ALL_TOOLS, ids=lambda t: t.name)
def test_tool_schema_no_additional_properties_true(tool):
    schema = tool.params_json_schema
    for path, node in _walk(schema):
        if node.get("additionalProperties") is True:
            pytest.fail(
                f"{tool.name} has additionalProperties:true at {path} — "
                f"add model_config = ConfigDict(extra='forbid') to the input model.",
            )

# ... test_tool_schema_no_anonymous_dict, test_tool_schema_no_bare_array,
#     test_tool_schema_no_3plus_anyof — see RESEARCH §"What the test asserts".


def _collect_function_tools(module) -> list:
    from agents import FunctionTool
    out = []
    for name in dir(module):
        obj = getattr(module, name)
        if isinstance(obj, FunctionTool):
            out.append(obj)
    return out


def _walk(schema, path: str = "$"):
    if isinstance(schema, dict):
        yield path, schema
        for k, v in schema.items():
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(schema, list):
        for i, v in enumerate(schema):
            yield from _walk(v, f"{path}[{i}]")
```

**Mock surface:**
- NONE — this test is purely introspective on the `function_tool`-decorated objects. No `Runner.run_streamed`, no `CrmClient`, no DB.

**Differences from analog:**
- No `pytest.mark.asyncio` — synchronous schema inspection.
- Parametrizes over collected `FunctionTool` objects (NEW pattern in this codebase).
- Imports the 3 crm_tools modules at module load to trigger the `@function_tool` decorator side effects.

---

### `tests/test_agent_factory.py` (NEW — AI-01, AI-02, AI-05)

**Analog:** `tests/test_seed_admin.py` (DB-fixture + commit + read-back idiom).

**Imports pattern:**

```python
from __future__ import annotations

import pytest
from agents import Agent
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.factory import AgentFactory
from app.agents.seed import upsert_agents
from app.persistence.models.agent_config import AgentConfig
```

**Core pattern (AI-01 + AI-02 — graph shape after seed):**

```python
@pytest.mark.asyncio
async def test_build_triage_returns_agent_with_3_handoffs(session: AsyncSession) -> None:
    """AI-01 + AI-02: Triage has exactly 3 native Agents-SDK handoffs."""
    await upsert_agents(session)
    await session.commit()
    triage = await AgentFactory(session).build_triage()
    assert isinstance(triage, Agent)
    assert triage.name == "TriageAgent"
    handoff_names = {h.name for h in triage.handoffs}     # SDK exposes .handoffs as list[Agent]
    assert handoff_names == {"OrderLookupAgent", "CatalogAgent", "ReturnsAgent"}


@pytest.mark.asyncio
async def test_one_way_topology(session: AsyncSession) -> None:
    """AI-02: specialists do NOT carry handoffs back to Triage (one-way only)."""
    await upsert_agents(session)
    await session.commit()
    triage = await AgentFactory(session).build_triage()
    for sub in triage.handoffs:
        assert sub.handoffs == [], (
            f"{sub.name} has unexpected handoffs (one-way violation): {sub.handoffs}"
        )
```

**Core pattern (AI-05 — admin edit visible on next call):**

```python
@pytest.mark.asyncio
async def test_factory_reads_db_each_call(session: AsyncSession) -> None:
    """AI-05 SC3: admin edit to agent_configs is visible on the very next factory build."""
    await upsert_agents(session)
    await session.commit()
    triage_v1 = await AgentFactory(session).build_triage()
    initial_model = triage_v1.model

    # Simulate admin Phase 7 PATCH /api/admin/agents/{id}
    cfg = (await session.execute(
        select(AgentConfig).where(AgentConfig.key == "triage"),
    )).scalar_one()
    cfg.model = "gpt-5.4-mini"
    await session.commit()

    triage_v2 = await AgentFactory(session).build_triage()
    assert triage_v2.model == "gpt-5.4-mini"
    assert triage_v2.model != initial_model
```

**Mock surface:**
- NONE — pure DB. `Runner.run_streamed` is not invoked; we only inspect the constructed Agent's attributes.

**Differences from analog:**
- Three async tests vs analog's four.
- Reads `Agent.handoffs` / `Agent.name` / `Agent.model` SDK attributes (analog reads `AdminUser.email` / `password_hash`).
- Reuses the `session` fixture from `tests/conftest.py:123-134`.

---

### `tests/test_subagent_tools.py` (NEW — AI-03 tool registration map)

**Analog:** `tests/test_chatkit_server.py:84-108` (instantiate then introspect attributes — same shape).

**Imports pattern:**

```python
from __future__ import annotations

import pytest

from app.agents.subagents.catalog import build_catalog_agent
from app.agents.subagents.order_lookup import build_order_agent
from app.agents.subagents.returns import build_returns_agent
```

**Core pattern (AI-03 — least-privilege per agent):**

```python
def test_order_agent_tools_are_read_only_only() -> None:
    agent = build_order_agent(model="gpt-5.4-mini", instructions="...")
    tool_names = {t.name for t in agent.tools}
    assert tool_names == {
        "get_order_status",
        "list_orders_for_customer",
        "get_order_tracking",
    }
    # Pitfall #10: NO mutating tools on Order Lookup
    assert "cancel_order" not in tool_names
    assert "create_return" not in tool_names


def test_returns_agent_owns_the_only_mutating_tools() -> None:
    agent = build_returns_agent(model="gpt-5.4-mini", instructions="...")
    tool_names = {t.name for t in agent.tools}
    assert tool_names == {"cancel_order", "create_return", "get_return_status"}


def test_catalog_agent_is_read_only() -> None:
    agent = build_catalog_agent(model="gpt-5.4-mini", instructions="...")
    tool_names = {t.name for t in agent.tools}
    assert tool_names == {"search_products", "get_product", "check_availability"}
    assert "cancel_order" not in tool_names
```

**Mock surface:**
- NONE — pure introspection.

**Differences from analog:**
- Synchronous (no `@pytest.mark.asyncio` — the builders are sync factories).
- Reads `Agent.tools` (analog reads `_echo_agent.name` / `.model` / `.instructions`).

---

### `tests/test_persist_run_hooks.py` (NEW — OBS-01, OBS-02, OBS-03)

**Analog:** `tests/test_chatkit_endpoint_smoke.py` (monkeypatch `Runner.run_streamed` + assert DB row counts — same shape) + `tests/test_seed_admin.py` (direct DB inspection).

**Imports pattern:**

```python
from __future__ import annotations

import uuid
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.hooks import PersistRunHooks
from app.auth.user_session import UserSession
from app.chatkit.context import AgentKitContext
from app.persistence.models.conversation import Conversation
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn
from app.pubsub.bus import ConversationBus
from app.pubsub.events import TurnCompleted, TurnStarted
```

**Core pattern (OBS-02 — on_agent_end writes Turn with all fields):**

```python
@pytest_asyncio.fixture
async def conversation(session: AsyncSession) -> Conversation:
    conv = Conversation(user_name="Alice")
    session.add(conv)
    await session.commit()
    await session.refresh(conv)
    return conv


def _make_user_session(conversation_id: uuid.UUID) -> UserSession:
    return UserSession(
        conversation_id=conversation_id,
        user_name="Alice",
        iat=0,
        exp=2_000_000_000,
    )


def _make_context(session: AsyncSession, conversation: Conversation) -> AgentKitContext:
    sentinel_request = object()
    sentinel_crm = object()
    bus = ConversationBus()
    return AgentKitContext(
        request=sentinel_request,                       # type: ignore[arg-type]
        db_session=session,
        user_session=_make_user_session(conversation.id),
        bus=bus,
        crm=sentinel_crm,                               # type: ignore[arg-type]
    )


@pytest.mark.asyncio
async def test_on_agent_end_writes_turn_with_tokens(
    session: AsyncSession, conversation: Conversation,
) -> None:
    """OBS-02: PersistRunHooks.on_agent_end writes a Turn row with token totals."""
    ctx = _make_context(session, conversation)
    hooks = PersistRunHooks(ctx)

    # Synthetic agent + run-context wrappers
    agent = _make_fake_agent(name="OrderLookupAgent", model="gpt-5.4-mini")
    hook_ctx = _make_fake_hook_context()

    await hooks.on_agent_start(hook_ctx, agent)
    # simulate on_llm_end accumulating tokens
    hooks._open.input_tokens = 50
    hooks._open.output_tokens = 30
    hooks._open.total_tokens = 80
    await hooks.on_agent_end(hook_ctx, agent, output="hello world")
    await session.commit()

    rows = (await session.execute(
        select(Turn).where(Turn.conversation_id == conversation.id),
    )).scalars().all()
    assert len(rows) == 1
    row = rows[0]
    assert row.agent_name == "OrderLookupAgent"
    assert row.role == "assistant"        # D-16 — never "user"
    assert row.input_tokens == 50
    assert row.completed_at is not None
    assert row.duration_ms is not None
```

**Core pattern (OBS-03 — on_tool_end writes ToolCall):**

```python
@pytest.mark.asyncio
async def test_on_tool_end_writes_tool_call(
    session: AsyncSession, conversation: Conversation,
) -> None:
    """OBS-03: every tool call writes a ToolCall row (success path)."""
    ctx = _make_context(session, conversation)
    hooks = PersistRunHooks(ctx)
    agent = _make_fake_agent(name="OrderLookupAgent", model="gpt-5.4-mini")
    hook_ctx = _make_fake_hook_context()

    await hooks.on_agent_start(hook_ctx, agent)
    fake_tool = _make_fake_tool(name="get_order_status")
    await hooks.on_tool_start(hook_ctx, agent, fake_tool)
    await hooks.on_tool_end(hook_ctx, agent, fake_tool, result='{"id":"abc","status":"shipped"}')
    await hooks.on_agent_end(hook_ctx, agent, output="...")
    await session.commit()

    rows = (await session.execute(
        select(ToolCall).where(ToolCall.tool_name == "get_order_status"),
    )).scalars().all()
    assert len(rows) == 1
    assert rows[0].error is None
    assert rows[0].result_json == {"id": "abc", "status": "shipped"}
```

**Core pattern (OBS-01 — only-writer grep, run via subprocess):**

```python
def test_persist_run_hooks_is_only_turn_writer() -> None:
    """OBS-01: app/agents/hooks.py is the ONLY file that writes to Turn / ToolCall."""
    import pathlib
    backend_app = pathlib.Path(__file__).resolve().parents[1] / "app"
    offenders: list[str] = []
    for py_file in backend_app.rglob("*.py"):
        if py_file.name == "hooks.py":
            continue
        text = py_file.read_text()
        if "session.add(Turn(" in text or "session.add(ToolCall(" in text:
            offenders.append(str(py_file))
    assert not offenders, (
        f"OBS-01 violation: Turn / ToolCall written outside hooks.py: {offenders}"
    )
```

**Mock surface:**
- `_make_fake_agent` — synthesise a minimal `Agent`-shaped object with `.name`, `.model`, `.tools` attrs (NOT a real Agent — just enough for hook signatures). Use `types.SimpleNamespace` or a `dataclass`.
- `_make_fake_hook_context` — synthesise an `AgentHookContext`-shaped object; minimal attributes (e.g. `tool_call_id`).
- `_make_fake_tool` — synthesise a `Tool`-shaped object with `.name` attribute.

**Differences from analog:**
- The analog (`test_chatkit_endpoint_smoke.py`) drives via HTTP; this test drives the hook methods DIRECTLY (no router, no SDK Runner) — the hook methods are the unit under test.
- Verifies row count, fields, and error tagging; analog only verifies row count.

---

### `tests/test_conversation_bus.py` (NEW — OBS-05)

**Analog:** `tests/test_jwt.py` (pure-Python primitive, no DB; multiple parametrized cases).

**Imports pattern:**

```python
from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime

import pytest

from app.pubsub.bus import ConversationBus
from app.pubsub.events import TurnStarted
```

**Core pattern (OBS-05 — subscribe/unsubscribe/publish + drop-on-full):**

```python
@pytest.mark.asyncio
async def test_subscribe_returns_queue() -> None:
    bus = ConversationBus()
    conv_id = uuid.uuid4()
    q = await bus.subscribe(conv_id)
    assert isinstance(q, asyncio.Queue)
    assert q.maxsize == 256        # D-21


@pytest.mark.asyncio
async def test_publish_delivers_to_subscribers() -> None:
    bus = ConversationBus()
    conv_id = uuid.uuid4()
    q1 = await bus.subscribe(conv_id)
    q2 = await bus.subscribe(conv_id)
    event = TurnStarted(
        conversation_id=conv_id,
        turn_id=uuid.uuid4(),
        agent_name="TriageAgent",
        model="gpt-5.4",
        started_at=datetime.now(UTC),
    )
    await bus.publish(event)
    assert (await asyncio.wait_for(q1.get(), timeout=0.1)).turn_id == event.turn_id
    assert (await asyncio.wait_for(q2.get(), timeout=0.1)).turn_id == event.turn_id


@pytest.mark.asyncio
async def test_drop_on_full_does_not_block(caplog) -> None:
    bus = ConversationBus()
    conv_id = uuid.uuid4()
    q = await bus.subscribe(conv_id)
    # Fill the queue to maxsize
    for _ in range(256):
        q.put_nowait(_make_event(conv_id))
    # Next publish should drop, not raise
    await bus.publish(_make_event(conv_id))
    assert any("drop-on-full" in rec.message for rec in caplog.records)


@pytest.mark.asyncio
async def test_unsubscribe_removes_queue() -> None:
    bus = ConversationBus()
    conv_id = uuid.uuid4()
    q = await bus.subscribe(conv_id)
    await bus.unsubscribe(conv_id, q)
    # Subsequent publishes do not feed `q`
    await bus.publish(_make_event(conv_id))
    assert q.empty()
```

**Mock surface:**
- NONE — pure asyncio + Pydantic. No DB, no HTTP, no SDK.

**Differences from analog:**
- Async-only (analog `test_jwt.py` is sync).
- Uses `caplog` fixture for the warn-log assertion (Python `logging` module — analog doesn't need it).
- Pydantic event constructors require all 5 fields per `TurnStarted` shape.

---

### `tests/test_models_catalog.py` (NEW — AI-09 dynamic /v1/models)

**Analog:** `tests/test_chatkit_endpoint_smoke.py:111-121` (monkeypatch a class method on an external SDK + assert state) + `tests/test_seed_admin.py` (test-fixture-driven Settings).

**Imports pattern:**

```python
from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
```

**Core pattern (AI-09 happy path):**

```python
@pytest.mark.asyncio
async def test_lifespan_filters_to_gpt_5_family(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AI-09: lifespan filters /v1/models to gpt-5* only."""
    fake_models = _FakeAsyncPage([
        _FakeModel(id="gpt-5.4"),
        _FakeModel(id="gpt-5.4-mini"),
        _FakeModel(id="gpt-4.1"),                # excluded
        _FakeModel(id="text-embedding-3-small"),  # excluded
    ])

    async def fake_list(self, *args: Any, **kwargs: Any) -> Any:
        return fake_models

    monkeypatch.setattr("openai.resources.models.AsyncModels.list", fake_list)
    # Drive lifespan via TestClient or AsyncClient + assert app.state.available_models
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        await ac.get("/health")               # forces lifespan startup
    assert app.state.available_models == ["gpt-5.4", "gpt-5.4-mini"]
```

**Core pattern (AI-09 fallback):**

```python
@pytest.mark.asyncio
async def test_lifespan_falls_back_when_models_list_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AI-09 fallback: /v1/models error -> baked-in seed list bound on app.state."""
    async def fake_list(self, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("openai down")

    monkeypatch.setattr("openai.resources.models.AsyncModels.list", fake_list)
    # ... drive lifespan ...
    assert app.state.available_models == ["gpt-5.4", "gpt-5.4-mini"]
```

**Mock surface:**
- `openai.resources.models.AsyncModels.list` (NOT `openai.AsyncOpenAI.models.list` — the latter is a property; `monkeypatch.setattr` operates on the underlying class attr). Verify exact attribute path at plan-write — RESEARCH §"Async usage with AsyncOpenAI" lines 506-518 names `client.models.list()` but the patch target is the bound method on the resource class.
- Synthetic `_FakeAsyncPage` + `_FakeModel` shapes — minimal: `model.id` attribute + async iteration support.

**Differences from analog:**
- Lifespan is the unit under test — the request `/health` is just a vehicle to force startup.
- Two paths (success + fallback) — analog has one mock per file.
- Uses `app.state.available_models` post-condition — analog uses DB row count.

---

### `tests/test_seed_agents.py` (NEW — AI-08, AI-10)

**Analog:** `tests/test_seed_admin.py` — verbatim shape (4 tests: insert-once, idempotent, lowercase, orphan rows). Phase 5 mirrors the first 3.

**Imports pattern** (mirror lines 1-22):

```python
from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.seed import upsert_agents
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.agent_config import AgentConfig
```

**Core pattern (AI-10 default models):**

```python
@pytest.mark.asyncio
async def test_default_models(session: AsyncSession) -> None:
    """AI-10: triage=gpt-5.4 flagship; subagents=gpt-5.4-mini."""
    await upsert_agents(session)
    await session.commit()
    rows = {r.key: r for r in (await session.execute(select(AgentConfig))).scalars().all()}
    assert rows["triage"].model == "gpt-5.4"
    assert rows["order"].model == "gpt-5.4-mini"
    assert rows["catalog"].model == "gpt-5.4-mini"
    assert rows["returns"].model == "gpt-5.4-mini"
    # ADR 0001
    for row in rows.values():
        assert row.org_id == SINGLE_TENANT_ORG_ID
```

**Core pattern (AI-08 anti-halluc directive):**

```python
@pytest.mark.asyncio
async def test_subagent_instructions_have_anti_halluc(session: AsyncSession) -> None:
    """AI-08: every subagent's seeded instructions contain the D-03 directive."""
    from app.agents.constants import ANTI_HALLUC_SUBAGENT, ANTI_HALLUC_TRIAGE
    await upsert_agents(session)
    await session.commit()
    rows = {r.key: r for r in (await session.execute(select(AgentConfig))).scalars().all()}
    for key in ("order", "catalog", "returns"):
        assert ANTI_HALLUC_SUBAGENT in rows[key].instructions, (
            f"{key} missing anti-halluc directive"
        )
    assert ANTI_HALLUC_TRIAGE in rows["triage"].instructions
```

**Core pattern (idempotency — verbatim mirror of `test_seed_admin.py:58-80`):**

```python
@pytest.mark.asyncio
async def test_upsert_agents_is_idempotent(session: AsyncSession) -> None:
    """D-22: re-running upsert_agents keeps row count at 4; ids stable; values overwritten."""
    await upsert_agents(session)
    await session.commit()
    rows_first = (await session.execute(select(AgentConfig))).scalars().all()
    assert len(rows_first) == 4
    ids_first = {r.key: r.id for r in rows_first}

    await upsert_agents(session)
    await session.commit()
    rows_second = (await session.execute(select(AgentConfig))).scalars().all()
    assert len(rows_second) == 4
    ids_second = {r.key: r.id for r in rows_second}
    assert ids_first == ids_second, "ids changed on re-seed (would be INSERT, not UPDATE)"
```

**Mock surface:**
- NONE — pure DB tests via `session` fixture.

**Differences from analog:**
- Tests 4 rows, not 1.
- No password hash / lowercase concerns.
- Asserts on `instructions` text content (analog has no instructions field).

---

### `tests/test_crm_client.py` (NEW — D-15 happy + error path)

**Analog:** No `httpx.AsyncClient` mock-transport precedent in `services/backend/`. The closest pattern is `tests/test_chatkit_endpoint_smoke.py` (monkeypatch + httpx-AsyncClient on the test side); on the production side, the request shape mirrors `services/crm/app/routers/orders.py:112-120`.

**Imports pattern:**

```python
from __future__ import annotations

import json
import uuid

import httpx
import pytest

from app.crm.client import CrmClient
```

**Core pattern (happy path — MockTransport):**

```python
@pytest.mark.asyncio
async def test_get_order_returns_order_dict() -> None:
    """D-15 happy: 200 OK -> typed Pydantic model, dumped to JSON-serialisable dict."""
    order_id = uuid.uuid4()
    fake_response = {
        "id": str(order_id),
        "customer_id": str(uuid.uuid4()),
        "customer_name": "Alice",
        "customer_email": "alice@example.com",
        "status": "shipped",
        "total_cents": 5000,
        "placed_at": "2026-05-04T12:00:00Z",
        "items": [],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == f"/api/orders/{order_id}"
        return httpx.Response(200, json=fake_response)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.get_order(order_id)
    assert result["id"] == str(order_id)
    assert "error" not in result


@pytest.mark.asyncio
async def test_get_order_404_returns_error_dict() -> None:
    """D-15 error: HTTPStatusError -> {error, message} dict (no exception)."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="Order not found")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.get_order(uuid.uuid4())
    assert result == {"error": 404, "message": "Order not found"}
```

**Mock surface:**
- `httpx.MockTransport` — the canonical httpx test pattern. NO `monkeypatch` needed; replaces the network layer entirely.

**Differences from analog:**
- Pure unit test — no DB, no FastAPI app, no SDK Runner.
- The `httpx.MockTransport` pattern is new to this codebase (verify at plan-write that the existing httpx pin supports it — `>=0.27` does).

---

### `tests/test_chatkit_server.py` (EXTENSION — AI-06, AI-07 invariants)

**Analog:** itself — `tests/test_chatkit_server.py:191-313` (existing source-grep + count-occurrence pattern). The Phase 5 additions mirror the existing `test_phase_5_swap_point_is_two_lines` shape.

**Edits** (add 2 new tests after line 314):

```python
def test_runner_call_has_no_session() -> None:
    """AI-06: respond() never passes Session=... to Runner.run_streamed (D-05)."""
    src = _read_server_source()
    assert "session=" not in src.lower().replace("agent_session", ""), (
        "AI-06 violation: Session=... kwarg found — D-05 mandates ChatKit-history-only memory"
    )
    # Stricter regex check
    pattern = re.compile(r"Runner\.run_streamed\([^)]*session\s*=", re.IGNORECASE | re.DOTALL)
    assert not pattern.search(src), (
        "AI-06 violation: Runner.run_streamed(session=...) — D-05 forbids"
    )


def test_runner_call_has_max_turns_and_filter() -> None:
    """AI-07: Runner.run_streamed receives max_turns=MAX_TURNS_PER_RUN and the
    handoff_input_filter / nest_handoff_history kwargs (D-06 + D-07)."""
    src = _read_server_source()
    assert "max_turns=MAX_TURNS_PER_RUN" in src, "D-06 violation: max_turns missing"
    assert "handoff_input_filter=" in src, "D-07 violation: handoff_input_filter missing"
    # nest_handoff_history is an SDK 0.15 beta — verify exact name at plan-write
    assert "nest_handoff_history=True" in src
```

**Test edit (D-19 reflection — once Phase 5 swap lands)** — UPDATE existing tests that reference the soon-deleted state:
- `test_echo_agent_has_locked_shape` (line 116) → DELETE (the field is gone).
- `test_echo_agent_built_with_settings_echo_stub_model` (line 135) → DELETE (the literal is gone).
- `test_no_persistrunhooks_phase5_swap_preserved` (line 269) → INVERT to `test_persistrunhooks_imported_phase5_post_swap` (assert `PersistRunHooks` IS present).

**Mock surface:** NONE — source-text grep; the file is read as text.

**Differences from analog:**
- Pure additions of grep-style tests; same pattern that already lives at lines 191-313.
- 3 deletions / inversions of Phase 4 tests that pin the (about-to-be-deleted) echo agent state.

---

### `tests/test_chatkit_endpoint_smoke.py` (EXTENSION — OBS-04 row counts)

**Analog:** itself — `tests/test_chatkit_endpoint_smoke.py:207-282` (the existing `test_post_chatkit_persists_thread_and_item_exactly_once`).

**Edit** — add ONE new test after line 282 (or extend the existing one with additional asserts; the planner can split for clarity):

```python
@pytest.mark.asyncio
async def test_one_message_writes_thread_items_and_turns(
    client: AsyncClient,
    session: AsyncSession,
    mock_runner_streamed: None,
) -> None:
    """OBS-04: a single user message produces:
       +1 chatkit_threads (Phase 4 invariant — already covered)
       +2 chatkit_items (1 user + 1 assistant — already covered)
       +1 turns (1 assistant Turn per agent invocation — D-09; D-16 user msg is NOT a Turn)
       +0..N tool_calls (depends on the fake's tool count — 0 for the existing fake)
    """
    pre_turns = (
        await session.execute(text("SELECT COUNT(*) FROM turns"))
    ).scalar()
    pre_tool_calls = (
        await session.execute(text("SELECT COUNT(*) FROM tool_calls"))
    ).scalar()

    # Re-use the existing flow from test_post_chatkit_persists_thread_and_item_exactly_once
    session_resp = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert session_resp.status_code == 200
    payload = _build_threads_create_payload("hi")
    headers = {"content-type": "application/json"}
    resp = await client.post("/api/chatkit", content=payload, headers=headers)
    assert resp.status_code == 200
    async for _ in resp.aiter_bytes():
        pass

    await session.commit()
    post_turns = (
        await session.execute(text("SELECT COUNT(*) FROM turns"))
    ).scalar()
    post_tool_calls = (
        await session.execute(text("SELECT COUNT(*) FROM tool_calls"))
    ).scalar()
    # Exactly 1 Turn (D-09 + D-16 — assistant only)
    assert (post_turns or 0) - (pre_turns or 0) == 1
    # 0 tool_calls — the fake stream events don't drive any tool calls
    assert (post_tool_calls or 0) - (pre_tool_calls or 0) == 0
```

**Mock surface:**
- The existing `mock_runner_streamed` fixture — already in place at lines 111-121 of the file.
- IMPORTANT: the existing fake stream does NOT exercise the agent loop (it returns a pre-made `RawResponsesStreamEvent`). PersistRunHooks lifecycle methods don't fire from this fake; the test will pass with `post_turns - pre_turns == 0` UNLESS the planner also rewires the fake to drive at least one agent turn through the SDK. Two options: (a) use a real Runner with a stub agent + a stub LLM client; (b) skip the +1 Turn assertion and only verify the cross-table consistency once Phase 6 / Phase 8 land an integration cassette. Planner: choose; flag in the plan's risks.

**Differences from analog (the existing test):**
- Adds 2 new pre/post counts (`turns`, `tool_calls`) on top of the existing `chatkit_threads` / `chatkit_items` counts.
- Same monkeypatch surface (`Runner.run_streamed`).
- Same `await session.commit()` session-isolation bridge already in place at line 267.

---

## Shared Patterns

### Authentication & per-request context

**Source:** `app/auth/user_session.py` (UserSession dataclass at line 63-75) + `app/api/chatkit.py:171-220` (router-level cookie dep + `AgentKitContext` ctor).

**Apply to:** every Phase 5 file that builds an `AgentKitContext` (test fixtures + `app/api/chatkit.py` ctor sites). Phase 5 ADDS NO new auth — `chatkit_protected_router` Depends(get_user_session) gates every agent-driving request; PersistRunHooks reads `ctx.user_session.conversation_id` exclusively (NEVER from any LLM-influenced source — security domain check 1).

### Error handling — D-15 error-as-tool-result

**Source:** RESEARCH §"D-15 (delegated)" — try/except `httpx.HTTPStatusError` returns `{"error": resp.status_code, "message": resp.text[:200]}` — applied in `app/crm/client.py` exactly once per method.

**Apply to:** every CrmClient method (`get_order`, `search_products`, `cancel_order`, `create_return`, ...).

```python
try:
    resp = await self._http.<method>(...)
    resp.raise_for_status()
    return <Pydantic model>.model_validate(resp.json()).model_dump(mode="json")
except httpx.HTTPStatusError as exc:
    return {"error": exc.response.status_code, "message": exc.response.text[:200]}
except httpx.HTTPError as exc:
    return {"error": "transport_error", "message": str(exc)[:200]}
```

PersistRunHooks captures the `{"error": ...}` dict in `tool_calls.error` (admin-only) AND the LLM sees the dict so it can apologise (D-15 + D-08 anti-halluc directive). NO retries. NO silent swallow.

### Validation — Pydantic v2 + `extra="forbid"` + concrete typed fields

**Source:** `app/api/chatkit.py:65-93` (Phase 4 example) + `services/crm/app/schemas/orders.py:15-44` (Phase 2 example).

**Apply to:** every `function_tool` input model in `app/crm_tools/*.py` (D-13) AND every Pydantic event in `app/pubsub/events.py` (D-12) AND every CRM response model in `app/crm/schemas.py` (D-15). Banned constructs are enforced by `make test-tool-schemas` (AI-04).

```python
class GetOrderStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_id: uuid.UUID                              # concrete type, no Dict[str, Any]
    # NO bare `list` — use `list[ConcreteType]`
    # NO `Optional[Union[A, B, C]]` (3+ branches)
```

### ORG_ID defaulting (ADR 0001)

**Source:** `app/persistence/base.py:17` `SINGLE_TENANT_ORG_ID` constant.

**Apply to:** every Phase 5 INSERT (PersistRunHooks Turn + ToolCall; `upsert_agents` AgentConfig — though the model column default already covers this; explicit pass for safety).

```python
self._ctx.db_session.add(Turn(
    id=turn_id,
    org_id=SINGLE_TENANT_ORG_ID,                  # explicit even though mapped_column has the default
    ...
))
```

### Logging — turn_id contextvar (D-20)

**Source:** `app/obs/logging.py:30-32` (`turn_id_var`) + `:86-92` (set/reset pattern via Token).

**Apply to:** `PersistRunHooks.on_agent_start` (set) + `on_agent_end` + `close_open_turn_with_error` (reset). Every log line emitted from inside an agent run carries `conversation_id` (already set by the Phase 4 chatkit handler) AND `turn_id` automatically.

```python
self._turn_var_token = turn_id_var.set(str(turn_id))   # in on_agent_start
# ... finally:
if self._turn_var_token is not None:
    turn_id_var.reset(self._turn_var_token)
    self._turn_var_token = None
```

### Make-target-driven seed (Phase 1 D-07 + Phase 3 D-01)

**Source:** `Makefile:154-190` (`seed: seed-crm seed-admin`) + `app/seed/run.py:31-46` (subcommand dispatcher).

**Apply to:** the new `seed-agents` Make target + the `app/seed/run.py` `agents` subcommand (D-22). One-line edit to `seed:` chain: `seed: seed-crm seed-admin seed-agents`.

```makefile
seed-agents: migrate-backend ## Seed the 4 default agent_configs rows (D-22 + AI-05)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run python -m app.seed.run agents
```

### Testing — pytest-asyncio + AsyncSession fixture

**Source:** `tests/conftest.py:81-134` (engine + session + client fixtures) + `tests/test_seed_admin.py` (DB-driven test pattern).

**Apply to:** every Phase 5 test that touches the DB. The `session: AsyncSession` fixture is the canonical entry point; `client: AsyncClient` is for HTTP smokes; both call `_truncate_all` so each test starts clean.

### Testing — monkeypatch external SDK at the call boundary

**Source:** `tests/test_chatkit_endpoint_smoke.py:111-121` (monkeypatch `agents.Runner.run_streamed`).

**Apply to:** any Phase 5 test that needs to bypass the real LLM. Phase 5 tests use the unit-mock layer (Phase 1 D-14) — DO NOT introduce cassette / real LLM until Phase 8 TEST-05.

| Mock target | Purpose |
|-------------|---------|
| `agents.Runner.run_streamed` | Bypass LLM in respond()-driving smoke tests |
| `openai.resources.models.AsyncModels.list` | Bypass /v1/models in lifespan AI-09 tests |
| `app.crm.client.CrmClient.<method>` | Bypass HTTP in tool unit tests (function_tool inner) |
| `httpx.MockTransport` | Bypass network in CrmClient tests directly |

---

## No Analog Found / Path Corrections

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| `services/backend/app/observability/metrics.py` | (path typo in upstream prompt) | NA | The existing path is `app/obs/metrics.py` (Phase 3). Phase 5 makes ZERO edits — fires `.labels().observe()` / `.inc()` calls FROM `app/agents/hooks.py` and `app/api/chatkit.py` AGAINST the existing collectors. NO new file. |
| `services/backend/app/agents/triage.py` | Agent factory function | NA (pure construction) | First Agent factory function in the repo. The Phase 4 echo agent (`app/chatkit/server.py:79-90`) is the closest construction-shape reference but it's not a factory, it's a field initializer. Use RESEARCH §"Subagent builders" (lines 392-437) as the canonical sketch. |
| `services/backend/app/agents/subagents/{order_lookup,catalog,returns}.py` | Same | NA | Same — first per-subagent factory functions. |
| `services/backend/app/agents/hooks.py` | RunHooks subclass | event-driven | First `RunHooks[...]` subclass in the repo. RESEARCH §"PersistRunHooks Skeleton" (lines 527-837) is the canonical full sketch — the planner can hand it to the executor verbatim. The closest LOCAL analog is `app/chatkit/store.py` for the SQLAlchemy add/execute(update()) shapes. |
| `services/backend/app/pubsub/bus.py` | asyncio pub/sub | event-driven | First in-process pub/sub primitive. RESEARCH §"ConversationBus Implementation" + ARCHITECTURE §3.7 are the canonical sketches. |
| `services/backend/app/crm/client.py` | HTTP client wrapper | request-response | First `httpx.AsyncClient` wrapper on the backend side. The closest production-side analog is the openai-python AsyncOpenAI usage in RESEARCH §"Code Examples §3"; the closest test-side analog is `httpx.MockTransport` (new pattern). |

---

## Metadata

**Analog search scope:**
- `services/backend/app/` (all subdirs — agents (target dir, NEW), api, auth, chatkit, crm (NEW), crm_tools (NEW), obs, persistence, pubsub (NEW), seed)
- `services/backend/tests/` (all 18 existing test files)
- `services/backend/alembic/versions/` (3 existing migrations)
- `services/crm/app/` (routers, schemas — to mirror REST contract on backend client side)

**Files scanned (read in this session):**
- 13 production files (`server.py`, `context.py`, `main.py`, `metrics.py`, `logging.py`, `db.py`, `settings.py`, `turn.py`, `tool_call.py`, `agent_config.py`, `conversation.py`, `admin_user.py`, `auth.py` admin, `seed/admin.py`, `seed/run.py`, plus persistence `__init__.py` + `base.py`)
- 4 test files (`conftest.py`, `test_chatkit_endpoint_smoke.py`, `test_chatkit_server.py`, `test_chatkit_context.py`, `test_seed_admin.py`, plus partial `test_attachment_validation.py` + `test_chatkit_session.py`)
- 4 CRM files (`main.py`, `routers/{orders,products,returns}.py`, `schemas/{orders,products,returns}.py`)
- 2 alembic migrations (`fe8a89f34ed5`, `6e31ce6ff11f`)
- Makefile (sections 100-191 — test + seed targets)
- The full 05-CONTEXT.md (one shot) + 05-RESEARCH.md sections lines 363-528, 527-877, 878-1289, 1290-1684 (4 non-overlapping reads of the large file)

**Pattern extraction date:** 2026-05-04

**Confidence:** HIGH — every locked file has at least one concrete code excerpt the executor can copy directly; the 6 NEW-pattern files (factory, repo, hooks, bus, events, crm.client + schemas) all have verbatim or near-verbatim sketches in 05-RESEARCH.md to fall back on, and the executor's RESEARCH.md pointers in each section make the lift mechanical.
