# Architecture Research

**Domain:** Multi-microservice AI customer-support scaffold (ChatKit + Agents SDK + FastAPI + React)
**Researched:** 2026-05-01
**Confidence:** HIGH

> Verified against OpenAI's `chatkit-python`, `openai-agents-python`, and `openai-chatkit-advanced-samples` (`examples/customer-support`) on Context7. Cross-checked with the locked decisions in `.planning/PROJECT.md` and `PROJECT_KICKOFF.md`.

---

## 1. System Overview

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│                              FRONTEND TIER (React)                               │
│  ┌──────────────────────────┐                ┌─────────────────────────────────┐ │
│  │ services/user-frontend/  │                │ services/admin-frontend/        │ │
│  │  - Pre-chat name screen  │                │  - Sidebar layout (TailAdmin)   │ │
│  │  - <ChatKit /> component │                │  - Dashboard / Conversations /  │ │
│  │  - useChatKit() hook     │                │    Agents pages                 │ │
│  └────────────┬─────────────┘                └─────────────┬───────────────────┘ │
│   POST /api/chatkit/session   (REST)              REST  +  WS /api/admin/ws/...  │
│   POST /api/chatkit            (SSE / streaming)        Bearer JWT               │
└────────────┬─────────────────────────────────────────────┬───────────────────────┘
             │                                             │
             ▼                                             ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│                             MAIN BACKEND (FastAPI)                               │
│                            services/backend/app/                                 │
│ ┌──────────────────────────────────────────────────────────────────────────────┐ │
│ │ HTTP / WS layer (api/)                                                       │ │
│ │   chatkit_router  │  admin_router  │  ws_router  │  health  │  /metrics      │ │
│ └────────┬───────────────────┬────────────────┬─────────────────────────────┬──┘ │
│          ▼                   ▼                ▼                             │    │
│ ┌──────────────────┐  ┌────────────────┐ ┌──────────────────┐               │    │
│ │ chatkit/         │  │ agents/        │ │ pubsub/          │               │    │
│ │  AgentKitServer  │──│  triage_agent  │ │ ConversationBus  │◄──────────────┘    │
│ │  (ChatKitServer) │  │  order_agent   │ │ (in-process,     │                    │
│ │  respond/action  │  │  catalog_agent │ │  asyncio queues) │                    │
│ │  PgChatKitStore  │  │  returns_agent │ │  + WS fan-out    │                    │
│ └────────┬─────────┘  │  RunHooks      │ └──────────────────┘                    │
│          │            │  ToolHooks     │                                         │
│          │            └────┬───────────┘                                         │
│          │                 │                                                     │
│ ┌────────▼─────────────────▼──────────────────────────────────────────────────┐  │
│ │ persistence/  (SQLAlchemy 2 async)                                          │  │
│ │   models: Conversation, Turn, ToolCall, AgentConfig, AdminUser              │  │
│ │   repositories/services + Alembic migrations                                │  │
│ └────────────┬──────────────────────────┬─────────────────────────────────────┘  │
│              ▼                          ▼                                        │
│ ┌────────────────────┐        ┌────────────────────┐                             │
│ │ obs/  (logs, mtrx) │        │ crm/  (HTTP client │                             │
│ │  Prometheus regs   │        │  for Dummy CRM)    │                             │
│ └────────────────────┘        └─────────┬──────────┘                             │
└──────────────────────────────────────────┼───────────────────────────────────────┘
                                           ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│                        DATA + INFRA TIER (Docker network)                        │
│  ┌──────────────┐ ┌──────────────┐ ┌────────────────┐ ┌────────────────────────┐ │
│  │ Postgres     │ │ Redis        │ │ services/crm/  │ │ Prometheus + Grafana   │ │
│  │ (source of   │ │ (JWT denyl., │ │  Dummy CRM     │ │  scrapes /metrics      │ │
│  │  truth)      │ │  rate-limit) │ │  REST API      │ │                        │ │
│  └──────────────┘ └──────────────┘ └────────────────┘ └────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────────┘
```

### Component Responsibilities

| Component | Owns | Speaks |
|-----------|------|--------|
| **user-frontend** | Pre-chat name capture, ChatKit React widget, session bootstrap | REST → backend (`/api/chatkit/session`, `/api/chatkit`) |
| **admin-frontend** | Login, Dashboard, Conversations, Agents pages, live-stream UI | REST + WS → backend (`/api/admin/*`, `/api/admin/ws/conversations/{id}`) |
| **backend / chatkit** | Hosts `ChatKitServer.respond()`, ChatKit Store backed by Postgres | In-process to `agents/` and `persistence/` |
| **backend / agents** | Triage agent + 3 subagents, function-tools, RunHooks for observability | In-process to `crm/` (via tools), `persistence/`, `pubsub/` |
| **backend / persistence** | SQLAlchemy 2 async models, repos, Alembic migrations | Postgres |
| **backend / pubsub** | In-process `ConversationBus` — fan-out of turn/tool events to WS subscribers | Asyncio queues |
| **backend / obs** | Structured JSON logs, Prometheus registry, custom histograms | stdout, `/metrics` |
| **backend / crm client** | Async httpx wrapper around Dummy CRM | REST → `services/crm` |
| **services/crm** | Catalog, orders, returns endpoints; Postgres-backed | Own Postgres schema |
| **infra/postgres** | System of record for conversations, turns, tool calls, agent config, admin users | — |
| **infra/redis** | JWT denylist, optional caching | — |
| **prometheus / grafana** | Scrape `/metrics`, render dashboards | — |

**Boundary rules:**
- **Only the backend writes to Postgres.** Admin reads through backend REST. CRM has its *own* Postgres schema (separate database or separate schema in same instance — see §10).
- **WebSocket is admin-only.** User chat uses ChatKit's own SSE streaming; nowhere else uses WS.
- **ChatKit is transport, not system of record.** Postgres-backed `Store` makes the backend DB authoritative. Admin queries our normalised tables, not ChatKit's `data JSONB` blob.

---

## 2. Monorepo Layout

```
agentkit_scaffold_tech_demo/
├── Makefile                          # Canonical entry point for all dev/ops
├── docker-compose.yml                # Base composition (all services)
├── docker-compose.override.yml       # Local-dev overrides (mounts, hot-reload)
├── docker-compose.demo.yml           # Demo profile (built images, no mounts)
├── .env.example                      # Template; copy to .env (root) for compose
├── .editorconfig
├── .gitignore
├── .planning/                        # GSD planning + research outputs
├── docs/                             # Architecture diagrams, ADRs, demo script
│   ├── adr/                          # Architecture Decision Records
│   └── demo-walkthrough.md
├── infra/                            # Operator-facing infra config
│   ├── postgres/init.sql             # Backend + CRM DBs/users at first boot
│   ├── prometheus/prometheus.yml     # Scrape config (backend:8000/metrics, etc.)
│   └── grafana/
│       ├── provisioning/             # Datasource + dashboard provisioning
│       └── dashboards/agentkit.json  # Provisioned demo dashboard
├── scripts/                          # Bash helpers shelled out to by Makefile
│   ├── seed-crm.py                   # Populates CRM Postgres from parsed_data/
│   ├── seed-admin.py                 # Creates first admin from .env credentials
│   └── wait-for-postgres.sh
├── api_products_maslotom.py          # Reference parser (keep in repo root, read-only)
├── parsed_data/                      # Output from running the parser (gitignored)
└── services/
    ├── backend/                      # Python 3.12 / FastAPI (see §3)
    │   ├── pyproject.toml            # uv-managed
    │   ├── uv.lock
    │   ├── alembic.ini
    │   ├── Dockerfile
    │   ├── .env.example
    │   ├── alembic/
    │   │   ├── env.py                # Async migrations bridge
    │   │   └── versions/
    │   ├── app/                      # See §3 for full breakdown
    │   └── tests/
    ├── crm/                          # Python 3.12 / FastAPI (see §8)
    │   ├── pyproject.toml
    │   ├── Dockerfile
    │   ├── alembic/
    │   ├── app/
    │   └── tests/
    ├── user-frontend/                # React 19 + Vite + ChatKit (intentionally minimal)
    │   ├── package.json
    │   ├── pnpm-lock.yaml
    │   ├── vite.config.ts
    │   ├── Dockerfile                # Multi-stage: build → nginx
    │   ├── nginx.conf                # SPA + reverse-proxy /api/* → backend
    │   └── src/
    │       ├── main.tsx
    │       ├── App.tsx               # Routes between NameScreen and ChatScreen
    │       ├── components/
    │       │   ├── NameScreen.tsx    # Single input, stores name in sessionStorage
    │       │   └── ChatScreen.tsx    # Renders <ChatKit control={control} />
    │       └── hooks/useChat.ts      # useChatKit + getClientSecret(name)
    └── admin-frontend/               # React 19 + Vite + Tailwind + TailAdmin pattern
        ├── package.json
        ├── vite.config.ts
        ├── Dockerfile
        ├── nginx.conf
        └── src/
            ├── main.tsx
            ├── routes.tsx            # Router (Login / Dashboard / Conversations / Agents)
            ├── lib/
            │   ├── api.ts            # Typed REST client (see §5)
            │   └── ws.ts             # WS client wrapper (see §5)
            ├── pages/
            │   ├── LoginPage.tsx
            │   ├── DashboardPage.tsx
            │   ├── ConversationsListPage.tsx
            │   ├── ConversationDetailPage.tsx       # 2-card layout
            │   └── AgentsPage.tsx
            └── components/
                ├── layout/ {Sidebar, TopBar}
                ├── chat/  {ChatBubble, TurnMetadataDrawer}
                └── widgets/ {StatCard, TimeSeriesChart}
```

### Directory rationale

- **`services/<name>/` per microservice** — every service owns its `Dockerfile`, dependencies, and tests. Forking a commercial project is `cp -R services/backend client-project/` plus replacing `services/crm/`.
- **`infra/` is operator config**, not application code. Volumes mount these read-only into Postgres/Prometheus/Grafana containers.
- **`scripts/`** is shelled out to by Makefile targets; not imported by any service.
- **Root `Makefile` + root `docker-compose.yml`** are the only "monorepo glue." No per-service Makefile.
- **No top-level `packages/shared/`.** Per the kickoff, the AI portion must stay idiomatic. Sharing types between Python backend and TS frontends via a shared package would create coupling the fork story doesn't want. We hand-write minimal TS types (see §3.3).

### Shared linting / formatting

| Concern | Where | Tool |
|---------|-------|------|
| Python lint+format | `services/backend/` and `services/crm/` each have their own `pyproject.toml` config; **identical Ruff + mypy config** copy-pasted between them so forks stay clean | Ruff, mypy |
| TS lint+format | `services/admin-frontend/` and `services/user-frontend/` each pin `eslint` and `prettier`; admin is the canonical config, user copies | ESLint, Prettier |
| Pre-commit | Root-level `.pre-commit-config.yaml` runs Ruff/Prettier on changed files only | pre-commit |
| Editor settings | Root `.editorconfig` | — |

**Why per-service configs over a root one:** root configs would force every fork to delete or move them. Identical-but-duplicated configs are a *feature* — each service is self-contained.

---

## 3. Main Backend Internal Architecture

### 3.1 Module shape

```
services/backend/app/
├── main.py                   # FastAPI app factory, lifespan, router registration, /metrics
├── settings.py               # pydantic-settings (.env)
├── api/                      # HTTP+WS layer — thin handlers, validation, no business logic
│   ├── deps.py               # Depends(...) — get_session, get_current_admin, get_chatkit_server
│   ├── chatkit.py            # POST /api/chatkit (ChatKit endpoint), POST /api/chatkit/session,
│   │                         #   /api/chatkit/refresh, /api/chatkit/attachments/* (proxy)
│   ├── admin/
│   │   ├── auth.py           # POST /api/admin/auth/login (JWT issue), /logout, /me
│   │   ├── conversations.py  # GET list (filters, pagination), GET detail (turns + tool calls)
│   │   ├── agents.py         # GET/PUT /api/admin/agents (model + instructions)
│   │   ├── stats.py          # GET /api/admin/stats/* (dashboard)
│   │   └── ws.py             # WS /api/admin/ws/conversations/{id}
│   └── health.py             # GET /api/health
├── chatkit/                  # ChatKit integration (transport layer for AI)
│   ├── server.py             # AgentKitServer(ChatKitServer) — respond() / action()
│   ├── store.py              # PgChatKitStore(Store) — backed by SQLAlchemy
│   ├── context.py            # AgentKitContext (extends chatkit.agents.AgentContext)
│   └── attachments.py        # Local-disk attachment storage (volume-mounted)
├── agents/                   # Agents SDK setup (the AI brain)
│   ├── factory.py            # build_triage_agent(session) — loads AgentConfig from DB
│   ├── triage.py             # triage_agent definition + handoff wiring
│   ├── subagents/
│   │   ├── order_lookup.py   # order_agent + tools.order
│   │   ├── catalog_qa.py     # catalog_agent + tools.catalog
│   │   └── returns.py        # returns_agent + tools.returns
│   ├── tools/                # @function_tool decorated functions
│   │   ├── order.py          # get_order_status, place_order, cancel_order
│   │   ├── catalog.py        # search_catalog, get_product
│   │   └── returns.py        # initiate_return, list_returnable_items
│   ├── hooks.py              # PersistRunHooks (RunHooks) — see §3.6
│   └── prompts.py            # Centralised default prompt strings (DB-overridable)
├── crm/                      # HTTP client for the Dummy CRM
│   ├── client.py             # CrmClient (httpx.AsyncClient)
│   └── schemas.py            # Pydantic models matching CRM response shapes
├── persistence/              # SQLAlchemy 2 + Alembic
│   ├── db.py                 # engine, async_sessionmaker, get_session() dep
│   ├── base.py               # DeclarativeBase
│   ├── models/
│   │   ├── conversation.py   # Conversation, Turn, ToolCall
│   │   ├── agent.py          # AgentConfig (configurable via admin)
│   │   ├── admin.py          # AdminUser
│   │   └── chatkit_blobs.py  # ChatKitThreadRow, ChatKitItemRow (raw Store backing)
│   └── repositories/
│       ├── conversation_repo.py
│       ├── agent_repo.py
│       └── admin_repo.py
├── pubsub/                   # In-process event bus for live admin streaming
│   ├── bus.py                # ConversationBus (asyncio.Queue per subscriber)
│   └── events.py             # Pydantic event models (TurnStarted, TokenDelta, ...)
├── auth/                     # JWT
│   ├── jwt.py                # encode/decode, password hashing (bcrypt/argon2)
│   └── middleware.py         # Bearer extraction + admin lookup
├── obs/                      # Observability primitives
│   ├── logging.py            # structlog config (JSON, correlation IDs)
│   └── metrics.py            # Prometheus collectors (histograms, counters)
└── seed/                     # Idempotent seeders called from Makefile
    ├── admin.py
    └── agents.py             # Seeds default 4 agents (triage + 3) on boot
```

### 3.2 ChatKit ↔ FastAPI mounting

ChatKit's official pattern is *not* a sub-app — it's a single POST handler that delegates to `ChatKitServer.process()`. Verified pattern from the customer-support example (HIGH confidence):

```python
# app/api/chatkit.py
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from chatkit.server import StreamingResult

router = APIRouter(prefix="/api/chatkit", tags=["chatkit"])

@router.post("")  # POST /api/chatkit
async def chatkit_endpoint(
    request: Request,
    server = Depends(get_chatkit_server),
    user_ctx: ChatKitUserContext = Depends(get_chatkit_context),
):
    payload = await request.body()
    result = await server.process(payload, user_ctx)
    if isinstance(result, StreamingResult):
        return StreamingResponse(result, media_type="text/event-stream")
    return Response(content=result.json, media_type="application/json")

@router.post("/session")
async def create_session(body: SessionCreateBody) -> SessionResponse:
    """Issue a ChatKit client_secret bound to a user-name + new conversation_id."""
    # 1. Insert a new Conversation row in our DB (capturing user_name)
    # 2. Call openai.chatkit.sessions.create(...)
    # 3. Return { client_secret, conversation_id }
```

**Architectural choice:** mount as `APIRouter`, not as a Starlette sub-app or separate ASGI app. The advanced-samples customer-support demo uses exactly this pattern. Sub-app mounting buys nothing here and breaks shared middleware (CORS, JWT, request ID).

### 3.3 ChatKit server class

```python
# app/chatkit/server.py
from chatkit.server import ChatKitServer
from chatkit.agents import ResponseStreamConverter, stream_agent_response
from agents import Runner

class AgentKitServer(ChatKitServer[ChatKitUserContext]):
    def __init__(self, store: PgChatKitStore, attachments: AttachmentStore,
                 agents_factory: AgentFactory, bus: ConversationBus):
        super().__init__(store=store, attachment_store=attachments)
        self._agents_factory = agents_factory
        self._bus = bus

    async def respond(
        self,
        thread,                              # chatkit ThreadMetadata
        item,                                # UserMessageItem | None
        context: ChatKitUserContext,
    ):
        # 1. Build a per-request Agent context that bundles DB session, bus, etc.
        agent_ctx = AgentKitContext.build(
            thread=thread,
            request_context=context,
            store=self.store,
            bus=self._bus,
        )

        # 2. Load history into Agents-SDK input format (chatkit.agents helper)
        items_page = await self.store.load_thread_items(thread.id, after=None,
                                                       limit=20, order="desc",
                                                       context=context)
        input_items = await self._converter.to_agent_input(reversed(items_page.data))

        # 3. Build triage agent fresh per request — pulls latest AgentConfig from DB
        triage = await self._agents_factory.build_triage(agent_ctx.db)

        # 4. Run with streaming + RunHooks
        result = Runner.run_streamed(
            triage, input_items,
            context=agent_ctx,
            hooks=PersistRunHooks(agent_ctx),
        )

        # 5. Emit ChatKit ThreadStreamEvent shapes via helper
        async for ev in stream_agent_response(agent_ctx, result,
                                              converter=ResponseStreamConverter()):
            yield ev
```

The `chatkit.agents.stream_agent_response` helper is the official bridge between Agents SDK streaming events and ChatKit's `ThreadStreamEvent` wire format. Use it — do not reimplement.

### 3.4 Agents SDK layout

**Each subagent owns a curated tool subset** — verified pattern (HIGH confidence). Subagents are not given a hand to the CRM directly; they expose business-meaningful tools:

```python
# app/agents/subagents/order_lookup.py
from agents import Agent, function_tool, RunContextWrapper
from app.agents.tools.order import get_order_status, cancel_order

def build_order_agent(model: str, instructions: str) -> Agent[AgentKitContext]:
    return Agent[AgentKitContext](
        name="OrderLookupAgent",
        model=model,
        instructions=instructions,
        tools=[get_order_status, cancel_order],   # subset — not place_order, not catalog
    )

# app/agents/triage.py
def build_triage_agent(model, instructions, *, order, catalog, returns):
    return Agent[AgentKitContext](
        name="TriageAgent",
        model=model,
        instructions=instructions,
        handoffs=[order, catalog, returns],
    )

# app/agents/factory.py
class AgentFactory:
    async def build_triage(self, db: AsyncSession) -> Agent:
        cfgs = await AgentRepo(db).get_all()
        order   = build_order_agent(cfgs["order"].model, cfgs["order"].instructions)
        catalog = build_catalog_agent(cfgs["catalog"].model, cfgs["catalog"].instructions)
        returns = build_returns_agent(cfgs["returns"].model, cfgs["returns"].instructions)
        return build_triage_agent(cfgs["triage"].model, cfgs["triage"].instructions,
                                  order=order, catalog=catalog, returns=returns)
```

**Why factory-per-request, not module-level singleton:** agent config (model + prompt) is editable from the admin panel. Building per-request reads the live config so admin changes apply on the *next* user message — no restart.

**Per-conversation state** flows via Agents SDK's `RunContextWrapper[AgentKitContext]`. Tools access:
```python
@function_tool
async def get_order_status(ctx: RunContextWrapper[AgentKitContext], order_id: str) -> dict:
    crm = ctx.context.crm                      # shared CrmClient
    return await crm.get_order(order_id)
```

### 3.5 Persistence layer

**Stack:** SQLAlchemy 2.0 async + asyncpg + Alembic. Verified current best practice (HIGH confidence) — see [SQLAlchemy 2 + Alembic + FastAPI guide](https://berkkaraal.com/blog/2024/09/19/setup-fastapi-project-with-async-sqlalchemy-2-alembic-postgresql-and-docker/) and [Async backend guide](https://dev.to/rosewabere/building-a-production-grade-async-backend-with-fastapi-sqlalchemy-postgresql-and-alembic-2ca4).

**Pattern: Repository + Service.** Repositories hide SQL; routers depend on repositories via FastAPI `Depends(...)`. Services are introduced **only** when logic spans multiple repositories — for v1 most flows are single-repo and routers can call repos directly. This avoids "service layer that just calls repo.method()" smell.

**Models (canonical schema):**

```python
# Our normalised tables (the source of truth for admin/observability)
class Conversation(Base):
    id: Mapped[UUID]                           # also used as ChatKit thread_id
    user_name: Mapped[str]                     # captured from pre-chat name screen
    created_at, ended_at, last_activity_at: Mapped[datetime]
    title: Mapped[str | None]                  # ChatKit-generated thread title

class Turn(Base):
    id, conversation_id, agent_name: Mapped[...]
    role: Mapped[str]                          # "user" | "assistant"
    content: Mapped[str]                       # rendered text (for admin chat view)
    started_at, completed_at: Mapped[datetime]
    duration_ms: Mapped[int | None]
    input_tokens, output_tokens, total_tokens: Mapped[int | None]
    model: Mapped[str | None]                  # which model actually ran

class ToolCall(Base):
    id, turn_id, tool_name: Mapped[...]
    arguments_json: Mapped[dict]
    result_json: Mapped[dict | None]
    started_at, completed_at: Mapped[datetime]
    duration_ms: Mapped[int]
    error: Mapped[str | None]

class AgentConfig(Base):
    id: Mapped[UUID]
    key: Mapped[str]                           # "triage" | "order" | "catalog" | "returns"
    display_name, model, instructions: Mapped[str]
    updated_at, updated_by_admin_id: Mapped[...]

class AdminUser(Base):
    id, email, password_hash, created_at, last_login_at: Mapped[...]

# ChatKit Store backing — separate raw tables
class ChatKitThreadRow(Base):
    id: Mapped[str]                            # ChatKit thread ID = Conversation.id
    user_id: Mapped[str]                       # = user_name (single-tenant)
    created_at: Mapped[datetime]
    data: Mapped[dict]                         # JSONB blob (ChatKit ThreadMetadata)

class ChatKitItemRow(Base):
    id: Mapped[str]
    thread_id: Mapped[str]
    user_id: Mapped[str]
    created_at: Mapped[datetime]
    data: Mapped[dict]                         # JSONB blob (ChatKit ThreadItem)
```

**Two-table strategy is intentional.** ChatKit's docs explicitly recommend *"prefer serializing thread items as JSON so schema changes do not break storage"* (verified, HIGH confidence — see Postgres Store example in chatkit-python docs). So `chatkit_items` stays JSONB. **Our** normalised tables (`turns`, `tool_calls`) are written *in addition* via RunHooks. Admin queries the normalised tables; ChatKit reads the JSONB tables. They share `conversation_id`/`thread_id`.

### 3.6 Observability layer — RunHooks as the persistence trigger

**This is the load-bearing pattern.** Verified against `agents.RunHooks` API (HIGH confidence):

```python
# app/agents/hooks.py
class PersistRunHooks(RunHooks[AgentKitContext]):
    def __init__(self, ctx: AgentKitContext):
        self._ctx = ctx
        self._turn_id: UUID | None = None
        self._tool_starts: dict[str, datetime] = {}

    async def on_agent_start(self, context, agent):
        self._turn_id = uuid4()
        self._turn_started_at = datetime.utcnow()
        await self._ctx.repos.turns.insert_pending(
            id=self._turn_id, conversation_id=self._ctx.conversation_id,
            agent_name=agent.name, started_at=self._turn_started_at,
            model=agent.model,
        )
        await self._ctx.bus.publish(self._ctx.conversation_id,
                                    TurnStarted(turn_id=self._turn_id, agent=agent.name))

    async def on_tool_start(self, context, agent, tool):
        self._tool_starts[tool.name] = datetime.utcnow()

    async def on_tool_end(self, context, agent, tool, result):
        started = self._tool_starts.pop(tool.name)
        completed = datetime.utcnow()
        await self._ctx.repos.tool_calls.insert(
            turn_id=self._turn_id, tool_name=tool.name,
            arguments_json=context.last_tool_arguments,   # captured by hook
            result_json=_safe_json(result),
            started_at=started, completed_at=completed,
            duration_ms=int((completed - started).total_seconds() * 1000),
        )
        await self._ctx.bus.publish(self._ctx.conversation_id,
                                    ToolCallCompleted(turn_id=self._turn_id, tool=tool.name))
        # Prometheus
        TOOL_CALL_DURATION.labels(tool=tool.name).observe(...)

    async def on_handoff(self, context, from_agent, to_agent):
        await self._ctx.bus.publish(self._ctx.conversation_id,
                                    Handoff(turn_id=self._turn_id,
                                            frm=from_agent.name, to=to_agent.name))

    async def on_agent_end(self, context, agent, output):
        u = context.usage                       # aggregate Usage from RunContextWrapper
        await self._ctx.repos.turns.complete(
            turn_id=self._turn_id, content=str(output),
            completed_at=datetime.utcnow(),
            input_tokens=u.input_tokens, output_tokens=u.output_tokens,
            total_tokens=u.total_tokens,
        )
        TURN_DURATION.labels(agent=agent.name).observe(...)
        await self._ctx.bus.publish(self._ctx.conversation_id,
                                    TurnCompleted(turn_id=self._turn_id, ...))
```

**Why RunHooks, not Agents SDK Sessions / SQLAlchemy session memory:**
- Agents SDK has `AsyncSQLiteSession`/SQLAlchemy session backends, but those store *agent input/output*, not the rich tool-call/timing/token metadata the admin panel demands.
- ChatKit's `Store.add_thread_item` will be triggered by `chatkit.agents.stream_agent_response` for each ThreadItem — that captures the conversation. But it doesn't separately capture *per-tool* timings.
- RunHooks is the official extension point for cross-cutting observation across handoffs and tool calls. Verified.

### 3.7 Live admin streaming — `ConversationBus`

**Decision: in-process pub/sub via asyncio queues. NOT Postgres LISTEN/NOTIFY, NOT Redis pub/sub.**

Reasoning:
- The backend is a single process for v1 (single-tenant, no horizontal scaling promised).
- Hooks already run in the same process that's about to push to WS — no IPC needed.
- Postgres LISTEN/NOTIFY ([reference](https://medium.com/@diwasb54/real-time-communication-with-postgresql-listen-notify-and-fastapi-0bfedf66be13)) and Redis pub/sub are valuable when *multiple* backend processes need to share events. Adding either now is premature and bloats the fork story.
- If a commercial fork ever scales out, swapping `ConversationBus` for the Redis-broadcaster equivalent is a single-file change.

```python
# app/pubsub/bus.py
class ConversationBus:
    def __init__(self):
        self._subs: dict[UUID, set[asyncio.Queue]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def subscribe(self, conv_id: UUID) -> asyncio.Queue:
        q = asyncio.Queue(maxsize=256)
        async with self._lock:
            self._subs[conv_id].add(q)
        return q

    async def unsubscribe(self, conv_id: UUID, q: asyncio.Queue):
        async with self._lock:
            self._subs[conv_id].discard(q)

    async def publish(self, conv_id: UUID, event: ConversationEvent):
        for q in list(self._subs.get(conv_id, ())):
            try: q.put_nowait(event)
            except asyncio.QueueFull: pass     # drop on backpressure
```

**WebSocket endpoint:**

```python
# app/api/admin/ws.py
@router.websocket("/ws/conversations/{conversation_id}")
async def conversation_ws(websocket: WebSocket, conversation_id: UUID,
                          admin: AdminUser = Depends(get_admin_for_ws)):
    await websocket.accept()
    queue = await bus.subscribe(conversation_id)
    try:
        # 1. Send hydration snapshot (current turns + tool calls)
        snapshot = await ConversationRepo(db).get_full_history(conversation_id)
        await websocket.send_json({"type": "snapshot", "data": snapshot.model_dump()})
        # 2. Stream live events
        while True:
            event = await queue.get()
            await websocket.send_json({"type": event.type, "data": event.model_dump()})
    except WebSocketDisconnect:
        pass
    finally:
        await bus.unsubscribe(conversation_id, queue)
```

**WS auth pattern:** browsers can't set `Authorization` headers on WS. Two acceptable patterns; pick (a):
- **(a) Subprotocol JWT:** client passes JWT via `Sec-WebSocket-Protocol: Bearer.<token>`, server reads on accept.
- (b) Short-lived ticket: REST endpoint returns one-time ticket; WS opens with `?ticket=...`. More moving parts.

### 3.8 Auth

- Admin REST + WS: JWT via `Authorization: Bearer <token>`. HS256 signing key in `.env`. 24-hour TTL. Optional Redis denylist for logout.
- ChatKit `/api/chatkit` and `/api/chatkit/session`: **public** — protected only by ChatKit's own session token mechanism. The user-facing app calls `/api/chatkit/session` to obtain a `client_secret`; ChatKit verifies that token going forward. Verified pattern (HIGH confidence) from chatkit-js and chatkit-python docs.
- Per-conversation user identity = the name string captured pre-chat. Stored on `Conversation.user_name` at session-create time (not by ChatKit; we own it).

> **§3.8 Authentication Strategy (Phase 4 amendment)** — Earlier drafts framed `/api/chatkit*` as "public; ChatKit's own session token authenticates." Phase 4 resolved this in favor of Pitfall #11's stricter posture: a server-issued, HttpOnly, sliding-TTL signed JWT cookie (`agentkit_user_session`, scoped to `Path=/api/chatkit`) authenticates every chat request. The pre-chat name screen submits `{user_name}` to `POST /api/chatkit/session`, which (a) inserts a `Conversation` row, (b) issues `Set-Cookie`, and (c) returns `{conversation_id}` (self-hosted ChatKit; no `client_secret`). All subsequent `/api/chatkit*` requests are gated by router-level `Depends(get_user_session)`. Idle ≥1h → cookie expired → 401 → FE re-prompts the name screen. Commercial forks swap the cookie issuance + verification module without touching the chat path.

### 3.9 Settings

```python
# app/settings.py
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
    # Database
    database_url: PostgresDsn
    # Redis (optional)
    redis_url: RedisDsn | None = None
    # OpenAI
    openai_api_key: SecretStr
    chatkit_workflow_id: str | None = None     # if using a hosted workflow
    # Auth
    jwt_secret: SecretStr
    jwt_ttl_hours: int = 24
    # Admin bootstrap
    bootstrap_admin_email: EmailStr
    bootstrap_admin_password: SecretStr
    # CRM
    crm_base_url: HttpUrl
    # Observability
    log_level: str = "INFO"
    log_format: Literal["json", "console"] = "json"
```

---

## 4. Admin ↔ Backend Contract

All paths are prefixed `/api/admin/`. JWT bearer required on every route except `auth/login`.

### 4.1 REST surface

| Method | Path | Body / Query | Returns |
|--------|------|--------------|---------|
| POST | `auth/login` | `{ email, password }` | `{ access_token, expires_at }` |
| POST | `auth/logout` | — | 204 |
| GET | `auth/me` | — | `AdminUser` |
| GET | `conversations` | `?from&to&user_name&agent&min_turns&max_turns&page&page_size` | `Page<ConversationListItem>` |
| GET | `conversations/{id}` | — | `ConversationDetail { conversation, turns[], tool_calls[] (grouped under turns) }` |
| GET | `agents` | — | `AgentConfig[]` |
| GET | `agents/{key}` | — | `AgentConfig` |
| PUT | `agents/{key}` | `{ model?, instructions? }` | `AgentConfig` |
| GET | `stats/overview` | `?range=24h\|7d\|30d` | `{ conversations, total_turns, total_tool_calls, avg_turns_per_conv, avg_turn_duration_ms }` |
| GET | `stats/volume` | `?range&bucket` | `{ buckets: [{t, count}] }` |
| GET | `stats/latency` | `?range` | `{ p50_ms, p95_ms, by_agent: [{agent, p50, p95}] }` |
| GET | `stats/tool-usage` | `?range` | `{ tools: [{tool, count, avg_ms}] }` |

**Response shapes** are Pydantic models in `app/api/admin/schemas.py`. The admin frontend hand-writes matching TypeScript interfaces in `src/lib/api.ts`. We do not auto-generate via OpenAPI for v1 — keeps the fork story simpler.

### 4.2 WebSocket protocol

`WS /api/admin/ws/conversations/{conversation_id}`

Subprotocol: `Bearer.<jwt>`.

**Frame shape (server → client only — clients send no frames after connect):**

```jsonc
// On connect:
{ "type": "snapshot", "data": { conversation, turns: [...], tool_calls_by_turn: {...} } }

// Live events:
{ "type": "turn_started",      "data": { turn_id, agent, started_at } }
{ "type": "tool_call_started", "data": { turn_id, tool, arguments, started_at } }
{ "type": "tool_call_completed","data": { turn_id, tool, result, duration_ms } }
{ "type": "handoff",           "data": { turn_id, from, to } }
{ "type": "token_delta",       "data": { turn_id, delta } }     // optional, off by default
{ "type": "turn_completed",    "data": { turn_id, completed_at, duration_ms, total_tokens } }
{ "type": "conversation_ended","data": {} }
```

**Token deltas are optional.** They're not required by any milestone screen — admin-side metadata view shows completed turns. Defaulting them off keeps WS chatter low; turn it on by query param `?include_token_deltas=true` for live demos.

---

## 5. User Frontend ↔ Backend Contract

| Endpoint | Method | Notes |
|----------|--------|-------|
| `/api/chatkit/session` | POST | Body: `{ user_name }`. Response: `{ client_secret, conversation_id }`. Backend creates the `Conversation` row here so `user_name` is bound before any messages flow. |
| `/api/chatkit/refresh` | POST | Body: `{ current_client_secret }`. ChatKit standard refresh. |
| `/api/chatkit` | POST | ChatKit transport — payload is opaque; backend forwards to `ChatKitServer.process()`. |
| `/api/chatkit/attachments/{id}/upload` | POST/PUT | Multipart upload; backend writes to mounted volume + records in `chatkit_attachments` table. |
| `/api/chatkit/attachments/{id}/content` | GET | Streams file back with cache headers. Pattern verified from advanced-samples customer-support example. |

**Where the user's name lives:**
1. `NameScreen.tsx` captures it; stores in `sessionStorage`.
2. `useChat.ts` calls `POST /api/chatkit/session { user_name }` on first render.
3. Backend creates `Conversation` row with `user_name`, generates a `conversation_id`, then calls `openai.chatkit.sessions.create()` and returns the `client_secret`.
4. We pass `conversation_id` as ChatKit's thread metadata so future ChatKit calls land on the same Conversation row.

This binding is **server-side only** — we never let the client claim a conversation_id of someone else's. (Trivial for single-tenant, but the pattern matters for forks.)

---

## 6. CRM ↔ Backend Contract

The CRM is a separate FastAPI service. The backend's tool implementations call it over plain HTTP via an `httpx.AsyncClient`.

### 6.1 CRM data model — derived from `api_products_maslotom.py`

The reference parser produces these per-product fields (verified by reading the parser):

| Parser field | Meaning |
|--------------|---------|
| `url` | Slug-y unique identifier — use as natural key |
| `name` | Display name (Cyrillic ok) |
| `kbju` | Nutrition info / description blob (HTML-stripped) |
| `volume` | "100мл" / "50г" / "5 шт" — derived from options + weight |
| `composition` | Ingredient list (HTML-stripped) |
| `price` | Numeric (string in source) |
| `discount` / `special` | Optional promotional price |

**CRM domain model (FastAPI + SQLAlchemy):**

```python
class Product(Base):           # 1:1 with parser output
    id: UUID
    slug: str (unique)         # = parser.url
    name, kbju, volume, composition: str
    price_cents: int           # store cents to avoid floats
    discount_cents: int | None
    in_stock: bool
    image_url: str | None
    created_at: datetime

class Order(Base):
    id: UUID
    customer_name: str         # arrives from agent (= user_name)
    customer_email: str | None
    status: str                # "pending" | "confirmed" | "shipped" | "cancelled"
    total_cents: int
    placed_at: datetime
    cancelled_at: datetime | None

class OrderItem(Base):
    id, order_id, product_id, quantity, unit_price_cents: ...

class Return(Base):
    id, order_id, reason, status, opened_at, resolved_at: ...
```

### 6.2 CRM REST surface (called by agent tools)

| Method | Path | Used by tool |
|--------|------|---------------|
| GET | `/api/products` | `search_catalog(query, limit)` |
| GET | `/api/products/{slug}` | `get_product(slug)` |
| POST | `/api/orders` | `place_order({customer_name, items[]})` |
| GET | `/api/orders/{id}` | `get_order_status(order_id)` |
| GET | `/api/orders?customer_name=...` | `list_orders_for_customer(name)` |
| POST | `/api/orders/{id}/cancel` | `cancel_order(order_id)` |
| POST | `/api/returns` | `initiate_return(order_id, reason)` |
| GET | `/api/health` | health check |

The CRM is intentionally *not* secured. It's reachable only over the docker network. A fork replaces it with the client's real CRM (with auth).

### 6.3 Seeding

- A second parser script `services/crm/scripts/parse_maslotom.py` mirrors `api_products_maslotom.py`'s shape (the original lives at repo root as **read-only reference**) and writes JSON to `parsed_data/`.
- A seeder `services/crm/scripts/seed.py` reads that JSON and inserts via SQLAlchemy.
- Makefile target: `make seed-crm` runs the seeder against the live CRM Postgres.
- A small bundled fixture `services/crm/seed/fixture.json` lets `make demo` work fully offline (no live parsing).

---

## 7. Observability Architecture

### 7.1 Structured logging

- Library: `structlog` configured to emit JSON to stdout.
- Correlation: a `request_id` (UUID v7) is added by ASGI middleware and propagated via `contextvars`. ChatKit's `respond()` adds `conversation_id` and `turn_id` to the context.
- Every log line carries: `timestamp, level, request_id, conversation_id?, turn_id?, agent?, tool?, duration_ms?, message`.

### 7.2 Prometheus metrics

Library: `prometheus_client` directly (use `prometheus-fastapi-instrumentator` only for stock HTTP metrics — see [docs](https://github.com/trallnag/prometheus-fastapi-instrumentator)).

```python
# app/obs/metrics.py
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds", "HTTP request duration",
    labelnames=["method", "route", "status"],
)
TURN_DURATION = Histogram(
    "ai_turn_duration_seconds", "AI turn duration",
    labelnames=["agent"],
    buckets=(0.5, 1, 2, 5, 10, 20, 30, 60, 120),
)
TOOL_CALL_DURATION = Histogram(
    "ai_tool_call_duration_seconds", "Tool call duration",
    labelnames=["tool", "status"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
CONVERSATIONS_TOTAL = Counter(
    "conversations_total", "Conversations created",
)
TURNS_TOTAL = Counter(
    "turns_total", "Turns processed", labelnames=["agent"],
)
TOOL_CALLS_TOTAL = Counter(
    "tool_calls_total", "Tool calls", labelnames=["tool", "status"],
)
```

`/metrics` is exposed by the backend on the same FastAPI app.

### 7.3 Grafana dashboard panels

A single provisioned dashboard `agentkit.json` with these panels (matching the kickoff's metric set: volume+trends, latency, tool usage, durations+avg messages/chat):

| Panel | Source metric | Visualization |
|-------|---------------|---------------|
| Conversations / hour (24h) | `rate(conversations_total[1h])` | Time series |
| Turns / hour by agent | `rate(turns_total[1h])` | Stacked area |
| Turn latency (p50, p95) by agent | `histogram_quantile(0.5/0.95, …)` on `ai_turn_duration_seconds` | Time series |
| Tool-call latency (p50, p95) by tool | same on `ai_tool_call_duration_seconds` | Time series |
| Tool-call count by tool | `sum by (tool)(rate(tool_calls_total[1h]))` | Bar gauge |
| Avg messages / chat | `turns_total / conversations_total` | Stat |
| HTTP error rate | `sum(rate(http_request_duration_seconds_count{status=~"5.."}))` | Stat |
| Active WS subscribers | gauge published by `ConversationBus` | Stat |

Provisioned via `infra/grafana/provisioning/`. Datasource: Prometheus pre-configured to point at `http://prometheus:9090`.

---

## 8. Build Order & Dependency Graph

```
                  ┌──────────────────────────┐
                  │  parsed_data/fixture.json│   (one-shot, manual or scripted)
                  └──────────────┬───────────┘
                                 ▼
              ┌──────────────────────────────────┐
              │  services/crm/                   │   PHASE 1 — no upstream deps
              │  (Models + REST + seed loader)   │
              └──────────────┬───────────────────┘
                             ▼
        ┌─────────────────────────────────────────────────┐
        │  services/backend/                              │   PHASE 2 — needs CRM running
        │  ├── persistence (models, Alembic)              │     (so the integration tools
        │  ├── chatkit Store + AgentKitServer             │      can be tested end-to-end)
        │  ├── agents + tools that call CRM client        │
        │  ├── admin REST (auth, conversations, agents)   │
        │  ├── ConversationBus + WS                       │
        │  └── obs (logs, metrics, /metrics endpoint)     │
        └────────────────┬─────────────────────┬──────────┘
                         ▼                     ▼
        ┌─────────────────────────────┐  ┌────────────────────────────┐
        │  services/user-frontend/    │  │  services/admin-frontend/  │   PHASE 3 (parallel)
        │  (NameScreen + ChatKit UI)  │  │  (Login, Dashboard,        │
        │                             │  │   Conversations, Agents)   │
        └─────────────────────────────┘  └────────────────────────────┘
                         │
                         ▼
              ┌──────────────────────────────┐
              │  Observability stack         │   PHASE 4 — wire up Prometheus +
              │  (Prometheus + Grafana       │     Grafana with provisioned dashboards
              │   provisioning, demo polish) │
              └──────────────────────────────┘
```

**Parallelisation opportunities:**

1. **CRM and backend persistence/auth scaffolding** can start in parallel. Backend can stub the CRM client until CRM is up; CRM has zero deps.
2. **User and admin frontends** can be built in parallel once backend has minimal contracts (chatkit-session endpoint and a stub admin login). Each frontend only depends on its slice of backend API.
3. **Grafana dashboards** can be designed against synthetic Prometheus data while the backend metrics emitters are still being implemented — a fake exporter unblocks the dashboard JSON.

**Suggested phase ordering for the roadmap:**

| Phase | Focus | Rationale |
|-------|-------|-----------|
| 1 | Repo skeleton + tooling (Makefile, docker-compose, .env, services with hello-world) | Everything else depends on the build harness |
| 2 | CRM service + seed | Zero upstream deps; unblocks tool wiring |
| 3 | Backend foundations: persistence, settings, auth, ChatKit Store, AgentKitServer skeleton | Heaviest service; forms the spine |
| 4 | Backend agents: triage + 3 subagents + tools wired to CRM | Depends on phase 2 + 3 |
| 5 | Backend admin REST + WS + bus + RunHooks observability | Depends on phase 3 (models exist) |
| 6 | User frontend (name screen + ChatKit) | Depends on phase 3 (session endpoint) |
| 7 | Admin frontend (auth → dashboard → conversations → agents) | Depends on phase 5 |
| 8 | Prometheus + Grafana provisioning + dashboard polish | Final demo polish |
| 9 | Tests sweep + `make demo` + walkthrough doc | Demo readiness |

Phases 6 and 7 can be executed in parallel if there are two frontend developers.

---

## 9. Data Flow: User Message → Persisted Turn → Admin Event

```
USER (browser, user-frontend)
  │
  │ types message into <ChatKit /> component
  ▼
ChatKit JS SDK
  │ POST /api/chatkit  (authenticated by client_secret)
  ▼
FastAPI handler (api/chatkit.py)
  │ server.process(payload, ChatKitUserContext{user_name, conversation_id})
  ▼
AgentKitServer.respond(thread, item, ctx)
  │ 1. Build AgentKitContext (DB session, bus, repos, crm_client)
  │ 2. Load thread items via PgChatKitStore  ──► reads chatkit_items / chatkit_threads
  │ 3. AgentFactory.build_triage(db)  ──► reads agent_configs (live)
  │ 4. Runner.run_streamed(triage, input, hooks=PersistRunHooks)
  ▼
Agents SDK Runner
  │
  ├──► PersistRunHooks.on_agent_start
  │      • INSERT INTO turns (status="pending", agent, started_at, model)
  │      • bus.publish(conv_id, TurnStarted)         ──► WS subscribers receive {type:"turn_started"}
  │
  ├──► (LLM streams tokens; ResponseStreamConverter relays them as ChatKit events
  │     back to the user's browser via SSE)
  │
  ├──► PersistRunHooks.on_tool_start
  │      • mark t_start in memory
  │      • bus.publish(conv_id, ToolCallStarted)
  │
  ├──► function_tool executes → CrmClient.async_call → services/crm
  │
  ├──► PersistRunHooks.on_tool_end
  │      • INSERT INTO tool_calls (turn_id, tool, args, result, duration_ms)
  │      • TOOL_CALL_DURATION.labels(tool=...).observe(...)
  │      • bus.publish(conv_id, ToolCallCompleted)   ──► WS receives event with result
  │
  ├──► [optional] PersistRunHooks.on_handoff
  │      • bus.publish(conv_id, Handoff{from, to})    ──► WS receives event
  │
  └──► PersistRunHooks.on_agent_end
         • UPDATE turns SET completed_at, duration_ms, content, *_tokens
         • TURN_DURATION.observe; TURNS_TOTAL.inc
         • bus.publish(conv_id, TurnCompleted)        ──► WS receives final event
  │
  ▼
chatkit.agents.stream_agent_response yields ThreadStreamEvent stream
  │ (SSE) ──► back through FastAPI StreamingResponse ──► back to user's browser
  │
  │  (in parallel) PgChatKitStore.add_thread_item / save_item is called by ChatKit
  │                ──► writes to chatkit_items JSONB table
  ▼
USER sees streamed assistant message
ADMIN watching the same conversation in browser sees live WS events progress
```

**Two write paths, deliberately:**
- ChatKit Store writes opaque JSONB (for ChatKit's own correctness).
- RunHooks write our normalised tables (for admin queries, dashboards, fork-friendliness).

**Idempotency:** RunHooks `on_agent_start` inserts a row; `on_agent_end` updates it. If `on_agent_end` never fires (cancel / error), a periodic janitor closes "pending" turns older than N minutes (`turns.completed_at IS NULL AND started_at < now() - 5m`).

---

## 10. Docker Compose Composition

### Services

| Service | Image | Ports (host:container) | Depends on |
|---------|-------|------------------------|------------|
| `postgres` | `postgres:16-alpine` | `5432:5432` | — |
| `redis` | `redis:7-alpine` | `6379:6379` | — |
| `crm` | built from `services/crm/Dockerfile` | `8001:8000` | `postgres` (healthy) |
| `backend` | built from `services/backend/Dockerfile` | `8000:8000` | `postgres` (healthy), `redis`, `crm` |
| `user-frontend` | built from `services/user-frontend/Dockerfile` (nginx) | `5173:80` | `backend` |
| `admin-frontend` | built from `services/admin-frontend/Dockerfile` (nginx) | `5174:80` | `backend` |
| `prometheus` | `prom/prometheus:latest` | `9090:9090` | `backend` |
| `grafana` | `grafana/grafana:latest` | `3000:3000` | `prometheus` |

### Networks

- `frontnet` — frontends ↔ backend (also exposes ports to host).
- `backnet` — backend ↔ postgres ↔ redis ↔ crm (no host exposure in demo profile).
- `monitoring` — prometheus ↔ backend, grafana ↔ prometheus.

`backend` joins all three. CRM joins `backnet` only. Observability stays on `monitoring` so Prometheus can scrape `backend:8000/metrics` without exposing internals to frontends.

### Volumes

- `postgres-data` — bind for `/var/lib/postgresql/data`.
- `attachments` — bind for `services/backend/var/attachments` mounted into backend container.
- `prometheus-data`, `grafana-data` — for stateful storage.

### Postgres bootstrap (`infra/postgres/init.sql`)

Creates two databases on first boot: `agentkit` (backend) and `crm`. Each gets its own role with sane perms. Avoids two postgres containers — one instance, two logical databases.

### Profiles

- **Default profile** — everything; `make up`.
- **`dev` profile** (override file) — adds bind mounts for hot-reload, `--reload` for uvicorn, `npm run dev` instead of nginx-served bundles.
- **`demo` profile** (override file) — built images only; no source mounts; production-ish cmd; bundled fixture seed.

```yaml
# docker-compose.yml (excerpt)
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - postgres-data:/var/lib/postgresql/data
      - ./infra/postgres/init.sql:/docker-entrypoint-initdb.d/init.sql:ro
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "postgres"]
      interval: 5s; timeout: 5s; retries: 5
    networks: [backnet]

  backend:
    build: ./services/backend
    env_file: .env
    environment:
      DATABASE_URL: postgresql+asyncpg://agentkit:${BACKEND_DB_PASSWORD}@postgres:5432/agentkit
      CRM_BASE_URL: http://crm:8000
      REDIS_URL: redis://redis:6379/0
    depends_on:
      postgres: { condition: service_healthy }
      crm: { condition: service_healthy }
    ports: ["8000:8000"]
    volumes:
      - attachments:/app/var/attachments
    networks: [backnet, frontnet, monitoring]
```

### Environment-variable strategy

- Single `.env` at repo root for *compose-level* values (passwords, image tags). Compose injects subsets into each service.
- Each service has a `.env.example` documenting only its **own** variables. The root `.env` is the merged superset.
- Frontend `.env` values are *build-time* (`VITE_*`); baked into the bundle — so they're set at compose `build` time, not at runtime.

---

## 11. Architectural Patterns

### Pattern 1: ChatKit-as-transport, normalised-tables-as-truth

**What:** ChatKit's Postgres Store handles its own conversation state in JSONB. Our RunHooks-driven write path captures the same conversation in normalised tables (`turns`, `tool_calls`).

**Why:** ChatKit needs free-form storage to support schema evolution (per its docs). Admin needs queryable, indexed columns for filters and dashboards. Doing both means each consumer reads from the format that suits it.

**Trade-off:** Two writes per turn instead of one. Acceptable — both happen in the same transaction-equivalent window and the perf cost is dwarfed by LLM latency.

### Pattern 2: Fresh-built agent graph per request

**What:** `AgentFactory.build_triage()` runs at the top of every `respond()`, reading the current `agent_configs` rows.

**Why:** The kickoff requires admin-editable model + instructions per agent without a restart. Agents SDK's `Agent` objects are cheap to construct, so rebuilding per request is pragmatic.

**Trade-off:** Marginal CPU per turn vs. zero-restart admin edits. Worth it.

### Pattern 3: RunHooks as the single integration seam

**What:** All persistence, metrics, and event emission lives in one `PersistRunHooks` class. Tools and agents stay vanilla.

**Why:** Forks should be able to swap the AI logic without ripping out observability. By keeping observability cross-cutting, deleting `PersistRunHooks` and changing nothing else is a valid commercial-fork action.

**Trade-off:** That class becomes important. Compensate with thorough unit tests on hooks.

### Pattern 4: In-process bus, swap-ready interface

**What:** `ConversationBus` is a small interface-shaped class. Internally asyncio queues. Externally, callers see only `subscribe()`/`publish()`.

**Why:** Keeps v1 simple while leaving the door open for Redis/NATS in a multi-process commercial fork.

**Trade-off:** None worth mentioning at v1 scale.

### Pattern 5: Hexagonal at the seam, not throughout

**What:** Real "ports and adapters" boundaries exist at the network edges (CRM client, Postgres, OpenAI). Internally we use plain repositories + handlers without a domain/aggregate layer.

**Why:** The PROJECT.md describes "hexagonal microservice architecture" but the spirit is: the *backend* is the hex core relative to the *system*, not that every backend module follows hexagonal internally. Internal hexagonal would over-engineer a forkable scaffold.

**Trade-off:** A purist might wince. The fork story wins.

---

## 12. Anti-Patterns

### Anti-Pattern 1: Wrapping ChatKit / Agents SDK behind custom abstractions

**What people do:** Define `BaseAgent`, `IChatService` interfaces, hide SDK calls behind them.

**Why it's wrong:** Kickoff explicitly: *"Don't wrap or hide ChatKit/Agents primitives behind unnecessary abstractions."* Wrappers age poorly when the SDKs change and they sabotage the fork story (the whole point is teammates recognise idiomatic OpenAI code).

**Do this instead:** Use SDK types directly. The only "abstraction" is the `AgentFactory` (because admin-configurable model/instructions need a place to land) and the `RunHooks` class (which is itself an SDK extension point).

### Anti-Pattern 2: Postgres LISTEN/NOTIFY for v1 live streaming

**What people do:** Database trigger + LISTEN connection + WS fan-out.

**Why it's wrong:** Adds a long-lived listener connection, schema triggers, and an extra failure mode — all to cross a process boundary that doesn't exist in v1 (single backend process). Verified pattern but premature here.

**Do this instead:** In-process `ConversationBus` (asyncio queues). When you scale out, swap to Redis or LISTEN/NOTIFY behind the same interface.

### Anti-Pattern 3: Auto-generating TS types from OpenAPI

**What people do:** Add openapi-typescript codegen to the build, share types between backend and admin frontend.

**Why it's wrong:** Codegen is fragile, the build harness gets noisy, and forks have to disable it before they can refactor. Worth it on big teams; overkill for a 4-service scaffold.

**Do this instead:** Hand-write TS types in `admin-frontend/src/lib/api.ts`. Diff is small per endpoint; lives in PRs anyway.

### Anti-Pattern 4: Service layer that just calls repositories

**What people do:** `ConversationService.list()` calls `ConversationRepo.list()` and nothing else.

**Why it's wrong:** Pure ceremony; dilutes intent.

**Do this instead:** Routers depend on repositories directly. Introduce a service class **only** when logic legitimately spans multiple repos or external calls.

### Anti-Pattern 5: One Docker image for everything (mono-image)

**What people do:** One Dockerfile that builds backend + frontends + crm.

**Why it's wrong:** Bloated images, no service-specific deploys, frontends rebuild when backend code changes.

**Do this instead:** One Dockerfile per `services/<name>/`. Compose builds them in parallel.

---

## 13. Integration Points

### External services

| Service | Integration | Notes |
|---------|-------------|-------|
| OpenAI ChatKit hosted endpoints | `openai.chatkit.sessions.create()` for client_secret; ChatKit JS SDK in browser | API key in env; never expose to frontend |
| OpenAI Models (GPT-5 family) | Through Agents SDK; `Agent(model=cfg.model)` | Model name comes from `AgentConfig` row |
| Dummy CRM | `httpx.AsyncClient` in `app/crm/client.py`; called from tools | Replaceable; this is the seam for commercial forks |

### Internal boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| user-frontend ↔ backend | REST (JSON + SSE for ChatKit) | nginx in user-frontend container reverse-proxies `/api/*` |
| admin-frontend ↔ backend | REST (JSON) + WS (subprotocol JWT) | same nginx pattern |
| backend.api ↔ backend.persistence | Function call (FastAPI Depends) | No process boundary |
| backend.agents ↔ backend.crm | `httpx.AsyncClient` over docker network | Tool calls trigger HTTP |
| backend.hooks ↔ backend.pubsub | Function call | In-process |
| backend.pubsub ↔ backend.api.ws | asyncio queue | In-process |

---

## 14. Scaling Considerations

| Scale | Adjustments |
|-------|-------------|
| **0 – 100 concurrent conversations** | Single backend process. v1 design is fine. Postgres on a single node. |
| **100 – 1k** | Move attachments to S3 (drop the local volume). Postgres connection pool tuned. Consider GPT-5-mini for the order/catalog/returns subagents to reduce p95. |
| **1k+** | Backend horizontally scaled → swap `ConversationBus` for Redis pub/sub (one-file change). LB sticky sessions not required because conversations are stateless on the backend (state lives in Postgres). Move Prometheus to remote-write to Mimir/Cortex. |

### First bottlenecks (in order)

1. **Per-LLM-call latency** — dominates p95 of the user experience long before any infra bottleneck.
2. **Postgres write contention** on `tool_calls` (every tool call is a row) — fix with batched insert via `RunContextWrapper`-buffered hook.
3. **WebSocket fan-out per conversation** — at 1k+ admins watching the same convo, `ConversationBus.publish` becomes O(n). Switch to a shared queue per conv with WS clients reading from a snapshot iterator.

---

## 15. Roadmap-Facing Recommendations

For the roadmapper, here's a phase-ready cut:

1. **Phase 1 — Skeleton & build harness.** Repo layout per §2; Makefile (`up`, `down`, `lint`, `format`, `test`, `migrate`, `seed`, `seed-crm`, `demo`); docker-compose with Postgres + Redis only; `.env.example`s; root pre-commit. *Outputs:* `make up` brings up DB, `make ps` shows healthy.
2. **Phase 2 — Dummy CRM service + seed.** Models, REST, Alembic, seeder reading from `parsed_data/`. *Risk: low.*
3. **Phase 3 — Backend foundations.** FastAPI app factory, settings, auth (JWT + bootstrap admin), persistence (models + Alembic), health check, `/metrics`, structured logging. *Risk: medium — gets the spine right.*
4. **Phase 4 — ChatKit integration.** PgChatKitStore, AgentKitServer skeleton (echo first), `/api/chatkit` and `/api/chatkit/session`, attachments. *Research flag:* attachment storage convention; verify against ChatKit docs before final design.
5. **Phase 5 — Agents + tools + RunHooks.** Triage + 3 subagents, tools wired to CRM, `PersistRunHooks` doing the writes, ConversationBus, WS endpoint. *Risk: high — most novel piece.* *Research flag:* RunHooks API surface stability; pin Agents SDK version in pyproject.
6. **Phase 6 — User frontend.** NameScreen + ChatKit component, session bootstrap. *Risk: low if scoped tightly.*
7. **Phase 7 — Admin frontend.** Login + Dashboard + Conversations list/detail (with WS hookup) + Agents page. *Risk: medium — most UI work.*
8. **Phase 8 — Observability polish.** Prometheus, Grafana provisioning + dashboard JSON, demo polish. *Risk: low.*
9. **Phase 9 — Tests + `make demo`.** Unit, integration, Playwright; canonical demo walkthrough doc. *Risk: low if previous phases held discipline.*

**Phases that warrant deeper research before implementation:**
- Phase 4: attachment storage details + ChatKit token refresh mechanics.
- Phase 5: Agents SDK hook semantics edge cases (cancellation, errors mid-tool, handoff token attribution).
- Phase 7: WS reconnection UX and snapshot-replay merge with live events.

---

## Sources

### Primary (HIGH confidence — verified via Context7)

- [chatkit-python (Context7)](https://context7.com/openai/chatkit-python) — `ChatKitServer`, `Store` interface, FastAPI integration pattern, Postgres-backed Store guide.
- [openai-chatkit-advanced-samples (Context7)](https://context7.com/openai/openai-chatkit-advanced-samples) — `examples/customer-support` directory layout, `respond()` structure, `RunHooks` integration, attachment handling.
- [openai-agents-python (Context7)](https://context7.com/openai/openai-agents-python) — `RunHooks`, `RunContextWrapper`, `Runner.run_streamed`, handoffs, `function_tool`, `ModelSettings`.
- [chatkit-js README — getClientSecret + useChatKit pattern](https://github.com/openai/chatkit-js/blob/main/README.md)
- [chatkit-python Quickstart](https://github.com/openai/chatkit-python/blob/main/docs/quickstart.md)
- [chatkit-python — respond-to-user-message guide (Postgres Store snippet)](https://github.com/openai/chatkit-python/blob/main/docs/guides/respond-to-user-message.md)
- [chatkit-python — prepare-your-app-for-production guide (auth pattern)](https://github.com/openai/chatkit-python/blob/main/docs/guides/prepare-your-app-for-production.md)
- [openai-chatkit-advanced-samples — agents.md (project setup)](https://github.com/openai/openai-chatkit-advanced-samples/blob/main/agents.md)
- [openai-chatkit-advanced-samples — customer-support example README](https://github.com/openai/openai-chatkit-advanced-samples/blob/main/examples/customer-support/README.md)
- [openai-agents-python — usage docs](https://github.com/openai/openai-agents-python/blob/main/docs/usage.md)
- [openai-agents-python — context docs](https://github.com/openai/openai-agents-python/blob/main/docs/context.md)
- [openai-agents-python — handoffs docs](https://github.com/openai/openai-agents-python/blob/main/docs/handoffs.md)
- [openai-agents-python — streaming docs](https://github.com/openai/openai-agents-python/blob/main/docs/streaming.md)
- [openai-agents-python — tools docs (conditional enable)](https://github.com/openai/openai-agents-python/blob/main/docs/tools.md)

### Supporting (MEDIUM confidence — multiple corroborating sources)

- [Async SQLAlchemy 2 + FastAPI + Alembic + Docker setup (Berk Karaal, 2024)](https://berkkaraal.com/blog/2024/09/19/setup-fastapi-project-with-async-sqlalchemy-2-alembic-postgresql-and-docker/)
- [Production-grade async FastAPI + SQLAlchemy + Alembic (Rose Wabere, dev.to)](https://dev.to/rosewabere/building-a-production-grade-async-backend-with-fastapi-sqlalchemy-postgresql-and-alembic-2ca4)
- [FastAPI + SQLAlchemy 2.0 Modern Async Database Patterns](https://dev-faizan.medium.com/fastapi-sqlalchemy-2-0-modern-async-database-patterns-7879d39b6843)
- [Real-time FastAPI + Postgres LISTEN/NOTIFY (Diwash Bhandari)](https://medium.com/@diwasb54/real-time-communication-with-postgresql-listen-notify-and-fastapi-0bfedf66be13) — referenced for the alternative-not-chosen rationale.
- [Real-time FastAPI dashboard with WebSockets (TestDriven.io)](https://testdriven.io/blog/fastapi-postgres-websockets/)
- [prometheus-fastapi-instrumentator README](https://github.com/trallnag/prometheus-fastapi-instrumentator)

### Reference material in this repo

- `.planning/PROJECT.md` — locked decisions and constraints.
- `PROJECT_KICKOFF.md` — full kickoff document.
- `api_products_maslotom.py` — reference parser; defines CRM data model shape (§6.1).

---
*Architecture research for: AgentKit Scaffold (multi-microservice AI customer-support demo)*
*Researched: 2026-05-01*
