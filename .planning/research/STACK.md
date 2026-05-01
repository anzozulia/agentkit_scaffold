# Stack Research

**Domain:** Multi-microservice AI customer-support scaffold (OpenAI ChatKit + Agents SDK + FastAPI + React)
**Researched:** 2026-05-01
**Confidence:** HIGH (all package versions verified against PyPI/npm registries on the research date; ChatKit/Agents patterns verified against official `openai-chatkit-advanced-samples` source)

This document fills in the gaps inside the locked top-level stack (Python 3 + FastAPI, React + Tailwind, Postgres + Redis, ChatKit server-hosted + Agents SDK + GPT-5, Docker + Compose + Makefile, Prometheus + Grafana, Playwright). It is prescriptive: one chosen tool per slot with a rationale, and an explicit "do not use" list.

## Top-Line Recommendations

- **Backend runtime:** Python 3.13 + FastAPI 0.136.x + Uvicorn 0.46 (standard extras), Pydantic v2.13, async SQLAlchemy 2.0 + asyncpg + Alembic, redis-py asyncio.
- **AI:** `openai-chatkit==1.6.3` mounted on FastAPI as a single POST endpoint, `openai-agents==0.15.0` for the triage + 3 subagent topology, default model `gpt-5.4-mini` (configurable per-agent in DB), with `gpt-5.5` available for the triage agent. ChatKit is treated as transport; persistence is done in our own `Store` implementation backed by Postgres.
- **Auth:** PyJWT 2.12 + argon2-cffi (passlib is *deprecated upstream and avoided*).
- **User frontend:** Fork `openai/openai-chatkit-advanced-samples/examples/customer-support` — Vite 7 + React 19.2 + TypeScript 5.6 + `@openai/chatkit-react@^1.5` + Tailwind 3.4. Add a single pre-chat name screen on top.
- **Admin frontend:** Fork `TailAdmin/free-react-tailwind-admin-dashboard` (React 19 + TS + Tailwind v4) + TanStack Query v5 + TanStack Table v8 + Recharts 3 + native `WebSocket` (no socket.io).
- **Dummy CRM:** Same FastAPI + SQLAlchemy 2 async stack as the main backend (zero new tech to learn) with a dedicated Postgres schema or DB; seed JSON modeled on the `MaslotomProductSiteParser` row shape.
- **Testing:** pytest + pytest-asyncio + httpx AsyncClient on backend; Vitest + Testing Library on frontend; Playwright Python (`pytest-playwright`) for E2E.
- **Containers:** `python:3.13-slim-bookworm` (multi-stage with `uv` for installs), `node:22-alpine` for builds and a static Nginx serve, Compose schema with no `version:` key (modern spec).

## Recommended Stack

### Core Technologies — Backend (main + dummy CRM)

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| Python | 3.13.x | Language runtime | Required floor by `openai-chatkit` (`>=3.10`) and `openai-agents` (`>=3.10`). 3.13 is the current production-stable release with the best free-threaded CPython story for I/O-bound async workloads; matches the `python:3.13-slim` base image we'll use. (HIGH) |
| FastAPI | 0.136.1 | HTTP framework | Locked. Latest stable on 2026-04-23 — picks up Pydantic v2.7+ floor, native lifespan/AsyncContextManager, and is the framework all OpenAI ChatKit reference code is written against. (HIGH) |
| Uvicorn | 0.46.x with `[standard]` | ASGI server | The OpenAI sample apps pin `uvicorn[standard]>=0.36,<0.37`; we'll use the current 0.46 line. `[standard]` brings httptools, websockets (needed for the admin live stream), and watchfiles for dev reload. (HIGH) |
| Pydantic | 2.13.3 | Validation / models | Required by FastAPI 0.136 (`pydantic>=2.7`). v2 (Rust-backed `pydantic-core`) is roughly an order of magnitude faster than v1; v1 is fully unsupported. (HIGH) |
| pydantic-settings | 2.x | `.env` configuration | Required by the project's "all config via `.env`" rule; the canonical Pydantic v2 way to model env-driven settings. (HIGH) |
| SQLAlchemy | 2.0.49 (pin `>=2.0,<2.1`) | ORM + Core | 2.0 is the modern API (`Mapped[]`, declarative typed attrs, `select()`-only for new code). Async session is first-class. Avoid the 2.1 betas — they ship today but the asyncpg dialect still has rough edges per the 2.1.0b2 changelog. (HIGH) |
| asyncpg | 0.31.0 | Postgres driver | Async-native; ~3× faster than `psycopg[async]` for high-concurrency workloads (chat = many small writes). 0.31 is the latest and patches the SQLAlchemy 2.0 incompatibilities that previously forced `<0.29`. Connection string: `postgresql+asyncpg://...`. (HIGH) |
| Alembic | 1.18.4 | DB migrations | The de facto SQLAlchemy migration tool; integrates cleanly with async engines via `env.py` tweaks (use `connection.run_sync(...)` for `do_run_migrations`). Migrations are non-negotiable here because we are the system of record for conversations. (HIGH) |
| openai (Python SDK) | 2.33.x | OpenAI HTTP client | Transitive dependency of both ChatKit and Agents SDK; pin `openai>=2.33` to ensure GPT-5.4/5.5 model IDs are recognised by the typed model literals. (HIGH) |
| openai-chatkit | 1.6.3 | ChatKit server SDK | The official Python ChatKit server. Provides `ChatKitServer`, `Store`, `AttachmentStore` abstractions plus `chatkit.agents` glue (`stream_agent_response`, `AgentContext`) for piping Agents SDK streaming events out to the wire. Released 2026-03-04. (HIGH — verified on PyPI) |
| openai-agents | 0.15.0 | Agents SDK | Released 2026-05-01 (today). Provides `Agent`, `Runner`, `handoff()`, `function_tool`, `ModelSettings`, `RunConfig`. This is the supported way to do multi-agent orchestration with the OpenAI Responses API. (HIGH) |
| redis (redis-py) | 7.4.0 | Redis client (asyncio) | The official client. `redis.asyncio` replaces the abandoned `aioredis`. Used for: optional ChatKit session token cache, JWT denylist if logout is added later, rate limiting if needed. (HIGH) |
| PyJWT | 2.12.1 | JWT encode/decode | The FastAPI docs themselves moved off `python-jose` (abandoned 3 years) onto PyJWT. Faster, simpler API, actively maintained, covers the seeded-admin-only use case. (HIGH) |
| argon2-cffi | 25.1.0 | Password hashing | OWASP-recommended Argon2id. Bcrypt would also work, but Argon2 is GPU-resistant and we have only one admin user — pick the modern primitive. **Do not** use `passlib`: its bcrypt support is broken under modern bcrypt and the maintenance has lapsed. (HIGH) |
| structlog | 25.5.0 | Structured logging | Routes through stdlib logging via `ProcessorFormatter` so Uvicorn's logs and ours render as the same JSON shape. Has contextvars-based request-scoping that survives async boundaries — critical for tying log lines back to a conversation/turn ID. (HIGH) |
| prometheus-client | 0.23.x | Metrics primitives | The reference Python client (raw Counters/Histograms). Always include it directly — we'll be adding our own counters around tool calls and per-turn timings, not just relying on the auto-instrumentor. (HIGH) |
| prometheus-fastapi-instrumentator | 7.1.0 | Auto HTTP metrics | Adds `http_requests_total`, request/response size, latency histograms in two lines of code. Exposes `/metrics`. Covers the boring "monitor the API surface" side; we still hand-roll metrics for AI turns, tool calls, and token usage. (HIGH) |
| httpx | 0.28.1 | Async HTTP client | Used by both the main backend → dummy CRM tool calls and by tests. The OpenAI SDK already depends on it. (HIGH) |

### Core Technologies — User Frontend (chat)

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| **Base repo** | `openai/openai-chatkit-advanced-samples` `examples/customer-support` (current main) | Reference / fork target | Pairs FastAPI + ChatKit Python + Agents SDK on the backend and Vite + React 19 + `@openai/chatkit-react` on the frontend — exactly our shape. The simpler `openai/openai-chatkit-starter-app` (the `chatkit/` subdir) is a smaller alternative if we want a leaner starting point, but `customer-support` already shows attachments, widgets, profile context, and theming we'll likely want. https://github.com/openai/openai-chatkit-advanced-samples/tree/main/examples/customer-support (HIGH) |
| Vite | 7.1.x | Dev server + bundler | What the OpenAI sample uses; instant HMR; Rollup-based prod builds; standard for new React 19 apps in 2026. (HIGH) |
| `@vitejs/plugin-react-swc` | 4.3.x | React plugin for Vite | SWC-based React compile is faster than Babel; what the sample app uses. (HIGH) |
| React | 19.2.x | UI runtime | What the sample app pins. React 19 brings stable Actions, `use()`, and the new compiler — and `@openai/chatkit-react` peer-deps `>=18`, so 19 is fine. (HIGH) |
| TypeScript | 5.6.x (sample) — 5.7+ acceptable | Type checking | Match the sample for zero friction; bumping to current stable (TS 6 dropped 2026-04 but stick with 5.x for tooling stability). (HIGH for 5.6) |
| `@openai/chatkit-react` | ^1.5.0 | React bindings | Provides `useChatKit({ api: { url, domainKey, uploadStrategy } })` and the `<ChatKit>` component. Peer-deps `react/react-dom >=18`. Internally pulls `@openai/chatkit@^1.6`. (HIGH) |
| Tailwind CSS | 3.4.x | Styling | The customer-support example uses 3.4 (not v4). We follow the sample to avoid PostCSS plugin-rewiring drama. The admin app *will* use Tailwind v4 — see below. (HIGH) |
| `lucide-react` | ^0.544 | Icons | What the sample uses; aligns visual language with the admin app if we use it there too. (MEDIUM — could swap for any icon set) |
| `clsx` | ^2.1 | Conditional classNames | Tiny, idiomatic. (MEDIUM) |

#### Pre-chat name screen pattern

The kickoff requires a single name input before the chat opens. The minimal pattern:

```tsx
// App.tsx (sketch)
import { useState } from "react";
import { ChatKitPanel } from "./components/ChatKitPanel"; // copied/adapted from sample

export default function App() {
  const [name, setName] = useState<string | null>(
    () => sessionStorage.getItem("chat.name")
  );

  if (!name) {
    return <NameGate onSubmit={(n) => { sessionStorage.setItem("chat.name", n); setName(n); }} />;
  }
  return <ChatKitPanel userName={name} />;
}
```

`userName` is passed to the ChatKit session-token endpoint on the backend (e.g., as a query param or in the request body). The backend mints/looks up a per-thread `metadata.user_name` and uses it (a) inside the agent's system prompt, (b) when persisting the conversation in our DB, and (c) when serving the admin's "conversation info" panel.

### Core Technologies — Admin Frontend

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| **Base repo** | `TailAdmin/free-react-tailwind-admin-dashboard` (current main) | Visual + layout starter | Free MIT-licensed, built on React 19 + TypeScript + Tailwind v4. The kickoff explicitly names TailAdmin as the visual reference, and the free version is enough for the three required screens (Dashboard / Conversations / Agents). https://github.com/TailAdmin/free-react-tailwind-admin-dashboard (HIGH) |
| React | 19.2.x | UI runtime | Matches both TailAdmin and our user frontend. (HIGH) |
| Vite | 7.x | Bundler | TailAdmin ships on Vite; aligns with user FE. (HIGH) |
| TypeScript | 5.7+ | Type checking | TailAdmin uses TS; same toolchain as user FE. (HIGH) |
| Tailwind CSS | 4.2.x | Styling | TailAdmin v2 (current) ships on Tailwind v4 with `@tailwindcss/postcss` and the `@theme` CSS-first config. v4 is significantly faster (Oxide engine) and has zero config in many setups. (HIGH) |
| React Router | 7.x | Client-side routing | The current major; v7 unifies Remix's routing into RR. Do not use the RR v6 `createBrowserRouter` patterns from old TailAdmin forks if they're around. (HIGH) |
| `@tanstack/react-query` | 5.x (latest 5.100) | Server-state / data fetching | The right answer for an admin app with mutations (agent edits), cache invalidation (after edits), and dependent queries (filters → table). DevTools alone justify it. SWR is fine for read-only Next.js apps; ours is not. (HIGH) |
| `@tanstack/react-table` | 8.21.x | Headless table | Renders the Conversations and Agents tables. Headless = we get full Tailwind/TailAdmin styling control with sorting, filtering, pagination, column visibility built in. (HIGH) |
| Recharts | 3.8.x | Dashboard charts | Pragmatic React-native API, declarative JSX, MIT, supports the chart types we need (line for volume/trends, bar for tool usage, area for latency, donut for status). Tremor is also Recharts under the hood but adds a layer of opinionated components — overkill for a few dashboard cards. Chart.js requires imperative refs and feels foreign in a hooks codebase. (HIGH) |
| Native `WebSocket` API | n/a | Live chat history stream | Browsers ship a perfectly good WS client. We don't need socket.io — there's no broadcast/rooms requirement complex enough to justify the bundle size. Wrap it in a tiny custom hook (`useConversationStream(conversationId)`) that handles reconnect with backoff. (HIGH) |
| `react-hook-form` | 7.x | Form state | For the agent edit form (model + prompt). Pairs with Zod for validation. Uncontrolled inputs = no per-keystroke rerenders, which matters when the prompt textarea is large. (MEDIUM — keeps the agent edit form clean) |
| `zod` | 4.x | Schema validation | Validates the agent edit payload client-side; the same Zod schemas can be inferred and reused for fetch helpers. (MEDIUM) |
| `@hookform/resolvers` | 5.x | RHF + Zod glue | Standard pairing. (MEDIUM) |
| `lucide-react` | ^0.544 | Icons | Same as user FE. TailAdmin already uses it. (MEDIUM) |

#### JWT handling on the admin

- **Token storage:** `localStorage` for the JWT, `Authorization: Bearer ...` header on every fetch. The kickoff's threat model is internal-tool/demo and we have no XSS vectors that aren't already game-over (we control all the FE code). HttpOnly cookies are the more secure pattern but force CSRF handling and complicate the WebSocket auth — not worth the trade for v1.
- **WebSocket auth:** the admin FE exchanges its JWT for a short-lived (≤60 s) WS ticket via a REST endpoint, then opens the WS with `?ticket=...`. This is the pattern recommended for FastAPI WS auth in 2026 because `Depends()` on a WS handshake is awkward and the browser cannot set custom headers on a `WebSocket` constructor.
- **Auto-refresh:** out of scope for v1 — the seeded admin re-logs in when the token expires. Keep TTL at 12–24 h for demo ergonomics.

### Core Technologies — Dummy CRM API

The dummy CRM mirrors the main backend stack (Python 3.13 + FastAPI + SQLAlchemy 2 async + Alembic + asyncpg) — no new tech, easier maintenance, easier to fork out and replace per-client. One Postgres database is sufficient; isolate by **schema** (`crm.*` vs `core.*`) so a single Compose Postgres serves both with separate Alembic histories.

#### Data model (informed by `api_products_maslotom.py`)

The reference parser produces rows shaped like:

```json
{ "url": "...", "name": "...", "kbju": "...", "volume": "...",
  "composition": "...", "price": "...", "discount": "..." }
```

That tells us the dummy CRM should have, at minimum, a `Product` (`id`, `sku`/`url`, `name`, `description` (composition+kbju), `volume`, `price`, `discount`, `category`, `image_url`, `stock`) plus `Customer`, `Order`, `OrderItem`. The seed mechanism reuses the parser's idea of a JSON fixture:

- A committed `seed/products.json` (a few dozen hand-curated products in the maslotom shape) loaded via a Make target (`make seed`) that calls a CRM management script.
- `Customer`/`Order` data is generated on demand by `polyfactory` factories so the demo always has fresh sample orders.

This gives the agent's tools (`list_catalog`, `get_product`, `place_order`, `cancel_order`, `get_order_status`, `list_orders_for_customer`) realistic data without dragging in the upstream Django parser code. Polyfactory is preferred over factory-boy because it generates from Pydantic / dataclass type hints with zero per-field declarations.

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `python-multipart` | 0.0.20+ | Multipart form parsing | Required by FastAPI for `multipart/form-data` — needed for ChatKit attachment uploads (the sample uses `await form.get("file")`). |
| `python-dateutil` | 2.9+ | Date parsing | Helpful for parsing model timestamps in the conversation pipeline; otherwise stick with stdlib `datetime`. |
| `tenacity` | 9.x | Retries | Wrap dummy-CRM tool calls so a flaky tool doesn't crash the agent run. Used selectively — not as a global decorator. |
| `polyfactory` | 2.22+ | Test data factories | Generate seed Customer/Order rows; generate test fixtures for both backends. Modern Pydantic-aware replacement for `factory-boy`. |
| `freezegun` | 1.5+ | Deterministic time | When asserting Prometheus histograms / turn timings. |
| `pytest` | 8.x | Test runner | Locked. |
| `pytest-asyncio` | 1.3.0 | Async test fixtures | Required for `async def test_...`. Use mode `auto` in `pyproject.toml`. |
| `pytest-cov` | 7.x | Coverage | Coverage threshold is a Make target; CI is out of scope for v1, so run it locally. |
| `pytest-playwright` | 0.7.2 | Playwright + pytest glue | Drives the user FE and admin FE end-to-end. |
| `playwright` | 1.59.0 | Browser automation | Locked by the kickoff ("Playwright"). |
| `vitest` | 4.x | FE unit tests | Vite-native, faster than Jest, zero config in a Vite project. Sample app uses 3.x; bump to 4 for the React 19 era. |
| `@testing-library/react` | 16.x | RTL | Standard React component testing. |
| `@testing-library/jest-dom` | 6.x | Assertions | Pairs with RTL. |
| `msw` | 2.x | Network mocking | Mock the backend in admin FE unit tests so we don't have to spin up the API. |
| `ruff` | 0.7+ | Linter + formatter | Replaces black + isort + flake8; what the OpenAI samples use. |
| `mypy` | 1.13+ | Static typing | Run via Make target; enforce on backend code. |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| `uv` (astral.sh) | Python package + venv manager | Use `uv` inside Docker builds for ~10× faster `pip install` and lockfile-driven reproducibility. The OpenAI samples ship a `uv.lock` — we'll do the same per-service. |
| Make | Workflow entrypoint | Locked. Targets: `up`, `down`, `demo`, `seed`, `migrate`, `test`, `lint`, `e2e`, `fmt`, `logs`. |
| Docker Buildx | Multi-stage image builds | Use `RUN --mount=type=cache,target=/root/.cache/uv` for fast rebuilds. |
| Compose | Orchestration | One `docker-compose.yml` at repo root + `compose.override.yml` for dev (mount source, watch mode). The `version:` top-level key is **deprecated** in modern Compose — omit it. |
| Grafana Provisioning | Dashboards as code | Ship `grafana/provisioning/dashboards/*.json` so the dashboard is version-controlled and bootstraps at first `make demo`. |
| Loki (optional) | Log aggregation | If we want logs in Grafana too. Otherwise stdout + `docker logs` is fine for v1. |

## Installation

### Backend (`apps/backend/pyproject.toml`)

```toml
[project]
name = "agentkit-backend"
version = "0.1.0"
requires-python = ">=3.13,<3.14"
dependencies = [
  "fastapi>=0.136,<0.137",
  "uvicorn[standard]>=0.46,<0.47",
  "pydantic>=2.13,<3",
  "pydantic-settings>=2.5",
  "sqlalchemy[asyncio]>=2.0.49,<2.1",
  "asyncpg>=0.31,<0.32",
  "alembic>=1.18,<2",
  "redis>=7.4,<8",
  "openai>=2.33",
  "openai-chatkit>=1.6,<2",
  "openai-agents>=0.15,<1",
  "PyJWT>=2.12,<3",
  "argon2-cffi>=25.1",
  "structlog>=25.5",
  "prometheus-client>=0.23",
  "prometheus-fastapi-instrumentator>=7.1",
  "httpx>=0.28,<0.29",
  "python-multipart>=0.0.20",
  "tenacity>=9",
]

[project.optional-dependencies]
dev = [
  "pytest>=8",
  "pytest-asyncio>=1.3",
  "pytest-cov>=7",
  "pytest-playwright>=0.7",
  "polyfactory>=2.22",
  "freezegun>=1.5",
  "ruff>=0.7",
  "mypy>=1.13",
]
```

(The dummy CRM `pyproject.toml` is the same minus `openai*` and `argon2-cffi`.)

### User Frontend (`apps/user-frontend/package.json`)

```json
{
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview",
    "test": "vitest"
  },
  "dependencies": {
    "@openai/chatkit-react": "^1.5.0",
    "react": "^19.2.0",
    "react-dom": "^19.2.0",
    "clsx": "^2.1.1",
    "lucide-react": "^0.544.0"
  },
  "devDependencies": {
    "@types/react": "^19.2.0",
    "@types/react-dom": "^19.2.0",
    "@vitejs/plugin-react-swc": "^4.3.0",
    "autoprefixer": "^10.4.20",
    "postcss": "^8.4.47",
    "tailwindcss": "^3.4.13",
    "typescript": "^5.6.3",
    "vite": "^7.1.9",
    "vitest": "^4.1.0"
  }
}
```

### Admin Frontend (`apps/admin/package.json`)

```json
{
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview",
    "test": "vitest"
  },
  "dependencies": {
    "react": "^19.2.0",
    "react-dom": "^19.2.0",
    "react-router-dom": "^7.6.0",
    "@tanstack/react-query": "^5.100.0",
    "@tanstack/react-table": "^8.21.0",
    "recharts": "^3.8.0",
    "react-hook-form": "^7.54.0",
    "zod": "^4.4.0",
    "@hookform/resolvers": "^5.2.0",
    "clsx": "^2.1.1",
    "lucide-react": "^0.544.0"
  },
  "devDependencies": {
    "@tanstack/react-query-devtools": "^5.100.0",
    "@tailwindcss/postcss": "^4.2.0",
    "@testing-library/jest-dom": "^6.6.0",
    "@testing-library/react": "^16.3.0",
    "@types/react": "^19.2.0",
    "@types/react-dom": "^19.2.0",
    "@vitejs/plugin-react-swc": "^4.3.0",
    "msw": "^2.7.0",
    "tailwindcss": "^4.2.0",
    "typescript": "^5.7.0",
    "vite": "^7.1.9",
    "vitest": "^4.1.0",
    "@playwright/test": "^1.59.0"
  }
}
```

### Playwright (E2E)

```bash
# In a top-level e2e/ folder, choose ONE driver:
# - Python (pytest-playwright) keeps everything in pytest - preferred.
# - JS @playwright/test if you want to live near the admin app.
pip install pytest-playwright==0.7.2 playwright==1.59.0
playwright install chromium
```

## Idiomatic ChatKit + Agents SDK Patterns

These patterns come straight from `openai-chatkit-advanced-samples/examples/customer-support/backend/app/main.py` and `server.py`. **Do not abstract over them** — the whole point of the scaffold is that lifting the AI layer into a client project should be a copy-paste, not a "what does our wrapper do?" investigation.

### Mounting the ChatKit server on FastAPI

```python
# main.py
from chatkit.server import StreamingResult
from fastapi import Depends, FastAPI, Request
from fastapi.responses import Response, StreamingResponse

from .server import SupportServer, create_chatkit_server

app = FastAPI(title="AgentKit Backend")
chatkit_server: SupportServer = create_chatkit_server()

def get_server() -> SupportServer:
    return chatkit_server

@app.post("/chatkit")
async def chatkit_endpoint(
    request: Request,
    server: SupportServer = Depends(get_server),
) -> Response:
    payload = await request.body()
    result = await server.process(payload, {"request": request})
    if isinstance(result, StreamingResult):
        return StreamingResponse(result, media_type="text/event-stream")
    return Response(content=result.json, media_type="application/json")
```

Key points:

- **Single endpoint** — ChatKit routes everything internally. Don't expose subroutes per intent.
- **SSE for streaming** — `StreamingResult` → `text/event-stream`; the client uses fetch streams under the hood.
- **No "session token endpoint" needed** for self-hosted ChatKit. The starter app pattern is: the FE points `useChatKit({ api: { url: "/chatkit", domainKey: "..." } })` at this endpoint and ChatKit's own protocol handles thread/session bookkeeping. (The `domainKey` is the OpenAI ChatKit domain key from your platform settings — required.)
- **Attachments** — add `POST/PUT /chatkit/attachments/{id}/upload` and `GET /chatkit/attachments/{id}/content` exactly as the customer-support sample does, delegating to `server.attachment_uploader`.

### Triage + 3 subagents using Agents SDK

```python
# agents.py (sketch)
from agents import Agent, ModelSettings, RunConfig, handoff
from chatkit.agents import AgentContext

def build_agents(get_agent_config):  # get_agent_config reads our Postgres table
    cfg = get_agent_config

    catalog_agent = Agent[AgentContext](
        name="catalog",
        instructions=cfg("catalog").instructions,
        model=cfg("catalog").model,             # e.g. "gpt-5.4-mini"
        tools=[list_catalog, get_product],
    )

    order_lookup_agent = Agent[AgentContext](
        name="order_lookup",
        instructions=cfg("order_lookup").instructions,
        model=cfg("order_lookup").model,
        tools=[get_order_status, list_orders_for_customer],
    )

    returns_agent = Agent[AgentContext](
        name="returns_cancel",
        instructions=cfg("returns_cancel").instructions,
        model=cfg("returns_cancel").model,
        tools=[cancel_order, place_return],
    )

    triage = Agent[AgentContext](
        name="triage",
        instructions=cfg("triage").instructions,
        model=cfg("triage").model,              # default "gpt-5.5"
        handoffs=[catalog_agent, order_lookup_agent, returns_agent],
    )
    return triage
```

The `ChatKitServer.respond` method runs `Runner.run_streamed(...)` and pipes events through `chatkit.agents.stream_agent_response` to the wire — exactly as `customer-support/backend/app/server.py` does. Wrapping `Runner` ourselves is *not* idiomatic and will break the streaming contract.

### Persisting to Postgres without breaking ChatKit

Implement a custom `chatkit.server.Store` whose methods (`save_thread`, `load_thread`, `append_thread_item`, etc.) write to our SQLAlchemy models. This makes Postgres the source of truth (kickoff's hard requirement) while keeping ChatKit happy. The sample uses an in-memory `MemoryStore`; we replace it with a `PostgresStore` and that's the only change needed at the ChatKit layer — the rest of the contract is unchanged.

In addition, we instrument:

- A SQLAlchemy `event.listen(...)` hook on assistant message inserts to capture token usage.
- A wrapper around `function_tool` that records tool name, args, duration, and result into a `tool_calls` table and as Prometheus metrics.

## GPT-5 Model Identifiers (verified against `developers.openai.com/api/docs/models/all`)

| Model ID | When to use | Confidence |
|----------|-------------|------------|
| `gpt-5.5` | Triage agent default — strongest reasoning, picks the right subagent. | HIGH (listed on OpenAI's models page) |
| `gpt-5.5-pro` | If a single agent ever needs heavy multi-step reasoning. Probably not needed in v1. | HIGH |
| `gpt-5.4` | Solid all-rounder. | HIGH |
| `gpt-5.4-mini` | **Default for the 3 subagents.** Near-frontier intelligence at low latency / cost — what OpenAI markets for cost-sensitive, high-volume workloads. | HIGH |
| `gpt-5.4-nano` | Fastest, cheapest. Use for the title-generation agent if we add one (the customer-support sample does). | HIGH |
| `gpt-5` (no suffix) | The previous-gen flagship. Available but superseded; keep as a selectable option in the admin model dropdown for parity. | HIGH |
| `gpt-5-mini`, `gpt-5-nano` | Older variants. Keep selectable for parity / regression testing. | HIGH |

**Default seed values** for the agents table:
```
triage           → gpt-5.5
catalog          → gpt-5.4-mini
order_lookup     → gpt-5.4-mini
returns_cancel   → gpt-5.4-mini
```

The admin Agents page shows a dropdown of all the above — change-and-save in DB is enough; the next `Runner.run` picks up the new model because we pass `model=cfg(...).model` at agent build time and rebuild on each request (cheap).

## Containerisation

### Backend Dockerfile (multi-stage)

```dockerfile
# syntax=docker/dockerfile:1.7
FROM python:3.13-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential libpq-dev && rm -rf /var/lib/apt/lists/*

FROM base AS builder
COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

FROM python:3.13-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
RUN apt-get update && apt-get install -y --no-install-recommends \
      libpq5 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY src/ ./src/
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
```

Final image size: ~180–220 MB. The build-stage compiler chain stays out of the runtime image.

### Frontend Dockerfile (Vite → Nginx)

```dockerfile
# syntax=docker/dockerfile:1.7
FROM node:22-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine AS runtime
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
```

Use `node:22-alpine` (current LTS); `node:24` is fine but adds churn for no benefit on a Vite static build.

### docker-compose.yml (no `version:` key)

```yaml
services:
  postgres:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes: [pg_data:/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
      interval: 5s

  redis:
    image: redis:7-alpine

  backend:
    build: ./apps/backend
    env_file: .env
    depends_on:
      postgres: { condition: service_healthy }
      redis: { condition: service_started }
    ports: ["8000:8000"]

  crm:
    build: ./apps/crm
    env_file: .env
    depends_on:
      postgres: { condition: service_healthy }
    ports: ["8001:8000"]

  user-frontend:
    build: ./apps/user-frontend
    ports: ["5173:80"]
    depends_on: [backend]

  admin:
    build: ./apps/admin
    ports: ["5174:80"]
    depends_on: [backend]

  prometheus:
    image: prom/prometheus:v3.0.0
    volumes: ["./infra/prometheus.yml:/etc/prometheus/prometheus.yml:ro"]
    ports: ["9090:9090"]

  grafana:
    image: grafana/grafana:11.4.0
    volumes:
      - ./infra/grafana/provisioning:/etc/grafana/provisioning:ro
      - ./infra/grafana/dashboards:/var/lib/grafana/dashboards:ro
    ports: ["3000:3000"]
    environment:
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD}

volumes:
  pg_data:
```

The Compose Spec dropped the `version:` field circa 2023; modern Compose ignores it with a warning. Skip it.

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| Plain Agents SDK | LangChain / LlamaIndex agents | **Never for this scaffold.** The whole point is portability into commercial OpenAI work; introducing a heavyweight third-party agent framework defeats it and wraps OpenAI's primitives behind a layer the client team will have to peel off. |
| SQLAlchemy 2 async | SQLModel | Use SQLModel only if you want a single Pydantic+SQLAlchemy class for very simple CRUD apps. SQLAlchemy 2's typed `Mapped[...]` API is now nearly as clean and is the "real" thing — fewer surprises around relationships and migrations. |
| asyncpg | psycopg 3 (async) | psycopg 3 is fine and supports COPY etc., but asyncpg is faster on chat-style workloads. Pick psycopg 3 if you need pgvector with the official `psycopg`-only wrappers. |
| Alembic | Atlas / Sqitch | Use Atlas if you want declarative schema state. Alembic is the SQLAlchemy-native answer and integrates with our auto-generation flow. |
| PyJWT | authlib (`joserfc`) | Use `joserfc` if you ever need OAuth/OIDC server work. For seeded-admin JWTs, PyJWT is the simpler choice. |
| argon2-cffi | bcrypt (raw, not via passlib) | bcrypt at cost factor 12+ is still safe in 2026. Pick raw `bcrypt>=4` if you're constrained by an environment that rejects argon2's CFFI bindings. **Never use `passlib`'s bcrypt** — it has known incompatibilities with current bcrypt versions. |
| structlog | loguru | Use loguru only if you want one line of setup and don't care about OpenTelemetry or processor-pipeline ergonomics. structlog wins for any service intended to ship to production. |
| TanStack Query v5 | SWR | Pick SWR for read-mostly content sites. Our admin has agent edits, optimistic UI, dependent table queries — Query's mutations and devtools are decisive. |
| Recharts | Tremor / Nivo / ECharts | Tremor is "Recharts + opinions"; if you specifically want copy-paste dashboard cards and don't mind shadcn-flavoured styling, Tremor saves time. Nivo / ECharts when you need exotic chart types. We don't. |
| Native WebSocket | socket.io | Use socket.io only when you need built-in rooms, multi-transport fallback, or auto-reconnect for free. We have one stream per admin user — overkill. |
| Polyfactory | factory-boy | factory-boy is fine and battle-tested but has no native Pydantic support; you end up writing more boilerplate. Polyfactory targets type-hinted models directly. |
| Vitest | Jest | Jest is fine but doesn't share Vite's module resolution; Vitest "just works" inside a Vite app. |
| TailAdmin (free) | TailAdmin Pro / shadcn/ui | Pro adds more pages we don't need. shadcn/ui is the "build your own design system" path — much more work, no faster to demo polish. |

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| `passlib` | Maintenance has lapsed; current bcrypt versions emit deprecation warnings or fail; FastAPI tutorials moved off it. | `argon2-cffi` (or raw `bcrypt>=4`). |
| `python-jose` | Last release ~3 years ago, unmaintained; FastAPI's own docs replaced it. | `PyJWT`. |
| `aioredis` | Deprecated and merged into redis-py; the standalone package is end-of-life. | `redis>=5` (use `redis.asyncio`). |
| Pydantic v1 | Unsupported in FastAPI 0.130+; an order of magnitude slower than v2. | `pydantic>=2.13`. |
| LangChain agents / wrapping the OpenAI Agents SDK | Defeats the scaffold's portability promise; client teams will rip it out. | Use Agents SDK directly; build small project-specific tools as plain `@function_tool` callables. |
| Wrapping ChatKit primitives in custom abstractions | Same reason. The kickoff explicitly says "Don't wrap or hide ChatKit/Agents primitives behind unnecessary abstractions." | Mount the official `ChatKitServer` on FastAPI as in the OpenAI samples. |
| `factory-boy` for Pydantic | No native Pydantic support; you re-declare every field. | `polyfactory`. |
| `socket.io` for one stream | Bundle weight, server-side wrapper, transport negotiation — none of which we need. | Native `WebSocket` with a small reconnect hook. |
| `tailwindcss-cli` direct invocation | Tailwind v4 has its own PostCSS plugin (`@tailwindcss/postcss`) and Vite plugin; CLI usage is for non-bundler projects. | `@tailwindcss/postcss` (TailAdmin uses it). |
| Old `version:` key in `docker-compose.yml` | Deprecated since the move to Compose Spec; emits warnings on modern Compose. | Just `services:` at the top. |
| `python-jose` cookbooks for OAuth2/JWT in 2026 articles | Still widely linked but stale; copy-paste leads to the abandoned dependency. | The current FastAPI security docs (`PyJWT` example). |

## Stack Patterns by Variant

**If a teammate forks this for a client engagement that needs richer end-user auth:**
- Replace the pre-chat name-only screen with a real auth flow (Auth0, WorkOS, Clerk).
- Mint the ChatKit session token on the backend after that auth, propagate the user's identity into agent context via `AgentContext`.
- Stack itself doesn't change.

**If a fork needs multi-tenancy:**
- Add a `tenant_id` column on every Postgres table; SQLAlchemy global `with_loader_criteria` filter or an explicit dependency-injected tenant scope.
- Compose stays the same; add a per-tenant subdomain or path-prefix on the gateway.

**If a fork needs production-grade hosting:**
- Swap Compose for Helm/Kustomize; the Dockerfiles stay.
- Replace local Postgres/Redis with managed services.
- Add CI (GitHub Actions) — the Make targets become CI steps unchanged.

## Version Compatibility

| Package A | Compatible With | Notes |
|-----------|-----------------|-------|
| `openai-chatkit==1.6.x` | `openai-agents>=0.14`, `openai>=2` | Verified by inspecting OpenAI starter app pyproject. |
| `openai-agents==0.15.0` | `openai>=2.33`, `python>=3.10` | 0.15 was released 2026-05-01 — pin a floor of `>=0.15` to avoid the 0.13.x model-literal lag for GPT-5.5. |
| `SQLAlchemy>=2.0.49` | `asyncpg>=0.30`, `<0.32` | Earlier SQLAlchemy 2.0 had asyncpg 0.29 incompatibilities; 2.0.49 + asyncpg 0.31 is the current good combo. |
| `FastAPI 0.136.x` | `pydantic>=2.7`, `<3` | FastAPI dropped Pydantic v1; minimum is bumped to 2.7. We pin 2.13 for the latest features. |
| `@openai/chatkit-react@^1.5` | `react>=18`, `@openai/chatkit@^1.6` | Peer-dep is `>=18`; React 19 works (verified by the customer-support sample). |
| `tailwindcss@4` | `@tailwindcss/postcss` (NOT `tailwindcss/postcss7-compat`) | v4 changed how it integrates with PostCSS; old `tailwind.config.js`-only configs still work but the canonical pattern is `@theme` blocks in CSS. |
| `react-router-dom@7` | `react>=18` | RR 7 is the post-Remix-merge major; APIs largely compatible with RR 6.x but check route element vs. `Component` prop. |
| `@tanstack/react-query@5` | `react>=18` | v5 is the current major; v4 is in maintenance. |
| `Playwright Python 1.59` + `pytest-playwright 0.7.2` | `pytest>=8`, `python>=3.10` | 0.7.2 added Pytest v9 support and dropped Python 3.9. |
| `pytest-asyncio==1.3.0` | `pytest>=8.2` | 1.x is the post-stable line; the 0.x series is gone. Use `asyncio_mode = "auto"` in `pyproject.toml`. |
| `node:22-alpine` build → `nginx:1.27-alpine` runtime | n/a | Standard split; don't stay on Node in the runtime image. |

## Sources

- https://pypi.org/project/openai-chatkit/ — verified `1.6.3` released 2026-03-04, requires Python >=3.10. (HIGH)
- https://pypi.org/project/openai-agents/ — verified `0.15.0` released 2026-05-01, requires Python >=3.10. (HIGH)
- https://github.com/openai/openai-chatkit-advanced-samples — canonical FastAPI + ChatKit + Agents SDK integration pattern; `examples/customer-support/backend/pyproject.toml` confirms `fastapi>=0.114.1,<0.116`, `uvicorn[standard]>=0.36`, `openai-chatkit>=1.6.0`, and the frontend uses `@openai/chatkit-react@^1.4.3`, `react@^19.2.0`, `vite@^7.1.9`, `tailwindcss@^3.4.13`. (HIGH)
- https://github.com/openai/openai-chatkit-starter-app — minimal self-hosted starter; useful contrast point. (HIGH)
- https://github.com/openai/openai-agents-python — Agents SDK source; verifies `Agent`, `Runner`, `handoff`, `function_tool`, `ModelSettings` API surface. (HIGH)
- https://openai.github.io/chatkit-python/quickstart/ — confirms FastAPI mount pattern: single `POST /chatkit` endpoint returning `StreamingResponse` for `StreamingResult`. (HIGH)
- https://platform.openai.com/docs/guides/chatkit — server-hosted ChatKit overview. (HIGH)
- https://developers.openai.com/api/docs/models/all — current GPT-5 model identifiers (`gpt-5`, `gpt-5-mini`, `gpt-5-nano`, `gpt-5.4`, `gpt-5.4-mini`, `gpt-5.4-nano`, `gpt-5.5`, `gpt-5.5-pro`). (HIGH)
- https://www.npmjs.com/package/@openai/chatkit-react — verified latest `1.5.0`; peer-deps `react/react-dom >=18`; depends on `@openai/chatkit@^1.6.0`. (HIGH)
- https://github.com/TailAdmin/free-react-tailwind-admin-dashboard — TailAdmin React (free) on React 19 + TS + Tailwind v4. (HIGH)
- https://pypi.org/project/fastapi/ — `0.136.1` released 2026-04-23. (HIGH)
- https://pypi.org/project/sqlalchemy/ — `2.0.49` released 2026-04-03. (HIGH)
- https://pypi.org/project/asyncpg/ — `0.31.0`. (HIGH)
- https://pypi.org/project/pydantic/ — `2.13.3` released 2026-04-20. (HIGH)
- https://pypi.org/project/alembic/ — `1.18.4`. (HIGH)
- https://pypi.org/project/redis/ — `7.4.0`. (HIGH)
- https://pypi.org/project/pyjwt/ — `2.12.1`. (HIGH)
- https://pypi.org/project/argon2-cffi/ — `25.1.0`. (HIGH)
- https://pypi.org/project/structlog/ — `25.5.0`. (HIGH)
- https://pypi.org/project/prometheus-fastapi-instrumentator/ — `7.1.0`. (HIGH)
- https://pypi.org/project/playwright/ — `1.59.0` released 2026-04-29. (HIGH)
- https://pypi.org/project/pytest-asyncio/ — `1.3.0`. (HIGH)
- https://github.com/fastapi/fastapi/discussions/9587 — community confirmation that `python-jose` is abandoned and FastAPI moved to PyJWT. (MEDIUM)
- https://docs.pydantic.dev/latest/migration/ — Pydantic v1 → v2 migration; v1 is unsupported. (HIGH)
- https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html — async usage patterns; the `postgresql+asyncpg://` URL form. (HIGH)
- https://fastapi.tiangolo.com/release-notes/ — FastAPI 0.136 release context, Pydantic v2.7 minimum. (HIGH)

---
*Stack research for: AI customer-support scaffold (Python+FastAPI / React+Tailwind / ChatKit+Agents SDK / Postgres+Redis / Docker Compose)*
*Researched: 2026-05-01*
