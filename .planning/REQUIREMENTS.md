# Requirements: AgentKit Scaffold

**Defined:** 2026-05-02
**Core Value:** Show clients a working, polished AI customer-support solution that proves we can ship real agentic systems — and give our own team a clean foundation to fork from when starting commercial projects.

## v1 Requirements

Requirements for initial release. Each maps to roadmap phases.

### Foundation

- [x] **FOUND-01**: Repo is a monorepo with `services/{backend,crm,user-frontend,admin-frontend}/` directory layout
- [x] **FOUND-02**: Root `Makefile` exposes every common dev/ops action as a target (run, build, test, migrate, seed, lint, demo, clean)
- [x] **FOUND-03**: `docker-compose.yml` orchestrates all services + Postgres + Redis + Prometheus + Grafana, runnable with one Make target for both local-dev and demo profiles
- [x] **FOUND-04**: All configuration sourced from `.env` files; `.env.example` documents every variable; no other config sources
- [x] **FOUND-05**: Pre-commit hooks enforce Ruff (Python) + Prettier/ESLint (TS) + secret scan
- [x] **FOUND-06**: Every persistence model includes an `org_id` column (single-tenant default value) so commercial forks don't require a rip-and-replace migration
- [x] **FOUND-07**: A `FORK_CHECKLIST.md` documents what a commercial fork removes/replaces (CRM, seeded admin, demo data, etc.)
- [x] **FOUND-08**: Project starts cleanly from `git clone` → `make demo` on a developer laptop (Docker required, nothing else installed globally)

### Dummy CRM Service

- [ ] **CRM-01**: Dummy CRM is a separate FastAPI service with its own Postgres database/schema and its own Alembic migrations — never shares `Base.metadata` with the backend
- [ ] **CRM-02**: CRM data model is designed around the field shape produced by `api_products_maslotom.py` (url, name, kbju, volume, composition, price, discount) plus order/return entities derived from it
- [ ] **CRM-03**: CRM exposes catalog endpoints: list (with filters/pagination), detail, availability check
- [ ] **CRM-04**: CRM exposes order endpoints: list by customer, get by id, place order, cancel order, order status/tracking
- [ ] **CRM-05**: CRM exposes return endpoints: create return, get return status
- [ ] **CRM-07**: A Make target seeds the CRM with realistic data (50+ products + customers + orders distributed across the last 30 days)
- [ ] **CRM-08**: CRM is reachable from the backend over the docker-compose network and is not exposed externally in the demo profile

### Backend Foundations

- [ ] **BEND-01**: Backend is Python 3.13 + FastAPI with an app factory pattern + lifespan setup
- [ ] **BEND-02**: Backend persistence uses SQLAlchemy 2.0 async + asyncpg + Alembic against PostgreSQL
- [ ] **BEND-03**: Backend models include `Conversation`, `Turn`, `ToolCall`, `AgentConfig`, `AdminUser`, plus ChatKit-state tables (`chatkit_threads`, `chatkit_items`)
- [ ] **BEND-04**: Backend exposes structured JSON logs (structlog) with per-conversation/turn correlation IDs
- [ ] **BEND-05**: Backend exposes a `/metrics` endpoint with Prometheus collectors covering HTTP, DB session, AI turn duration, tool-call duration, conversation count
- [ ] **BEND-06**: Backend serves a health-check endpoint suitable for docker-compose health probing
- [ ] **BEND-07**: Backend pins uvicorn to a single worker in v1 with a documented comment explaining the in-process pubsub constraint
- [ ] **BEND-08**: Backend reads all secrets/connection strings from env vars via pydantic-settings; refuses to start with dev secrets when `ENVIRONMENT=production`

### Admin Authentication

- [ ] **AUTH-01**: Backend seeds a single admin user from env-provided credentials on first start (idempotent — re-runs do not create duplicates)
- [ ] **AUTH-02**: Admin password is hashed with argon2 (never stored in plaintext) and verified on login
- [ ] **AUTH-03**: Backend issues a JWT (PyJWT) on successful admin login with a configurable TTL
- [ ] **AUTH-04**: Backend protects every `/api/admin/*` REST route with JWT auth; unauthenticated requests get 401
- [x] **AUTH-05**: Admin frontend stores the JWT in `localStorage` and attaches it as `Authorization: Bearer ...` on every API call
- [x] **AUTH-06**: Admin frontend redirects unauthenticated users to the Login screen and back to the originally requested route after login

### ChatKit Integration

- [x] **CHAT-01**: Backend mounts ChatKit's `ChatKitServer` (subclass `AgentKitServer`) as a single `POST /api/chatkit` endpoint per the official sample pattern
- [x] **CHAT-02**: Backend implements a `PgChatKitStore` against Postgres as the only write path for ChatKit thread/item state
- [x] **CHAT-03**: Backend exposes `POST /api/chatkit/session` that establishes an authenticated chat session bound to the user's name captured from the FE — issues an HttpOnly signed-JWT user-session cookie scoped to `Path=/api/chatkit` and returns `{conversation_id}`. Per Pitfall #11, the cookie is the credential; self-hosted ChatKit needs no `client_secret`.
- [x] **CHAT-04**: Backend implements sliding-TTL user-session cookie reissue on every successful `/api/chatkit*` request (FastAPI dep `get_user_session` mounted router-level). Idle ≥ 1h → cookie expired → 401 → FE re-prompts the name screen. Replaces the OpenAI-hosted ~~`getClientSecret` refresh pattern~~ (which doesn't apply to self-hosted ChatKit).
- [x] **CHAT-05**: Backend supports image and document attachments via ChatKit's native attachment endpoints; uploads are validated by size + MIME sniff + type allowlist (only OpenAI-supported types)
- [x] **CHAT-06**: Backend startup checks fail loudly if domain-key / public-key configuration is missing or wrong

### Multi-Agent AI Core

- [ ] **AI-01**: Backend defines a triage agent plus three specialised subagents — Order Lookup, Catalog/Product Q&A, Returns/Cancel — using the OpenAI Agents SDK natively (no custom wrappers)
- [ ] **AI-02**: Triage agent hands off to specialist subagents using native Agents SDK `handoff()` (one-way for v1, no specialist→triage cycles)
- [ ] **AI-03**: Each specialist subagent has a curated tool subset wired to the dummy CRM via `httpx.AsyncClient` (Order Lookup → orders + tracking; Catalog Q&A → catalog + availability; Returns/Cancel → orders + returns). Returns/Cancel grounds policy answers via its system-prompt instructions (admin-editable in Phase 7 AGNT-03).
- [ ] **AI-04**: Tool input models are concrete Pydantic models with `extra='forbid'`; a `make test-tool-schemas` target verifies generated JSON schemas reject banned constructs
- [ ] **AI-05**: An `AgentFactory` rebuilds the agent graph from current `agent_configs` rows on every request — admin edits to model/instructions take effect on next user message without restart
- [ ] **AI-06**: Per-conversation memory is handled via Agents SDK `Session` (no cross-conversation memory)
- [ ] **AI-07**: A `max_turns` cap and handoff `input_filter` prevent runaway loops between agents
- [ ] **AI-08**: Each agent's instructions include an anti-hallucination soft guardrail ("if unsure, say so; don't invent facts")
- [ ] **AI-09**: Available models for the admin selector are loaded dynamically from OpenAI's `/v1/models` at backend startup with caching; no hardcoded model IDs in the FE
- [ ] **AI-10**: Default seeded agent configs use models from the GPT-5 family (triage → flagship, subagents → mini)

### Conversation Observability (Persistence Pipeline)

- [ ] **OBS-01**: A single `PersistRunHooks` class is the only seam writing observability data: it persists normalised `Turn` and `ToolCall` rows, emits Prometheus metrics, and publishes events to the in-process `ConversationBus`
- [ ] **OBS-02**: Every AI turn is persisted with: conversation_id, agent name, model used, started_at, completed_at, latency, prompt tokens, completion tokens, reasoning tokens (when applicable), output text
- [ ] **OBS-03**: Every tool call is persisted with: parent turn_id, tool name, args (JSON), result (JSON), started_at, completed_at, latency, error (if any)
- [ ] **OBS-04**: ChatKit's JSONB write (via `Store`) and the normalised RunHooks write happen in the same per-turn unit so they cannot drift indefinitely
- [ ] **OBS-05**: An in-process `ConversationBus` with a swappable interface exposes turn/tool-call events to subscribers (the admin WebSocket)

### Admin REST API

- [x] **REST-01**: `GET /api/admin/conversations` lists conversations with filters (date range, status, has-tool-calls, agent, user-name search) and pagination
- [x] **REST-02**: `GET /api/admin/conversations/{id}` returns the full conversation: turns + tool calls + timings + token usage + user name + start/end timestamps + total messages
- [x] **REST-03**: `GET /api/admin/agents` returns the configurable agent list (name, role, model, prompt, last_edited)
- [x] **REST-04**: `PATCH /api/admin/agents/{id}` accepts model + prompt instructions edits (and other configurable fields), validates against allowed models, and returns the updated agent
- [x] **REST-05**: `GET /api/admin/stats/overview` returns aggregated dashboard data (volume by day/hour with comparison period, p50/p95 turn latency, tool-call latency, tool-usage breakdown, durations + average messages per conversation) for a configurable time range and granularity
- [x] **REST-06**: All admin REST responses use Pydantic schemas; pagination is consistent across endpoints

### Admin WebSocket Live Stream

- [x] **WS-01**: `WS /api/admin/ws/conversations/{id}` streams live conversation events (new turns, tool calls, completion) to a connected admin
- [x] **WS-02**: WS authentication uses the `Sec-WebSocket-Protocol: Bearer.<jwt>` subprotocol pattern (browsers can't set Authorization on WS open)
- [x] **WS-03**: On WS connect, the server sends a snapshot of the current conversation state followed by live events
- [x] **WS-04**: WS scope is strictly limited to live conversation streaming — no other endpoints use WS in v1

### User Frontend (Chat)

- [ ] **UFE-01**: User frontend is forked from OpenAI's self-hosted ChatKit sample (Vite + React 19 + `@openai/chatkit-react` + Tailwind 3.4) — kept intentionally minimal
- [ ] **UFE-02**: A pre-chat screen with a single name input gates access to the chat; the entered name is sent to the backend and bound to the conversation
- [ ] **UFE-03**: After name entry, the chat panel mounts using ChatKit defaults (streaming, typing indicators, retry, regenerate, attachment previews, copy, message timestamps)
- [x] **UFE-04** *(SUPERSEDED by Phase 4 D-19 LOCKED — 2026-05-05)*: Phase 4 D-19 LOCKED — sliding-1h HttpOnly cookie auto-reissues on every /api/chatkit* request; ChatKitPanel's onError handler maps HTTP 401 to onSessionExpired which clears local state and re-prompts the pre-chat name screen per Phase 4 D-19. Original wording: ~~"ChatKit `getClientSecret` refresh handler is wired so the chat session survives token rotation"~~. Rationale in `.planning/phases/04-chatkit-integration/04-CONTEXT.md` D-19.
- [x] **UFE-05** *(SUPERSEDED by Phase 7 D-13 — 2026-05-05)*: User FE renders pure messaging like the OpenAI demo — NO handoff indicator and NO agent metadata. Agent identity is admin-side only (Phase 7 D-14 agent-name pill in Conversation Detail). Original wording: ~~"User frontend renders an inline handoff indicator when the AI hands off between agents ('Connecting you with Returns specialist…')"~~. Rationale in `.planning/phases/07-frontends-user-chat-admin-panel/07-CONTEXT.md` D-13.
- [ ] **UFE-06**: User frontend supports image and document uploads natively via ChatKit
- [ ] **UFE-07**: User frontend has a polished theme (accent colour + light/dark) consistent with the overall demo

### Admin Frontend — Layout + Login

- [ ] **AFE-01**: Admin frontend is built from TailAdmin (free MIT React 19 + Tailwind v4 + TS template), forking only what's needed
- [ ] **AFE-02**: Login screen accepts email + password, calls the backend, stores the JWT, redirects to Dashboard on success
- [ ] **AFE-03**: Default app layout is a left sidebar + main content area with at minimum sidebar links: Dashboard, Conversations, Agents (settings)
- [ ] **AFE-04**: Layout is fully responsive across `sm` / `md` / `lg` breakpoints; mobile shows a collapsible sidebar
- [ ] **AFE-05**: Visual style is dashboard-like but lively (not formal): cohesive accent colour, hover transitions on interactive elements, optional minimal gradients, skeleton loaders, dark-mode supported
- [ ] **AFE-06**: Logout clears the JWT and returns to Login

### Admin Frontend — Dashboard

- [ ] **DASH-01**: Dashboard renders a row of KPI tiles for v1 metrics: total conversations, total messages, average messages per conversation, average conversation duration, p50/p95 turn latency
- [ ] **DASH-02**: Dashboard renders a Volume chart (conversations over time) with selectable time range (1d/7d/30d/custom) and granularity (hour/day)
- [ ] **DASH-03**: Dashboard renders a Latency chart showing p50/p95 turn latency over the same time range
- [ ] **DASH-04**: Dashboard renders a Tool-usage breakdown (which CRM tool calls happened how often) over the time range
- [ ] **DASH-05**: Dashboard renders a Conversation-duration / messages-per-chat distribution view
- [ ] **DASH-06**: Dashboard handles empty/loading/error states for each chart and KPI

### Admin Frontend — Conversations

- [ ] **CONV-01**: Conversations list is a table with columns covering at minimum: started-at, user name, last activity, total messages, total tool calls, status; with pagination
- [ ] **CONV-02**: Conversations list has filters at the top covering at minimum: date range, status, agent, has-tool-calls, user name search
- [ ] **CONV-03**: Active filters render as removable chips; filter state is encoded in the URL so views are shareable/refresh-stable
- [ ] **CONV-04**: Clicking a conversation row opens the conversation detail page
- [ ] **CONV-05**: Conversation detail has a two-card layout: left card (chat history), right card (conversation info)
- [ ] **CONV-06**: Left card styles messages like a real chat — user messages on the left, AI messages on the right; turn timestamps visible
- [ ] **CONV-07**: Each AI message has an expandable detailed-metadata view showing tool calls (name + args + result + latency), per-turn timings (started_at, completed_at, total latency), and token usage (prompt + completion + reasoning)
- [ ] **CONV-08**: Right card shows conversation info: user name, started/ended at, total messages, last activity, agents involved, total tool calls, total tokens
- [ ] **CONV-09**: Conversation detail offers a "Live" toggle that subscribes to the WS endpoint and appends live turns/tool calls in real time
- [ ] **CONV-10**: Live mode uses auto-scroll-when-at-bottom UX with a "Jump to latest" button when scrolled up

### Admin Frontend — Agents Management

- [ ] **AGNT-01**: Agents page renders a table of configurable agents with columns: name, role, current model, last edited
- [ ] **AGNT-02**: Clicking an agent row opens an edit form
- [ ] **AGNT-03**: Edit form lets the admin change at minimum: model (dropdown of models loaded from the backend / OpenAI), prompt instructions (multiline / code editor)
- [ ] **AGNT-04**: Form validates the model against the dynamically-loaded list before save; saves via PATCH and returns to the list
- [ ] **AGNT-05**: Edits to an agent take effect on the next user message (no backend restart required)

### Observability Tooling

- [x] **TOOL-01**: Prometheus is provisioned in docker-compose with a scrape config covering the backend `/metrics` and CRM `/metrics`
- [x] **TOOL-02**: Grafana is provisioned in docker-compose with the Prometheus datasource + a dashboard JSON committed to `infra/grafana/`
- [x] **TOOL-03**: The Grafana dashboard mirrors the v1 admin metric set (volume, latency p50/p95, tool usage, durations + avg messages per chat) and adds per-service uptime + error rate
- [x] **TOOL-04**: Every Grafana panel sets a `noValue` configuration so cold-start with no data shows useful messaging instead of blank
- [x] **TOOL-05**: A Make target opens the Grafana dashboard in the browser

### Containerisation & Demo Deploy

- [x] **DEPL-01**: Every service has a Dockerfile (Python services use multi-stage `python:3.13-slim` + uv; FE services use a `node:22-alpine` build stage piped into `nginx:1.27-alpine` runtime)
- [x] **DEPL-02**: Compose has separate dev (with hot-reload + bind mounts) and demo (no bind mounts, optimised image builds) profiles
- [x] **DEPL-03**: A single `make demo` target builds + starts the entire stack ready for a client walkthrough; logs are inspectable
- [x] **DEPL-04**: Local-dev workflow has its own Make target with hot reload across services

### Testing

- [x] **TEST-01**: Backend unit tests cover persistence models, agent factory, tool schemas, and `PersistRunHooks` behaviour with mocked OpenAI clients
- [x] **TEST-02**: Backend integration tests run against a real Postgres + dummy CRM (via testcontainers or compose) and assert end-to-end turn → tool call → persistence path
- [x] **TEST-03**: Frontend (admin + user) has Vitest + React Testing Library unit tests for critical components (auth flow, conversations list, conversation detail, agent edit, name screen)
- [x] **TEST-04**: Playwright E2E covers the demo happy path: user types name → asks an order question → AI calls CRM tool → returns answer; admin sees the conversation appear and expands turn metadata
- [x] **TEST-05**: A layered LLM-mocking strategy is documented and enforced (unit-mocks + cassettes + manual smoke); a `make test` target runs the entire suite locally without external network calls

### Demo Polish

- [x] **POL-01**: Backend ships with a realistic demo seed: 50+ conversations distributed across the last 30 days with varied lengths, outcomes, agent involvements, and tool-call counts
- [x] **POL-02**: Demo seed is deterministic and idempotent (same `make seed` run → same data); names are faker-generated, products curated from the parser-derived dataset
- [x] **POL-03**: Every loading state has a timeout + error handler; every error state has a recovery action (retry / contact-admin / etc.)
- [x] **POL-04**: ChatKit `onError` is handled with a polished UI fallback rather than a console error
- [x] **POL-05**: A documented "demo walkthrough" script (`docs/DEMO.md`) walks a presenter through the 3-5 minute story end-to-end

## v2 Requirements

Deferred to future release. Tracked but not in current roadmap.

### Human Handoff (Future)

- **HAND-01**: Conversation status field supports an "escalated" state
- **HAND-02**: Admin can take over a conversation and respond to the user from the admin panel
- **HAND-03**: AI surfaces an explicit hand-off-to-human signal when its confidence is low

### Multi-Tenancy (Future)

- **TENT-01**: Multi-tenant identity model with per-tenant admin users
- **TENT-02**: All resource queries scoped by tenant
- **TENT-03**: Tenant-aware Prometheus metrics labels

### Cost Observability (Future)

- **COST-01**: Per-conversation $ cost calculation
- **COST-02**: Dashboard widget for AI cost trends
- **COST-03**: Per-agent cost attribution

### Other Future Capabilities

- **FUT-01**: Real end-user authentication (email, OAuth, etc.)
- **FUT-02**: CSAT / NPS rating after each conversation
- **FUT-03**: Audit log for admin actions (who edited which agent when)
- **FUT-04**: Voice / audio input modalities
- **FUT-05**: CI pipeline (GitHub Actions) for tests + image builds
- **FUT-06**: Real CRM integrations (replace dummy CRM with client-specific systems on fork)
- **FUT-07**: Conversation summary / cross-conversation memory
- **FUT-08**: Agent prompt version history + diff viewer
- **FUT-09**: A/B testing framework for agent prompts/models

## Out of Scope

Explicitly excluded. Documented to prevent scope creep.

| Feature | Reason |
|---------|--------|
| Human handoff in v1 | Demo focuses on AI capability + observability/configuration; per-client forks add escalation specific to their support flow |
| Multi-tenancy in data model in v1 | Single-tenant scaffold; `org_id` is present so commercial forks can layer multi-tenancy without ripping out models |
| AI cost / token-spend dashboard widgets | Not in v1 metric set per user selection; per-turn token usage is still surfaced at conversation-detail level for observability |
| Voice / audio input | Only image + document modalities supported in v1; voice is a per-client fork concern |
| Real CRM integrations | The dummy CRM is intentionally throwaway; commercial forks plug in the client's real APIs |
| CI/CD pipelines | Local Makefile targets only in v1; CI can be added later without architectural impact |
| End-user authentication beyond a name input | Kickoff is explicit: minimal user FE; richer auth is a per-client fork concern |
| Custom message renderer / themed chat UI rewrite | ChatKit defaults are the chat UI; theming only, no rewrites — protects fork portability |
| LangChain / other agent-framework wrappers on top of Agents SDK | Native Agents SDK only; wrapping kills the "ports cleanly into commercial OpenAI work" promise |
| Service layer that just calls repositories | Routes call repos directly; abstraction only when there's a second consumer |
| Auto-generated TypeScript types from OpenAPI | Hand-written shared types — codegen noise outweighs benefit at this scale |
| Postgres LISTEN/NOTIFY or external pubsub in v1 | In-process asyncio bus is sufficient for single-process backend; swappable interface enables Redis swap on fork |
| Multi-worker uvicorn in v1 | Single worker pinned because in-process pubsub depends on it; documented swap path for forks needing horizontal scale |
| Real-time conversation-list streaming (vs detail-only) | WS scope strictly limited to live conversation detail; list refreshes on poll |
| Cross-conversation user memory | Per-conversation Session memory only; cross-session memory is a per-client fork concern |
| Manager-pattern multi-agent orchestration | Native Agents SDK `handoff()` only; managers/routers add complexity without demo benefit |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| FOUND-01 | Phase 1 | Complete |
| FOUND-02 | Phase 1 | Complete |
| FOUND-03 | Phase 8 | Complete |
| FOUND-04 | Phase 1 | Complete |
| FOUND-05 | Phase 1 | Complete |
| FOUND-06 | Phase 1 | Complete |
| FOUND-07 | Phase 1 | Complete |
| FOUND-08 | Phase 1 | Complete |
| CRM-01 | Phase 2 | Pending |
| CRM-02 | Phase 2 | Pending |
| CRM-03 | Phase 2 | Pending |
| CRM-04 | Phase 2 | Pending |
| CRM-05 | Phase 2 | Pending |
| CRM-07 | Phase 2 | Pending |
| CRM-08 | Phase 2 | Pending |
| BEND-01 | Phase 3 | Pending |
| BEND-02 | Phase 3 | Pending |
| BEND-03 | Phase 3 | Pending |
| BEND-04 | Phase 3 | Pending |
| BEND-05 | Phase 3 | Pending |
| BEND-06 | Phase 3 | Pending |
| BEND-07 | Phase 3 | Pending |
| BEND-08 | Phase 3 | Pending |
| AUTH-01 | Phase 3 | Pending |
| AUTH-02 | Phase 3 | Pending |
| AUTH-03 | Phase 3 | Pending |
| AUTH-04 | Phase 3 | Pending |
| AUTH-05 | Phase 6 | Complete |
| AUTH-06 | Phase 6 | Complete |
| CHAT-01 | Phase 4 | Complete |
| CHAT-02 | Phase 4 | Complete |
| CHAT-03 | Phase 4 | Complete |
| CHAT-04 | Phase 4 | Complete |
| CHAT-05 | Phase 4 | Complete |
| CHAT-06 | Phase 4 | Complete |
| AI-01 | Phase 5 | Pending |
| AI-02 | Phase 5 | Pending |
| AI-03 | Phase 5 | Pending |
| AI-04 | Phase 5 | Pending |
| AI-05 | Phase 5 | Pending |
| AI-06 | Phase 5 | Pending |
| AI-07 | Phase 5 | Pending |
| AI-08 | Phase 5 | Pending |
| AI-09 | Phase 5 | Pending |
| AI-10 | Phase 5 | Pending |
| OBS-01 | Phase 5 | Pending |
| OBS-02 | Phase 5 | Pending |
| OBS-03 | Phase 5 | Pending |
| OBS-04 | Phase 5 | Pending |
| OBS-05 | Phase 5 | Pending |
| REST-01 | Phase 6 | Complete |
| REST-02 | Phase 6 | Complete |
| REST-03 | Phase 6 | Complete |
| REST-04 | Phase 6 | Complete |
| REST-05 | Phase 6 | Complete |
| REST-06 | Phase 6 | Complete |
| WS-01 | Phase 6 | Complete |
| WS-02 | Phase 6 | Complete |
| WS-03 | Phase 6 | Complete |
| WS-04 | Phase 6 | Complete |
| UFE-01 | Phase 7 | Pending |
| UFE-02 | Phase 7 | Pending |
| UFE-03 | Phase 7 | Pending |
| UFE-04 | Phase 7 | Superseded |
| UFE-05 | Phase 7 | Superseded |
| UFE-06 | Phase 7 | Pending |
| UFE-07 | Phase 7 | Pending |
| AFE-01 | Phase 7 | Pending |
| AFE-02 | Phase 7 | Pending |
| AFE-03 | Phase 7 | Pending |
| AFE-04 | Phase 7 | Pending |
| AFE-05 | Phase 7 | Pending |
| AFE-06 | Phase 7 | Pending |
| DASH-01 | Phase 7 | Pending |
| DASH-02 | Phase 7 | Pending |
| DASH-03 | Phase 7 | Pending |
| DASH-04 | Phase 7 | Pending |
| DASH-05 | Phase 7 | Pending |
| DASH-06 | Phase 7 | Pending |
| CONV-01 | Phase 7 | Pending |
| CONV-02 | Phase 7 | Pending |
| CONV-03 | Phase 7 | Pending |
| CONV-04 | Phase 7 | Pending |
| CONV-05 | Phase 7 | Pending |
| CONV-06 | Phase 7 | Pending |
| CONV-07 | Phase 7 | Pending |
| CONV-08 | Phase 7 | Pending |
| CONV-09 | Phase 7 | Pending |
| CONV-10 | Phase 7 | Pending |
| AGNT-01 | Phase 7 | Pending |
| AGNT-02 | Phase 7 | Pending |
| AGNT-03 | Phase 7 | Pending |
| AGNT-04 | Phase 7 | Pending |
| AGNT-05 | Phase 7 | Pending |
| TOOL-01 | Phase 8 | Complete |
| TOOL-02 | Phase 8 | Complete |
| TOOL-03 | Phase 8 | Complete |
| TOOL-04 | Phase 8 | Complete |
| TOOL-05 | Phase 8 | Complete |
| DEPL-01 | Phase 8 | Complete |
| DEPL-02 | Phase 8 | Complete |
| DEPL-03 | Phase 8 | Complete |
| DEPL-04 | Phase 8 | Complete |
| TEST-01 | Phase 8 | Complete |
| TEST-02 | Phase 8 | Complete |
| TEST-03 | Phase 8 | Complete |
| TEST-04 | Phase 8 | Complete |
| TEST-05 | Phase 8 | Complete |
| POL-01 | Phase 8 | Complete |
| POL-02 | Phase 8 | Complete |
| POL-03 | Phase 8 | Complete |
| POL-04 | Phase 8 | Complete |
| POL-05 | Phase 8 | Complete |

**Coverage:**
- v1 requirements: 113 total
- Mapped to phases: 113 (full coverage)
- Unmapped: 0

**Per-phase distribution:**

| Phase | Requirement Count |
|-------|-------------------|
| Phase 1: Foundation & Build Harness | 7 |
| Phase 2: Dummy CRM Service + Seed | 7 |
| Phase 3: Backend Foundations + Admin Auth | 12 |
| Phase 4: ChatKit Integration | 6 |
| Phase 5: Multi-Agent AI Core + Persist Observability | 15 |
| Phase 6: Admin REST + WebSocket Live Stream | 12 |
| Phase 7: Frontends — User Chat + Admin Panel | 34 |
| Phase 8: Observability Tooling, Containerisation & Demo Hardening | 20 |

---
*Requirements defined: 2026-05-02*
*Last updated: 2026-05-01 after roadmap creation*
