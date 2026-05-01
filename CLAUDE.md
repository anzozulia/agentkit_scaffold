<!-- GSD:project-start source:PROJECT.md -->
## Project

**AgentKit Scaffold** — a multi-microservice AI chat-based customer support solution serving as both (1) a polished sales demo for prospective clients and (2) a reusable internal scaffold to fork into commercial OpenAI engagements.

**Core Value:** Show clients a working, polished AI customer-support solution that proves we can ship real agentic systems — and give our own team a clean foundation to fork from when starting commercial projects.

See `.planning/PROJECT.md` for the canonical project context.
<!-- GSD:project-end -->

<!-- GSD:stack-start source:STACK.md -->
## Technology Stack

- **Backend (main + dummy CRM):** Python 3.13 + FastAPI 0.136 + SQLAlchemy 2.0 async + asyncpg + Alembic + PostgreSQL 17
- **AI:** `openai-chatkit` (server-hosted) + `openai-agents` SDK; GPT-5 family (per-agent model configurable from admin)
- **Auth:** PyJWT + argon2-cffi (avoid passlib / python-jose)
- **User frontend:** Fork of `openai/openai-chatkit-advanced-samples/examples/customer-support` (Vite + React 19 + `@openai/chatkit-react` + Tailwind 3.4) — minimal addition: pre-chat name screen
- **Admin frontend:** Fork of `TailAdmin/free-react-tailwind-admin-dashboard` (React 19 + TS + Tailwind v4 + TanStack Query/Table + Recharts + native `WebSocket`)
- **Cache / pubsub:** Redis (as needed)
- **Containerisation:** Docker + docker-compose for both local dev and demo profiles
- **Project automation:** Makefile is the canonical entrypoint for every dev/ops action
- **Observability:** structlog (JSON) + prometheus-fastapi-instrumentator + Grafana (provisioning JSON-as-code)
- **Tests:** pytest + pytest-asyncio + httpx AsyncClient (backend); Vitest + RTL (frontend); Playwright (E2E)

See `.planning/research/STACK.md` for pinned versions and rationale.
<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->
## Conventions

- **No CI in v1.** Local Makefile targets only. CI is a per-fork concern.
- **`.env` is the only config source.** Every service reads via `pydantic-settings`. `.env.example` documents every variable. No alternate config files.
- **`org_id` on every persistence model from day one.** Single-tenant defaults; commercial forks layering multi-tenancy never need a rip-and-replace migration.
- **Don't wrap ChatKit / Agents SDK primitives.** No `BaseAgent`, no `IChatService`. Allowed wrappers are exactly: the `Store` impl, `function_tool` definitions for the dummy CRM, the `RequestContext` dataclass, and `AdminAuthService`. The fork story depends on this.
- **Backend Postgres is the source of truth for conversations.** ChatKit hosted state is treated as transport. The single `Store[RequestContext]` subclass is the only thread-state write path; admin observability comes from `PersistRunHooks` writing normalised rows alongside.
- **Tool input models use concrete typed fields** with `model_config = ConfigDict(extra='forbid')`. No `Dict[str, Any]`, no bare `list`, no `Optional[Union[A,B,C]]`.
- **Models are loaded dynamically** from OpenAI's `/v1/models` at startup. No hardcoded model IDs in admin selectors.
- **Single-worker uvicorn in v1.** In-process WS pubsub depends on it. Documented swap path: replace `ConversationBus` with Redis pub/sub through the same interface.
- **REST default; WebSocket only for the admin live conversation-detail stream.** No WS proliferation.
- **Dummy CRM lives in its own Postgres schema with its own `Base` and its own Alembic.** Coupling is HTTP-only via `function_tool`s in a deletable `crm_tools/` module.
<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->
## Architecture

Four services in a monorepo:

```
services/
  backend/           # FastAPI + ChatKit server + Agents SDK; owns Postgres source-of-truth
  crm/               # FastAPI dummy e-commerce; isolated DB schema, deletable on fork
  user-frontend/     # Vite + React 19 + ChatKit panel + pre-chat name screen
  admin-frontend/    # Vite + React 19 + TailAdmin (Login → Dashboard / Conversations / Agents)
infra/               # Compose, Prometheus + Grafana provisioning
```

**Data flow (one user message):**
1. User FE posts to `POST /api/chatkit` (mounted from `AgentKitServer(ChatKitServer)`).
2. ChatKit dispatches to `respond()`, which streams via Agents SDK `Runner.run_streamed()`.
3. `PersistRunHooks` (the single observability seam) writes normalised `Turn` + `ToolCall` rows, emits Prometheus metrics, and publishes events to the in-process `ConversationBus`.
4. `PgChatKitStore` writes ChatKit's JSONB blobs (the official Store contract).
5. Admin WebSocket subscribers receive live events via `ConversationBus`; admin REST reads from normalised tables.

See `.planning/research/ARCHITECTURE.md` for the full diagram, contracts, and walkthrough.
<!-- GSD:architecture-end -->

<!-- GSD:skills-start source:skills/ -->
## Project Skills

No project skills found. Add skills to any of: `.claude/skills/`, `.agents/skills/`, `.cursor/skills/`, or `.github/skills/` with a `SKILL.md` index file.
<!-- GSD:skills-end -->

<!-- GSD:workflow-start source:GSD defaults -->
## GSD Workflow Enforcement

Before using Edit, Write, or other file-changing tools, start work through a GSD command so planning artifacts and execution context stay in sync.

Use these entry points:
- `/gsd-quick` for small fixes, doc updates, and ad-hoc tasks
- `/gsd-debug` for investigation and bug fixing
- `/gsd-execute-phase` for planned phase work

Do not make direct repo edits outside a GSD workflow unless the user explicitly asks to bypass it.
<!-- GSD:workflow-end -->

<!-- GSD:profile-start -->
## Developer Profile

> Profile not yet configured. Run `/gsd-profile-user` to generate your developer profile.
> This section is managed by `generate-claude-profile` — do not edit manually.
<!-- GSD:profile-end -->
