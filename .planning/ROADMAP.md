# Roadmap: AgentKit Scaffold

## Overview

AgentKit Scaffold is built spine-out: the architectural seams that make the scaffold both a credible sales demo and a clean fork target are established before any user-visible polish. Phase 1 sets the conventions (monorepo layout, Make/Compose/`.env` hygiene, `org_id` posture, lint rules) so they calcify correctly. Phase 2 ships the dummy CRM as a fully-isolated service before the backend exists, preventing the "shared `Base.metadata`" antipattern that would forklift a commercial fork. Phases 3-6 build the backend spine in dependency order: foundations + auth, then ChatKit integration (mounted natively, no wrappers), then agents bundled with the `PersistRunHooks` observability seam, then admin REST + WebSocket sharing the same persistence schema. Phase 7 builds both frontends in parallel against working backend contracts. Phase 8 closes the loop with Grafana provisioning, container polish, demo seed, and the deviation-tested `make demo` quality bar that turns "competent features" into "demo-ready."

The dependency graph is linear at the spine with one parallel arm (Phase 7 frontends). Granularity is `standard`; 8 phases reflects the natural seams of this multi-microservice scaffold without padding or compressing load-bearing ordering decisions.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation & Build Harness** - Monorepo layout, Make/Compose/.env hygiene, lint, fork posture, `org_id` convention (completed 2026-05-02)
- [x] **Phase 2: Dummy CRM Service + Seed** - Isolated FastAPI CRM with own DB schema, catalog/orders/returns endpoints, deterministic seed (completed 2026-05-02)
- [x] **Phase 3: Backend Foundations + Admin Auth** - FastAPI app factory, persistence models with `org_id`, structlog, JWT-protected admin auth seeded from env (completed 2026-05-03)
- [x] **Phase 4: ChatKit Integration** - `PgChatKitStore` as the single thread-persistence seam, ChatKit endpoints, attachment validation (completed 2026-05-03)
- [x] **Phase 5: Multi-Agent AI Core + Persist Observability** - Triage + 3 subagents with native handoffs, dynamic models, `PersistRunHooks` writing turns/tool calls + emitting metrics + publishing to bus (completed 2026-05-04; HUMAN-UAT pending for 4 live-LLM items)
- [x] **Phase 6: Admin REST + WebSocket Live Stream** - Admin REST surface (conversations, agents, stats) and the single sanctioned WS for live-conversation streaming (completed 2026-05-04; 12 code-review findings resolved post-verification)
- [x] **Phase 7: Frontends — User Chat + Admin Panel** - User pre-chat + ChatKit panel and admin login/dashboard/conversations/agents pages, built in parallel (completed 2026-05-05)
- [x] **Phase 7.1: Phase 7 Gap Closure (INSERTED)** - Lock in 6 UAT hotfixes with regression tests; close plan-spec drift discovered when running real ChatKit messages end-to-end (completed 2026-05-05)
- [x] **Phase 7.2: Admin Panel Polish + Backend Bug Fixes (INSERTED)** - Admin-FE layout/dark-mode/formatting/feature-removal sweep + 5 backend bugs blocking demo readiness (agents 405, broken WebSocket live updates, broken duration KPIs, frozen "active" status, Turn-detail ValueError) (completed 2026-05-06; UAT polish bundle: dot date separator, dashboard s/ms, chat-card scroll containment, flatpickr DateRangePicker swap, dark-theme sweep)
- [x] **Phase 7.3: User Identity Architecture + Search-Products Spec Change (INSERTED)** - Mint a stable customer_id at name submit; thread it through `RequestContext` so CRM tool calls happen on behalf of the user implicitly (no user_id arg in `function_tool` signatures, no user_id in agent prompts); rework `search_products` to drop the `q` parameter so AI fetches the catalog when uncertain (completed 2026-05-06; HUMAN-UAT pending for 4 visual items)
- [x] **Phase 7.4: Full Agent Run-History Context Preservation (INSERTED)** - Persist every RunItem (tool calls/outputs, reasoning, handoffs) and replay the full ordered sequence into `Runner.run_streamed()` so follow-up turns retain prior tool context (completed 2026-05-07; REVIEW status: fixed; HUMAN-UAT pending for live-LLM 2-turn replay + alembic idempotency)
- [ ] **Phase 8: Observability Tooling, Containerisation & Demo Hardening** - Grafana provisioning, Dockerfiles + compose profiles, realistic seed, deviation-tested `make demo`, fork checklist finalised

## Phase Details

### Phase 1: Foundation & Build Harness
**Goal**: A teammate can `git clone` and have a working monorepo skeleton — `make help` lists every workflow target, pre-commit hooks are enforced, `.env.example` documents every variable, and the conventions that the rest of the scaffold depends on are calcified before any application code is written.
**Depends on**: Nothing (first phase)
**Requirements**: FOUND-01, FOUND-02, FOUND-04, FOUND-05, FOUND-06, FOUND-07, FOUND-08
**Success Criteria** (what must be TRUE):
  1. `git clone` followed by `make help` lists every common dev/ops target (run, build, test, migrate, seed, lint, demo, clean) with one-line descriptions
  2. `services/{backend,crm,user-frontend,admin-frontend}/` directories exist with placeholder structure, and a single root `.env.example` documents every variable across all services
  3. Pre-commit hooks block a commit that introduces a Ruff violation, an ESLint/Prettier violation, or a string matching a known secret pattern (e.g. `sk-`)
  4. A documented `org_id` convention is captured (project skill / ADR) and a `FORK_CHECKLIST.md` skeleton lists what a commercial fork removes/replaces
  5. The repo's branch policy and worktree conventions are wired into the Makefile so `make demo` and `make dev` are the only entry points required for a developer laptop
**Plans**: TBD
**Guardrails (from PITFALLS.md)**:
  - Pitfall #21 (`.env` sprawl) — single root `.env.example`, pre-commit secret scan
  - Pitfall #22 (Makefile-as-orchestrator) — root Makefile is thin, every target `.PHONY`, `make help` is mandatory
  - Pitfall #6 (`Runner.run_sync` lint rule) — Ruff custom rule banning `Runner.run_sync` in `services/` (anticipates Phase 5)
  - Pitfall #13 (`org_id` posture) — convention captured before first migration runs
  - Pitfall #19 (test posture decision) — layered LLM-mocking strategy documented
  - Pitfall #14 (CRM coupled to backend) — directory layout enforces isolation; `services/crm/` is its own service from day one

### Phase 2: Dummy CRM Service + Seed
**Goal**: A standalone FastAPI CRM service is reachable on the docker-compose network, exposes catalog / orders / returns endpoints, and is seeded with realistic data shaped after the reference parser. The architectural seam — separate database, separate Alembic, no shared SQLAlchemy `Base` — is locked in so the agents in later phases can only couple to the CRM via HTTP.
**Depends on**: Phase 1
**Requirements**: CRM-01, CRM-02, CRM-03, CRM-04, CRM-05, CRM-07, CRM-08
**Success Criteria** (what must be TRUE):
  1. `make seed-crm` populates the CRM with 50+ products plus customers and orders distributed across the last 30 days, deterministically (same seed run → same data)
  2. `curl http://crm:8000/api/products`, `/api/orders/{id}`, `/api/returns/{id}`, and `/api/customers/{id}` from inside the docker-compose network return realistic responses; the CRM is unreachable from the host machine in the demo profile
  3. The CRM uses its own Postgres schema/database with its own Alembic history — no SQLAlchemy model in the CRM service is importable from the backend service
  4. `make refresh-catalog` (one-shot maintenance) parses live maslotom.com and rewrites `services/crm/seed/products.json` + `services/crm/seed/images/`; both fixture artifacts are committed so `make demo` works fully offline after the first refresh
  5. Deleting the entire `services/crm/` directory leaves the rest of the scaffold buildable (verifies the architectural seam holds)
**Plans:** 11 plans
- [x] 02-01-PLAN.md — Spec edits: remove CRM-06 from REQUIREMENTS/ROADMAP/Phase 5, correct CONTEXT.md crib table
- [x] 02-02-PLAN.md — Add Phase 2 Python deps (sqlalchemy, asyncpg, alembic, pydantic-settings, requests, faker, polyfactory) + activate CRM_DATABASE_URL in .env.example
- [x] 02-03-PLAN.md — DB bootstrap: infra/postgres/init.sql + docker-compose mount + Dockerfile bakes seed/ + provisions runtime_images/
- [x] 02-04-PLAN.md — SQLAlchemy 2.0 Mapped models with org_id ADR (Product, Customer, Order/OrderItem, Return + enums)
- [x] 02-05-PLAN.md — Alembic init + env.py with all 4 Pitfall #9 mitigations + first migration
- [x] 02-06-PLAN.md — FastAPI app structure: config, db session, schemas, routers, main.py with lifespan + StaticFiles
- [x] 02-07-PLAN.md — Router endpoint bodies: /api/products, /api/orders (with D-08 cancel guard), /api/returns (with D-09), /api/customers
- [x] 02-08-PLAN.md — Adapted parser script + commit fixture (seed/products.json + seed/images/) + capture test fixture
- [x] 02-09-PLAN.md — Faker seed module + Make targets (migrate-crm, seed-crm, refresh-catalog, verify-seam, migrate-crm-revision)
- [x] 02-10-PLAN.md — Test suite: 9 files covering all CRM-XX requirements + Pitfall A determinism + Pitfall #14 seam guard
- [x] 02-11-PLAN.md — Phase 2 acceptance verification: SC1-SC5 + 7 phase-internal checks → 02-VERIFICATION.md
**Guardrails (from PITFALLS.md)**:
  - Pitfall #14 (CRM coupled into backend's data model) — separate `Base`, separate Alembic, separate database/schema; verified by the "delete crm/" test
  - Pitfall #9 (Alembic async setup) — explicit model imports in `env.py`, `NullPool`, `%`-escaping verified for the CRM service's migrations from day one (sets the pattern for the backend)
  - Pitfall #17 (fake seed) — seed uses faker for names + curated products from the parser-shape; varied prices, realistic distributions

### Phase 3: Backend Foundations + Admin Auth
**Goal**: The backend FastAPI app starts cleanly, persists every domain model with an `org_id` column, exposes structured logs and a `/metrics` endpoint, and accepts admin login via JWT against a database-stored admin user that was seeded from env on first start. This is the spine that every later phase mounts onto.
**Depends on**: Phase 1
**Requirements**: BEND-01, BEND-02, BEND-03, BEND-04, BEND-05, BEND-06, BEND-07, BEND-08, AUTH-01, AUTH-02, AUTH-03, AUTH-04
**Success Criteria** (what must be TRUE):
  1. `make backend-up` starts the backend; `GET /health` returns 200 and `GET /metrics` exposes Prometheus collectors covering HTTP, DB session pool, and the AI-turn / tool-call / conversation-count placeholders
  2. Every persisted model (`Conversation`, `Turn`, `ToolCall`, `AgentConfig`, `AdminUser`, `chatkit_threads`, `chatkit_items`) has an `org_id` column with a single-tenant default; `alembic upgrade head` from an empty DB creates the schema cleanly
  3. On first startup the backend seeds a single admin user from env-provided credentials (idempotent — re-runs do not create duplicates); the password is hashed with argon2 and verified on login
  4. `POST /api/admin/auth/login` with valid credentials returns a JWT; every `/api/admin/*` route returns 401 without a valid `Authorization: Bearer ...` header
  5. The backend refuses to start when `ENVIRONMENT=production` and any dev secret (JWT secret, admin password) still equals its dev default
**Plans:** 11 plans
- [x] 03-01-PLAN.md — Phase 3 prerequisites: pyproject.toml deps + .env.example activations + init.sql agentkit_test + Dockerfile HEALTHCHECK /ready + CMD --workers 1 (BEND-07)
- [x] 03-02-PLAN.md — Settings module + prod-secret validator (D-04..D-07) + 7-case unit test using direct Settings(_env_file=None, ...) instantiation
- [x] 03-03-PLAN.md — Persistence layer: 7 SQLAlchemy 2.0 models with org_id (ADR 0001), Base, db.py session deps (D-14)
- [x] 03-04-PLAN.md — Alembic init: env.py with 4 Pitfall #9 mitigations, first migration (7 tables), Makefile migrate-backend + migrate-backend-revision
- [x] 03-05-PLAN.md — Auth utilities: argon2-cffi password hashing + PyJWT HS256 with algorithms=["HS256"] list defense (D-09)
- [x] 03-06-PLAN.md — Admin auth router: public_router (/login) + protected_router (/logout, /me) with router-level Depends(get_current_admin) (D-10)
- [x] 03-07-PLAN.md — Observability: structlog with 3 contextvars + 6 Prometheus collectors registered with zero values (Pitfall #18)
- [x] 03-08-PLAN.md — main.py: lifespan + engine + middleware + /health + /ready (SELECT 1) + /metrics; Makefile backend-up target (SC1 entry point)
- [x] 03-09-PLAN.md — Admin seed: upsert_admin with .lower() email normalisation (T-03-09-07 cross-plan invariant); Makefile seed-admin filled
- [x] 03-10-PLAN.md — Test bucket (D-16): conftest + 8 tests (test_health extension, test_passwords, test_jwt, test_auth_login, test_auth_me, test_seed_admin, test_no_crm_import, test_migration_schema)
- [x] 03-11-PLAN.md — Gap closure (CR-01 + CR-02): jwt.py options={"require": [...]} + dependencies.py (jwt.InvalidTokenError, ValueError) catch + uuid.UUID hoist + 2 regression tests; restores SC4 / unblocks AUTH-04
**Guardrails (from PITFALLS.md)**:
  - Pitfall #8 (SQLAlchemy session lifecycle) — `async def` deps with `async with AsyncSession(...) as session: yield`; pool size tuned; no session passed to background tasks
  - Pitfall #9 (Alembic gotchas) — explicit model imports in `env.py`, `NullPool`, `%` escaping, asserts `len(target_metadata.tables) > 0` in CI
  - Pitfall #13 (seeded admin posture) — admin user lives in DB; `org_id` everywhere; startup refuses dev secrets in prod
  - Pitfall #21 (`.env` hygiene continued) — pydantic-settings reads from `.env`; refuses to start with missing required vars

### Phase 4: ChatKit Integration
**Goal**: The backend mounts ChatKit's `ChatKitServer` natively (no wrappers) at `POST /api/chatkit`, with `PgChatKitStore` as the single write path for thread/item state. Session minting binds to a server-side identity captured from the user-FE name screen, and attachments are validated by size + MIME sniff + type allowlist. This phase locks in the ChatKit-as-transport, Postgres-as-source-of-truth contract.
**Depends on**: Phase 3
**Requirements**: CHAT-01, CHAT-02, CHAT-03, CHAT-04, CHAT-05, CHAT-06
**Success Criteria** (what must be TRUE):
  1. `POST /api/chatkit` is the single endpoint serving the ChatKit protocol — no other code path writes to ChatKit thread/item tables
  2. `POST /api/chatkit/session` mints a `client_secret` server-side, requires server-side identity (the user's submitted name bound to a session cookie or signed token), and `POST /api/chatkit/refresh` handles near-expiry rotation
  3. Attachment uploads are rejected (413/415) when oversize, when claimed MIME doesn't match sniffed bytes, or when the type isn't in the OpenAI-supported allowlist (`image/png`, `image/jpeg`, `image/webp`, `application/pdf`)
  4. Backend startup fails loudly if `CHATKIT_DOMAIN_KEY` is missing or equals `domain_pk_local_dev` while `ENVIRONMENT=production`
  5. With `respond()` returning a stub echo, sending a message via the ChatKit protocol persists thread + item rows in Postgres exactly once (no parallel writes from other code paths)
**Plans:** 11/11 plans complete

*Wave 0 (test harness):*
- [x] 04-01-PLAN.md — Test harness: pyproject.toml deps (openai-chatkit, openai-agents, openai, filetype) + 5 NEW skipped-test stubs + PNG/JPEG/WEBP/PDF byte fixtures *(completed 2026-05-03; SUMMARY: 04-01-SUMMARY.md)*

*Wave 1 (foundations — parallel after 04-01):*
- [x] 04-02-PLAN.md — Settings extension: 5 new fields + 2 _DEV_DEFAULTS entries (chatkit_domain_key, user_session_secret) + 2 new prod-gate test cases (CHAT-06)
- [x] 04-03-PLAN.md — User-session auth: app/auth/user_session.py mirroring Phase 3 D-09 + 03-11 defense-in-depth (HS256 list defense + required-claims + (jwt.InvalidTokenError, ValueError) catch); Path=/api/chatkit; sliding-TTL reissue (CHAT-04)
- [x] 04-04-PLAN.md — chatkit_attachments model + Alembic migration (D-06 schema; FK to conversations.id; ADR 0001 org_id) (CHAT-05)

*Wave 2 (ChatKit subclasses — parallel after Wave 1):*
- [x] 04-05-PLAN.md — PgChatKitStore: 13 abstract Store methods + generate_thread_id override (single ID, two views per ARCHITECTURE §3.5); the ONLY thread-state write path (CHAT-02 / SC1 / SC5) *(completed 2026-05-03; SUMMARY: 04-05-SUMMARY.md)*
- [x] 04-06-PLAN.md — AttachmentStoreImpl: filetype.py 4-reject pipeline (413 oversize / 415 allowlist / 415 mime-mismatch / accept) + D-17 per-conversation auth check (CHAT-05 / SC3)
- [x] 04-07-PLAN.md — AgentKitServer subclass + echo-stub respond() running through chatkit.agents.stream_agent_response (Phase 5 swap is one-line) (CHAT-01)

*Wave 3 (API surface + infra — parallel after Wave 2):*
- [x] 04-08-PLAN.md — API routers: chatkit_session_router (public, NO cookie dep) + chatkit_protected_router (router-level Depends(get_user_session)); session endpoint returns {conversation_id} ONLY per D-19; attachment upload + content endpoints (CHAT-01, CHAT-03, CHAT-04, CHAT-05) *(completed 2026-05-03; SUMMARY: 04-08-SUMMARY.md)*
- [x] 04-09-PLAN.md — main.py wiring: CORSMiddleware (allow_credentials=True; explicit origins) + lifespan augmentation + 2 router includes; SC5 row-count smoke test with monkeypatched Runner.run_streamed (CHAT-01, CHAT-02)
- [x] 04-10-PLAN.md — Docker volume backend_attachments + .env.example [Phase 4] group (USER_SESSION_SECRET, USER_SESSION_TTL_SECONDS, FRONTEND_ORIGINS, optional MAX_ATTACHMENT_BYTES, ECHO_STUB_MODEL) (CHAT-05) *(completed 2026-05-03; SUMMARY: 04-10-SUMMARY.md)*

*Wave 4 (spec reconciliation per CONTEXT.md `<post_research_reconciliation>` D-19 LOCKED):*
- [x] 04-11-PLAN.md — REQUIREMENTS.md CHAT-03/04 wording reconciliation (drops `client_secret` + `getClientSecret` references; aligns to self-hosted) + ARCHITECTURE.md §3.8 amendment paragraph (CHAT-03, CHAT-04)

*Cross-cutting constraints (hold across all plans):*
- PgChatKitStore is the ONLY thread-state write path (Pitfall #1)
- No wrapper classes outside the allowed list (Pitfall #2): `AgentKitServer`, `PgChatKitStore`, `AttachmentStoreImpl`, `AgentKitContext` only
- D-19 LOCKED: NO `client_secret`, NO `openai.beta.chatkit.sessions.create()`, NO `/api/chatkit/refresh` endpoint, NO `getClientSecret` callback (self-hosted ChatKit reconciliation)
- gap closure 03-11 defensive catch reused: `decode_user_session(...)` catches both `jwt.InvalidTokenError` AND `ValueError`
- `_DEV_DEFAULTS` lockstep: `.env.example` placeholders match dict values byte-for-byte (Phase 3 D-04..D-07 pattern)
- container-as-canonical-execution (Phase 1 D-08): `docker compose exec -T backend uv run …` for Alembic + tests

**Guardrails (from PITFALLS.md)**:
  - Pitfall #1 (canonical-state confusion) — `PgChatKitStore` is THE write path; code review enforces "no thread-state writes outside `Store`"
  - Pitfall #2 (no wrappers) — `ChatKitServer` subclassed directly; no `ConversationService` / `IChatKitGateway`
  - Pitfall #10 (attachment validation) — size cap, server-side MIME sniff via `filetype.py` (NOT `python-magic` — D-07 LOCKED), allowlist enforced
  - Pitfall #11 (session/domain-key auth) — session endpoint cookie-protected via D-01..D-04 (D-19 reconciliation: self-hosted ChatKit; no `client_secret`); startup refuses dev domain key in prod env
**AI hint**: yes
**Research flag** *(resolved at plan-write 2026-05-03)*: D-19 LOCKED self-hosted ChatKit, cookie-only auth — supersedes the original `getClientSecret(currentToken)` / `client_secret` research direction; the customer-support sample uses self-hosted with `useChatKit({ api: { url, domainKey } })` and no `getClientSecret` callback. See `.planning/phases/04-chatkit-integration/04-CONTEXT.md` `<post_research_reconciliation>` and `04-RESEARCH.md` §6 for the reconciliation rationale.

### Phase 5: Multi-Agent AI Core + Persist Observability
**Goal**: A triage agent and three specialised subagents (Order Lookup, Catalog/Product Q&A, Returns/Cancel) run via the OpenAI Agents SDK natively, with handoffs, per-conversation Session memory, and a `max_turns` cap. A single `PersistRunHooks` class is the only seam writing observability data — it persists normalised `Turn` and `ToolCall` rows, emits Prometheus metrics, and publishes events to an in-process `ConversationBus` — and the agent graph is rebuilt per request from live `agent_configs` rows so admin edits take effect immediately.
**Depends on**: Phase 2 (CRM tools), Phase 4 (ChatKit transport)
**Requirements**: AI-01, AI-02, AI-03, AI-04, AI-05, AI-06, AI-07, AI-08, AI-09, AI-10, OBS-01, OBS-02, OBS-03, OBS-04, OBS-05
**Success Criteria** (what must be TRUE):
  1. Sending a chat message routes through the triage agent and (for an order question) results in a one-way handoff to the Order Lookup subagent, which calls the CRM via `httpx.AsyncClient` and returns a real answer; no specialist hands back to triage in v1
  2. Every AI turn writes a `Turn` row (conversation_id, agent name, model, started_at, completed_at, latency, prompt/completion/reasoning tokens, output text) and every tool invocation writes a `ToolCall` row (parent turn_id, tool name, args JSON, result JSON, started_at, completed_at, latency, error if any) — `PersistRunHooks` is the only code path that creates these rows
  3. Editing an `agent_config` row (model or instructions) and sending the next user message uses the new configuration without a backend restart (verified by changing the triage model and observing the change in the persisted `Turn.model` column)
  4. Available models for `agent_config.model` are loaded dynamically from OpenAI's `/v1/models` at backend startup with caching; saving an unknown model ID is rejected server-side with a clear error
  5. `make test-tool-schemas` passes — every `function_tool` input model uses concrete typed fields with `extra='forbid'` and the generated JSON schema contains no banned constructs (`additionalProperties: true`, anonymous `dict`, bare arrays, `Optional[Union[A,B,C]]`)
  6. Each subagent's instructions include the anti-hallucination soft guardrail ("if unsure, say so; don't invent facts"); `max_turns` is capped (e.g. 8) and a `handoff_input_filter` trims context across handoff boundaries
**Plans:** 8 plans
- [x] 05-01-PLAN.md — Wave 0 foundation: deps, fixtures, schemas, test stubs (AI-01..05 setup)
- [x] 05-02-PLAN.md — Tool schemas: 9 `function_tool` input models with `extra='forbid'` + strict-mode JSON schema gate
- [x] 05-03-PLAN.md — Persist run hooks: `PersistRunHooks` writing `Turn` + `ToolCall` rows, emitting Prometheus metrics, publishing `ConversationEvent` to in-process `ConversationBus`
- [x] 05-04-PLAN.md — Multi-agent factory: triage + 3 subagents (Order Lookup, Catalog, Returns) with one-way handoff topology + `max_turns` cap + `handoff_input_filter`
- [x] 05-05-PLAN.md — Dynamic models: OpenAI `/v1/models` startup load + GPT-5 family filter + offline-first fallback + `app.state.available_models`
- [x] 05-06-PLAN.md — Agent configs seed: 4 rows (`triage|order|catalog|returns`) via `make seed-agents`; idempotent upsert by `key`
- [x] 05-07-PLAN.md — Tool schema validation: `make test-tool-schemas` enforces strict-mode in CI
- [x] 05-08-PLAN.md — ChatKit server swap: respond() wired to multi-agent triage via 2-line swap; `AgentFactory` rebuilds graph per request from live `agent_configs`
**Guardrails (from PITFALLS.md)**:
  - Pitfall #2 (no wrappers) — `Agent`, `Runner`, `function_tool` mounted directly; no `MyAgent` class
  - Pitfall #4 (hardcoded models) — `/v1/models` dynamic load + cached; server-side validation on save; `reasoning_tokens` captured per turn
  - Pitfall #5 (Pydantic strict-schema) — concrete typed fields + `extra='forbid'`; `make test-tool-schemas` enforces in CI
  - Pitfall #6 (no `Runner.run_sync`) — Phase 1's lint rule catches regressions; all CRM tools are `async def` with `httpx.AsyncClient`
  - Pitfall #7 (unbounded context) — `max_turns` cap, `handoff_input_filter`, per-turn token metrics surfaced
  - Pitfall #10 (attachment least-privilege) — Order Lookup is read-only (no `cancel_order` tool); only Returns/Cancel has mutating tools
  - Pitfall #12 (handoff loops) — one-way `Triage → {Order Lookup, Catalog, Returns}` topology; specific `handoff_description` per subagent; handoffs logged
**AI hint**: yes
**Research flag**: Agents SDK hook semantics for cancellation, errors mid-tool, and handoff token attribution — SDK 0.15 was released the day of research; cookbook-level investigation may be needed for hook edge cases

### Phase 6: Admin REST + WebSocket Live Stream
**Goal**: The admin frontend has a complete backend contract — REST endpoints for conversations (list with filters, detail with full turn metadata), agent configuration (list + edit), and aggregate dashboard stats, plus a single sanctioned WebSocket endpoint that streams a snapshot of conversation state followed by live turn/tool-call events. Both REST and WS read from the persistence layer Phase 5 populates and use the `ConversationBus` it publishes to.
**Depends on**: Phase 5
**Requirements**: REST-01, REST-02, REST-03, REST-04, REST-05, REST-06, WS-01, WS-02, WS-03, WS-04, AUTH-05 (server-side WS protocol), AUTH-06 (server-side logout endpoint stub)
**Success Criteria** (what must be TRUE):
  1. `GET /api/admin/conversations` with filters (date range, status, has-tool-calls, agent, user-name search) returns paginated, Pydantic-shaped results; `GET /api/admin/conversations/{id}` returns the full conversation including turns, tool calls, timings, token usage, and conversation metadata
  2. `GET /api/admin/agents` returns the agent list and `PATCH /api/admin/agents/{id}` accepts model + prompt edits, validates the model against the dynamically-loaded list, and returns the updated agent
  3. `GET /api/admin/stats/overview` returns aggregated dashboard data (volume, p50/p95 turn latency, tool-call latency, tool-usage breakdown, durations + average messages per conversation) for a configurable time range and granularity
  4. `WS /api/admin/ws/conversations/{id}` authenticates via the `Sec-WebSocket-Protocol: Bearer.<jwt>` subprotocol, sends a snapshot frame on connect, then streams live turn/tool-call/completion events fan-out from `ConversationBus` — and is the only WS endpoint in v1
  5. Running the backend with `--workers 2` and opening two admin clients still results in both clients seeing every event for a watched conversation (i.e. either single-worker is pinned with a documented comment or the bus has a swappable Redis pub/sub interface verified by test)
**Plans:** 6 plans
- [x] 06-01-PLAN.md — Wave 0: dependency setup (httpx-ws + freezegun) + 6 conftest fixtures + 7 test stubs + 25 Pydantic schemas appended to schemas.py (3 commits 119c837/a877ea7/b5dedd2; 28 BaseModel total in schemas.py per plan code block; full suite 194 passed + 8 skipped)
- [x] 06-02-PLAN.md — ConversationBusProtocol + D-39 doc-comment + 2 unit tests (SC #5 OR-clause swap-ready surface)
- [x] 06-03-PLAN.md — Conversations list + detail (REST-01/02 / D-26..D-30, D-40) + ConversationRepo + alembic indexes migration (D-51 ship)
- [x] 06-04-PLAN.md — Agents list + get + PATCH + sibling /models endpoint (REST-03/04 / D-41..D-44) + extended AgentRepo
- [x] 06-05-PLAN.md — Stats overview single endpoint (REST-05 / D-31..D-34, D-54..D-55) + StatsRepo with percentile_cont
- [x] 06-06-PLAN.md — WS auth helper + WS endpoint (WS-01..WS-04, AUTH-05) + 401-inheritance test (REST-06)
**Guardrails (from PITFALLS.md)**:
  - Pitfall #3 (multi-worker WS pub/sub) — `--workers 1` pinned with comment OR `ConversationBus` interface tested with multi-worker via Redis swap; codified in compose
  - Pitfall #8 (WS session lifecycle) — sessions acquired-and-released per WS message processed, never held for connection lifetime
  - Pitfall #15 (TanStack/WS double-source) — server includes sequence numbers / timestamps in WS messages so the FE can resync on reconnect (consumed by Phase 7)
  - WS-04 scope discipline — the only WS endpoint in v1; conversations list refreshes via poll, not WS

### Phase 7: Frontends — User Chat + Admin Panel
**Goal**: Both frontends are buildable, functional, and visually polished. The user chat is forked from OpenAI's `customer-support` ChatKit sample with a single pre-chat name screen added; the admin panel is forked from TailAdmin (free MIT) and implements Login → Dashboard → Conversations List → Conversation Detail → Agents pages, all responsive across `sm`/`md`/`lg`. The two frontends are independent of each other and can be implemented in parallel.
**Depends on**: Phase 4 (user FE depends on `/api/chatkit/session`), Phase 6 (admin FE depends on REST + WS)
**Requirements**: UFE-01, UFE-02, UFE-03, UFE-04, UFE-05, UFE-06, UFE-07, AFE-01, AFE-02, AFE-03, AFE-04, AFE-05, AFE-06, DASH-01, DASH-02, DASH-03, DASH-04, DASH-05, DASH-06, CONV-01, CONV-02, CONV-03, CONV-04, CONV-05, CONV-06, CONV-07, CONV-08, CONV-09, CONV-10, AGNT-01, AGNT-02, AGNT-03, AGNT-04, AGNT-05
**Success Criteria** (what must be TRUE):
  1. A first-time user lands on the pre-chat name screen, submits a name, and the chat panel mounts with ChatKit defaults (streaming, retry, regenerate, attachment previews, copy, timestamps); the chat session survives token rotation, image and document uploads work end-to-end, and an inline "Connecting you with Returns specialist…" indicator appears when the AI hands off
  2. An admin can log in, sees the dashboard with a row of KPI tiles (total conversations, total messages, avg messages/conversation, avg duration, p50/p95 turn latency) plus volume / latency / tool-usage / duration charts driven by a time-range picker (1d/7d/30d/custom) and granularity toggle (hour/day) — every chart handles empty/loading/error states gracefully
  3. The Conversations list renders a paginated, filterable table (date range, status, agent, has-tool-calls, user-name search); active filters show as removable chips with URL-encoded state; clicking a row opens the two-card detail layout (chat history left with expandable per-AI-turn metadata showing tool calls + timings + token usage, conversation info right) and the "Live" toggle subscribes to the WS endpoint with auto-scroll-when-at-bottom + jump-to-latest UX
  4. The Agents page lists configurable agents and the edit form accepts model (dropdown of models loaded from the backend) + prompt instructions; saving via PATCH validates the model and returns to the list, and the edit takes effect on the next user message without restart
  5. Both frontends are responsive across `sm`/`md`/`lg` breakpoints (sidebar collapses to a hamburger on mobile, tables become card lists or scroll cleanly), support dark mode, use a cohesive accent colour with hover transitions, and the user FE's theme is consistent with the admin panel's
**Plans:** 17 plans
- [x] 07-01-PLAN.md — User FE deps + Vitest harness + lib/config + lib/uploads + BrandMark
- [x] 07-02-PLAN.md — Pre-chat name screen + useChatSession hook (UFE-02)
- [x] 07-03-PLAN.md — App shell + Home + ChatKitPanel + ThemeToggle + useColorScheme (UFE-01/03/04/07)
- [x] 07-04-PLAN.md — ChatKit error fallback + attachment allowlist test extension (UFE-06/07)
- [x] 07-05-PLAN.md — User FE wave-end smoke + manual UAT checkpoint (D-04 hard checkpoint)
- [x] 07-06-PLAN.md — Admin FE deps + Vitest + apiClient/queryClient/jwt + TailAdmin contexts + types/api.ts + FRONTEND_ORIGINS 5174 (AFE-01)
- [x] 07-07a-PLAN.md — Admin FE layout shell: AppLayout/Header/Sidebar/Backdrop/ScrollToTop + 5 placeholder pages (AFE-03/04/05)
- [x] 07-07b-PLAN.md — Admin FE auth shell: main.tsx (DEV-gated devtools) + ProtectedRoute + SignInForm + App.tsx route table (AFE-02/06)
- [x] 07-08-PLAN.md — Backend extension: kpi_sparklines on /stats/overview (D-24 reconciliation option a; precedes 07-09)
- [x] 07-09-PLAN.md — Dashboard: 6 KPI tiles + 4 Recharts charts + range/granularity dropdown + shared Skeleton/Empty/Error triplet (DASH-01..06)
- [x] 07-10-PLAN.md — Conversations List: TanStack Table + 5 filters + chips + URL state + table-to-cards swap (CONV-01..04)
- [x] 07-11-PLAN.md — Conversation Detail: two-card layout + right-pane swap + ToolCallCard + agent-name pill (CONV-05..08)
- [x] 07-12-PLAN.md — useConversationStream hook (Pitfall #15 mitigation) + LiveToggle + JumpToLatestPill + IntersectionObserver (CONV-09/10)
- [x] 07-13-PLAN.md — Agents List + Edit page (CodeMirror + dropdown + dirty guard + nav-away confirm + 422 mapping + toast) (AGNT-01..05)
- [x] 07-14-PLAN.md — Cross-cutting polish: hover-only state wrap + global jsdom shims + dark-mode token sweep
- [x] 07-15-PLAN.md — Admin FE wave-end smoke + manual UAT checkpoint (full route walk + AGNT-05 no-restart end-to-end)
- [x] 07-16-PLAN.md — Cross-cutting cleanup: REQUIREMENTS.md UFE-05 supersedence + 07-VALIDATION.md task IDs + Makefile test-frontends aggregate
**Guardrails (from PITFALLS.md)**:
  - Pitfall #15 (TanStack Query + WS double-source) — WS handler does `queryClient.setQueryData`, never local state; sequence-number resync on reconnect
  - Pitfall #23 (mobile responsiveness) — explicit per-screen breakpoint pass; tested on real device or device emulator; hover-only states wrapped in `@media (hover: hover)`
  - Pitfall #24 (Tailwind v4 vs library v3 mix) — major version pinned per FE; admin uses TailAdmin's pinned Tailwind major; documented in README
  - Pitfall #25 (TailAdmin license) — only the free MIT template; no Pro components copied
  - Pitfall #11 (session/domain-key) — user FE uses `domain_pk_local_dev` only in dev; production swap documented
  - Pitfall #4 (hardcoded models) — admin agent dropdown loads models from backend, not hardcoded
**UI hint**: yes
**AI hint**: yes
**Research flag**: WS reconnection UX, snapshot-replay merge with live events, sequence-number protocol for resync — pitfall #15 deserves a focused planning pass at the start of admin FE work

### Phase 7.1: Phase 7 Gap Closure (INSERTED)
**Goal**: Lock in the 6 hot-fixes applied during Phase 7 manual UAT with regression coverage and proper source-level fixes for two latent bugs (`frontend_origins` CSV parsing, `PersistRunHooks` ContextVar token cross-Context). Every hot-fix becomes one of: a permanent code change (already committed) + a test that would have caught the issue, or a documented configuration step in the per-service README. Outcome: a future agent touching `index.html`, `apiClient.ts`, `hooks.py`, or the ChatKit message-shape decoders cannot silently regress what UAT exposed.
**Depends on**: Phase 7
**Requirements**: (no new requirements; closes UAT gaps recorded in `07-HUMAN-UAT.md` and findings from `07-REVIEW.md`)
**Success Criteria** (what must be TRUE):
  1. Vitest assertion exists that `services/user-frontend/index.html` contains the ChatKit web-component CDN script — would catch a future plan stripping it
  2. Vitest assertion exists that `extractItemText` correctly parses both `{text: "..."}` (legacy) and `{content: [{type: "input_text", text: "..."}]}` (real ChatKit) shapes
  3. Backend integration test drives a full `Runner.run_streamed` lifecycle and asserts `PersistRunHooks` completes without `ValueError` (catches the cross-Context Token issue at the Phase 5 source)
  4. Backend integration test asserts that for a real conversation with both user and assistant messages, `/api/admin/conversations/{id}` returns items with `role="user"` and `role="assistant"` correctly derived from `data.type`
  5. `frontend_origins` settings field accepts both CSV (`a,b,c`) and JSON (`["a","b","c"]`) formats — annotated with `Annotated[list[str], NoDecode]` so the existing CSV-parse `field_validator` actually runs
  6. `PersistRunHooks.on_agent_end` and `on_agent_end` error path use `turn_id_var.set(None)` instead of `Token.reset()` (cross-Context-safe)
  7. `services/{user,admin}-frontend/.env.example` files exist documenting required vars; both per-service READMEs explain the dev-vs-prod env story
  8. Phase 7 ROADMAP body checkbox + Progress table accurately reflect 17/17 complete (closes the cosmetic `phase.complete` SDK gap)
**Plans:** 7 plans
- [x] 07.1-01-PLAN.md — Settings frontend_origins NoDecode annotation (Gap 2 source fix; SC-5)
- [x] 07.1-02-PLAN.md — User-FE Vitest assertion for ChatKit CDN script (Gap 4; SC-1)
- [x] 07.1-03-PLAN.md — Admin-FE Vitest unit tests for extractItemText (Gap 6 frontend; SC-2)
- [x] 07.1-04-PLAN.md — PersistRunHooks turn_id_var.set(None) + Runner.run_streamed lifecycle integration test (Gap 5 source fix; SC-3 + SC-6)
- [x] 07.1-05-PLAN.md — Extract _derive_role to chatkit/decode.py + admin Detail integration test (Gap 6 backend; SC-4)
- [x] 07.1-06-PLAN.md — Per-FE .env.example files + README Environment sections (Gaps 1 + 3 docs; SC-7)
- [x] 07.1-07-PLAN.md — ROADMAP completion verification + Phase 7.1 finalization (cosmetic SC-8)
**Guardrails (carried forward)**:
  - Pitfall #15 (TanStack/WS double-source) — applies to any test that mocks ChatKit; mocks must match real payload shape
  - Pitfall #25 (TailAdmin licensing) — gap-closure cannot lift any new TailAdmin Pro components
  - Plan-spec drift (NEW pitfall surfaced in Phase 7) — every test that touches a third-party payload (ChatKit, Agents SDK, OpenAI) must use a real fixture, not a hand-sketched shape

### Phase 7.2: Admin Panel Polish + Backend Bug Fixes (INSERTED)
**Goal**: Surface every backlog item from the post-Phase-7-1 manual UAT pass and resolve them at the source. Two arms running concurrently: an admin-FE sweep (chrome, layout, formatting helpers, feature removals, dark-mode rebuild, library swap) and a backend bug-fix wave (broken agent edit endpoint, broken WebSocket live updates, broken conversation duration KPIs, frozen "active" status, Turn-detail ValueError on a specific conversation). Outcome: the admin panel feels intentional and demo-ready instead of "GSD-shipped-it"; conversations show duration, status correctly transitions to "ended" after idle, agent Edit page works end-to-end, live updates actually update, and the right-pane Turn detail animates in instead of flickering.

This phase is NOT about introducing new features — it is about removing friction the user actually saw during demo testing. Many items REMOVE functionality (custom range selector, has-tool-calls filter, prev-period KPI comparison, sparklines, Live toggle in Detail header, page `<h1>`s) because the user judged them unnecessary or broken. The planner MUST resist the urge to "improve while here" — every item below maps to a backlog entry the user gave verbatim.

**Depends on**: Phase 7, Phase 7.1
**Requirements**: (no new REQ IDs — this is gap-closure for Phase 7's UAT findings; success is measured against the per-item acceptance criteria below)
**Success Criteria** (what must be TRUE):

  ### Admin chrome & layout (8 items, mostly small CSS)
  1. Main content area uses tighter padding (drop one Tailwind step from current spacing — e.g. `p-6` → `p-4` at the layout shell, with per-page overrides only when needed)
  2. The page-level `<h1>` heading is REMOVED from every admin page (Dashboard, Conversations List, Conversation Detail, Agents List, Agents Edit) — page identity comes from sidebar selection + breadcrumb, not from a 32px title that consumes vertical space; preserve `<h2>`/section headings that scope content within the page
  3. The "weird UUID" currently displayed in the admin header is removed (likely the JWT `sub` or session id leaked into a header chip — find the source, delete it; do NOT replace with another identifier — the admin email is enough)
  4. The Logout button is moved out of the top-right header chip and into the bottom of the `AppSidebar` (small button or menu item, separated visually from the nav rows)
  5. Sidebar nav rows do NOT shift right by 2-4px when selected — currently a `border-l-2` is added on selection, expanding the row width; fix with a transparent baseline border (`border-l-2 border-transparent` on every row, swap to `border-blue-500` on active) so width is reserved
  6. **Dark mode is rebuilt to actually work everywhere.** Phase 7-14 was supposed to deliver this and the verifier audit-passed at the artifact level, but real UAT shows it is broken on the Dashboard chart panels (white background under dark theme), KPI tiles (background goes dark but card edges remain light), some text surfaces (dark text on dark background after toggle), and Conversations table (header stays light). The acceptance bar for THIS plan is "open every page, toggle dark mode, every visible surface honors it — backgrounds, borders, text, chart axis, chart bars, dropdowns, modals." Tested on a real device or DevTools dark mode emulation, NOT just by a Vitest assertion. **This is the same plan-spec-drift pattern Phase 7.1 closed for ChatKit message shape — automated tests cannot replace a manual sweep here.**
  7. Tool names in the `ToolUsageChart` no longer overflow the left edge of the chart bars; reserve enough `YAxis.width` (or use `tickFormatter` to truncate with ellipsis at a sensible cap, e.g. 18 chars + tooltip with full name)
  8. KPI card grid: rearrange from 4-in-row-1 + 2-in-row-2 to 3-in-row-1 + 3-in-row-2 (so the row layout is balanced)
  9. Right-pane swap (Conversation Detail "Turn detail" reveal when clicking an AI bubble) animates in (slide-in from right or fade+translate via `framer-motion` or CSS keyframes) so the change is visible — currently the texts swap instantly and the layout is similar enough to the conversation overview that users miss the transition

  ### Admin feature removals (4 items)
  10. KPI sparklines AND prev-period comparison percentages are REMOVED from the dashboard tiles. Tiles show only the current-period value + label. **Backend `kpi_sparklines` extension stays in place** (so we don't break `StatsOverviewResponse` or its tests) but the admin-FE no longer renders or queries that field; sparkline component code is deleted from the FE.
  11. Custom date range selector in Dashboard range dropdown is REMOVED entirely. Only the preset ranges (1d / 7d / 30d) remain. Backend stat endpoints continue to accept arbitrary `from`/`to` (no contract change), but the admin-FE no longer offers the custom-range UX (currently errors). The granularity toggle (hour/day) stays.
  12. The "Has tool calls" filter chip is REMOVED from the Conversations List filter bar — backend repo continues to support `has_tool_calls=true|false` query params (no contract break, no migration) but the FE no longer surfaces or sets that filter. URL state for that key is no longer read.
  13. Conversation Detail header bar (the row with the "Live" toggle on the right) is REMOVED. Live updates are always-on; there is no toggle to disable them. The static-snapshot mode and the `useConversationStream` hook stay (the WS still drives the chat history), but no UI affordance allows the user to disable the stream.

  ### Admin display logic (3 items, central helpers)
  14. ALL date / time displays use a normalized `formatDateTime(iso: string)` helper that produces `HH:MM DD/MM/YYYY` — never the raw ISO `2026-05-05T11:00:00Z`. Audit every component that renders a timestamp (Conversations List `created_at` / `last_activity_at`, Conversation Detail `created_at` / `started_at` / `completed_at`, Turn Detail timing fields, Agents List `updated_at`, KPI cards if any show "as of"). The helper lives in `services/admin-frontend/src/lib/format.ts` (new) and has its own Vitest tests.
  15. Tool-call and turn duration values are formatted via `formatDuration(ms: number)`: under 1000 ms → `"<n> ms"` (e.g. `"845 ms"`), at or above 1000 ms → `"<n.nn> s"` (two decimals, e.g. `1366` → `"1.37 s"`). Mandatory single space between number and unit. Used by `ToolCallCard` and `TurnDetailCard`. Has Vitest tests covering boundary (999 / 1000 / 1366), zero, and very small (1 ms).
  16. Empty handoff bubbles in the chat history are NO LONGER rendered. Currently, when triage hands off to a subagent, an empty assistant turn bubble appears in the left chat history card. Replacement behavior: only render assistant turns that have non-empty `content`; when a turn was a pure handoff (empty content with `agent_name` change vs. previous assistant turn), DO NOT render a bubble — instead, the NEXT assistant turn's `AgentNamePill` shows a multi-step authoring chain like `"TriageAgent → OrderLookupAgent"` (arrow `→`, NOT `->`). The chain display is only added when the previous assistant turn was a pure handoff (no content + different agent_name) — single-agent turns keep the simple pill. Backend may need to expose handoff metadata in `TurnDetail` so the FE can deterministically detect this without inferring from emptiness alone.

  ### Admin library swap (1 item)
  17. The bespoke `DateRangePicker` in the Conversations List is REPLACED with a library component. **Recommended**: `react-day-picker` (lightweight, headless, Tailwind-stylable). Decision is part of `discuss-phase 7.2`, but the discuss must produce a single locked choice — no bake-off in the plans. The replacement keeps the same external contract (URL state `?from=...&to=...`, ISO date strings) so 07-10 tests that target URL state continue to pass.

  ### Backend bugs (5 items, demo-blocking)
  18. **Agent Edit page now opens.** Currently `GET /api/admin/agents/{key}` (where key is e.g. `order` or `triage`) returns 405 Method Not Allowed. Likely cause: route ordering in FastAPI — `/agents/models` (a literal segment used by the model dropdown) shadows `/agents/{key}` and FastAPI's matcher resolves `/agents/order` to `/agents/models`'s allowed methods. Verify by inspecting `services/backend/app/api/admin/agents.py` route registration order; fix by reordering routes (literal segments registered BEFORE `{key}` wildcards) OR by renaming `/agents/models` to a non-conflicting path (e.g. `/agents/_models` or moving it under `/admin/models`). Verify the entire Agents tab end-to-end works: list → click Edit → form populates → change model → change prompt → save → toast → list refreshes.
  19. **WebSocket live updates work end-to-end for BOTH AI turns AND user messages.** **Plan 07.2-06 closed the AI side**: Vite proxy `ws: true` (was the smoking gun for transport), layered diagnostic test for `PersistRunHooks` publish, integration test that drives `Runner.run_streamed` and asserts the admin WS subscriber receives `TurnStarted` + `TurnCompleted`. Verified via backend logs (`[accepted]` + `connection open`) and `bus_events_dropped_total` metric (only one drop, for the very first turn before admin subscribed). **What plan 06 did NOT solve, surfaced during 2026-05-06 manual UAT**: user messages flow through `PgChatKitStore` (Phase 4 persistence path) and never hit the bus. The user's own bubble never appears live in admin Conversation Detail; only AI turns do. Three concrete fixes needed in a follow-on plan (07.2-14): (a) add a new `UserMessageAdded` event type to `app/pubsub/events.py` (Pydantic discriminated union, carrying `chatkit_item_id`, `created_at`, and the raw `data` payload — segment-array shape per Phase 7.1's ChatKit-decode work); (b) wire bus publish on the user-message write path — preferred location is the chatkit endpoint AFTER `server.process()` returns, scanning newly-written `chatkit_items` rows with `type='user_message'` and emitting one event per item (avoids monkey-patching the Store); alternative is a Store hook if cleaner; (c) extend `useConversationStream.ts` `mergeFrame()` with a `case "user_message_added"` branch that appends to `cached.chatkit_items` (today the function only mutates `cached.turns`). Backend integration test drives a real `POST /api/chatkit` user message and asserts the admin WS subscriber receives `user_message_added` with the expected `data.content[].text`. Frontend Vitest extends `mergeFrame` test to cover the new branch using the real ChatKit user_message segment-array payload (Phase 7.1 plan-spec drift guard).
  20. **Conversation duration is computed and displayed.** Currently the `avg_duration_ms` KPI tile and the per-conversation duration column show null / "—" despite multiple completed conversations. Likely cause: `Conversation.ended_at` is never written, so `(ended_at - created_at)` is null. Driven by item 21 below — fix #21 first, then verify #20 surfaces real numbers.
  21. **Conversation status logic is correct.** Currently every conversation shows status `active` regardless of when the last turn arrived; nothing transitions a conversation to `ended`. Implement an idle-based transition: a conversation becomes `ended` (i.e. `ended_at` is set to the timestamp of the last turn) when no new turn has arrived for N minutes. **The exact N is a discuss-phase decision** (suggested default: 30 minutes); also lock whether the transition happens lazily (computed on read in `_derive_status`) or eagerly (a periodic backend task). **Recommended: lazy** — `_derive_status` checks `last_activity_at` against `now() - threshold` and writes `ended_at` on the next admin read. Avoids needing a scheduler in v1. Backend tests cover the boundary cases.
  22. **Turn-detail ValueError on conversation `3ce7d3c3-f359-483c-96fa-cd341d9fb402` is fixed.** User reported clicking message inspect in turn details produces "Turn failed: ValueError" for this specific conversation. **This item requires `/gsd-debug` first to root-cause** — could be a pydantic validation error on a Turn row with unexpected null fields, a JSON shape mismatch in `tool_calls`, a missing handoff metadata field, or a downstream effect of the user-id rework in 7.3 if 7.3 lands first. The debug session produces a `BUG-BRIEF.md`; the resulting fix is folded into 7.2 as a plan if small (1-2 lines), or carved into its own plan if larger.

**Plans:** 14 plans across 7 waves
- [x] 07.2-01-PLAN.md — /gsd-debug for item 22 ValueError on conversation 3ce7d3c3 (Wave 0; produces BUG-BRIEF.md)
- [x] 07.2-02-PLAN.md — Wave-0 foundation: install framer-motion, create lib/format.ts + tests, create docs/dark-mode-walkthrough.md skeleton (items 14, 15, 9, 6 prerequisites)
- [x] 07.2-03-PLAN.md — Wave-0 test scaffolds: AppHeader/AppSidebar/ToolUsageChart/Home/DateRangePicker test stubs (items 3, 4, 5, 7, 8, 10, 11, 17 prerequisites)
- [x] 07.2-04-PLAN.md — Item 18: GET /api/admin/agents/{key} handler + 3 tests (Wave 1)
- [x] 07.2-05-PLAN.md — Items 20, 21: idle-threshold lazy ended_at write + duration KPI verification (Wave 1; D-01 + D-02)
- [x] 07.2-06-PLAN.md — Item 19: Vite proxy ws:true fix + layered diagnostic + integration test (Wave 1)
- [x] 07.2-07-PLAN.md — Items 1, 2, 3, 4, 5: admin chrome polish — padding, h1 removal, header email decode, logout move, sidebar border (Wave 2)
- [x] 07.2-08-PLAN.md — Items 7, 8: ToolUsageChart YAxis truncation + KPI grid 3+3 (Wave 2)
- [x] 07.2-09-PLAN.md — Items 10, 11, 12, 13: feature removals — sparklines, custom range, has-tool-calls chip, Detail header bar (Wave 2)
- [x] 07.2-10-PLAN.md — Items 14, 15, 16: format helpers adoption + handoff bubble rework with chain inference (Wave 3)
- [x] 07.2-11-PLAN.md — Item 9: framer-motion right-pane swap animation (Wave 4; D-03 + D-04)
- [x] 07.2-12-PLAN.md — Item 17: DateRangePicker polish rewrite — numberOfMonths={2}, formatDateTime label, project palette (Wave 4)
- [x] 07.2-13-PLAN.md — Item 6: dark-mode rebuild + manual sweep with reviewer signoff (Wave 5)
- [x] 07.2-14-PLAN.md — Item 19 follow-on: publish user_message_added events from chatkit endpoint + extend mergeFrame to append chatkit_items + backend integration test driving real POST /api/chatkit + frontend Vitest for the new branch (Wave 1; depends on 07.2-06 having shipped — it has)

**Guardrails (NEW + carried forward)**:
  - Plan-spec drift (carried from 7.1) — every test that touches real backend output (Turn detail JSON, WS events, status transitions) must use real fixtures
  - **Manual-sweep gate (NEW)** — dark mode item (#6) cannot be marked complete on a Vitest pass alone; the plan MUST require a recorded "every page, every state" walkthrough as part of acceptance
  - **Resist scope creep (NEW)** — every item in this phase came verbatim from the user's backlog; the planner MUST NOT add "while we're here" improvements (e.g. don't refactor `MessageBubble` beyond what item 16 requires; don't restyle the admin sidebar beyond items 4-5)
  - **Removals are removals (NEW)** — items 10-13 delete features. Don't hide-with-feature-flag, don't keep dead code paths "for v2." The git history is the only archive needed.

### Phase 7.3: User Identity Architecture + Search-Products Spec Change (INSERTED)
**Goal**: Resolve a real architectural shortcut from Phases 4-5: the AI agents currently see and pass user identity around as a tool argument. Going forward, identity is minted at the application boundary (when the user submits their name on the pre-chat screen) and threaded through the request context — agents and tools never see it as an explicit argument. The user's `name` becomes a stable `customer_id` (created or looked up in the CRM on first sight), persisted on the `Conversation` row, and carried into every CRM tool call automatically via `RequestContext`. Agent prompts are rewritten to make the binding contract explicit ("you are talking on behalf of the user; do NOT ask for or pass their identity — call tools directly"). Separately, the `search_products` CRM endpoint loses its `q` text-search parameter so the AI either fetches the full catalog or filters by structured criteria — text-similarity search is out of scope.

These two changes are bundled because they share the same surface: `function_tool` definitions (signatures change), agent prompts (wording change), and the CRM API contract (route signatures). Splitting them would force two separate prompt-rewrite cycles for negligible gain.

**Depends on**: Phase 7, Phase 7.1, Phase 7.2 (sequenced after 7.2 because 7.2's #22 debug session may surface related issues; also 7.2 fixes the agent Edit endpoint which is the canonical way to inspect / verify agent prompts after this phase rewrites them)
**Requirements**: (no new REQ IDs — this is a spec evolution affecting Phase 5 agents and Phase 2 CRM contracts; success is measured against the criteria below)
**Success Criteria** (what must be TRUE):

  ### User identity architecture (item 21 from backlog)
  1. **A `customer_id` is minted (or looked up) when the user submits their name on the pre-chat screen.** The pre-chat session POST (`POST /api/chatkit/session`) takes `{user_name: string}` as today, but the backend now performs a lookup-or-create against the CRM customers table by name (case-insensitive, trimmed). If a customer with that name exists, reuse its id. If not, create a new customer row in the CRM with that name and a stable id. The id is persisted on the `Conversation` row (new `customer_id: UUID` column on `conversations`, indexed). Subsequent visits with the same name resolve to the same id (so the demo can show "returning user with order history").
  2. **`AgentKitContext` (the request-scoped dataclass) carries the `customer_id`.** Every CRM `function_tool` reads `ctx.customer_id` to scope its lookup. Agents do not see it. Agents are not given any way to override it.
  3. **Every CRM `function_tool` signature is updated to remove `customer_id` / `user_id` / `user_name` as a tool input.** Inspect every tool wrapper under `services/backend/app/agents/crm_tools/` (or wherever they live). The Pydantic input model loses any field that asks the AI to pass identity. The implementation reads the id from `ctx`. Examples of tools that must change: `list_orders_for_customer`, `get_order_status`, `open_return`, `cancel_order`, anything that today takes a customer-identifying field. **The 405-related work in 7.2 #18 may have surfaced these tool definitions; confirm during plan-phase.**
  4. **Agent prompts are rewritten to communicate the implicit-binding contract.** Every agent's system prompt (Triage, OrderLookup, Catalog, Returns, seeded by `seed-agents` Make target) says explicitly: "You are responding on behalf of the user you are chatting with. The user's identity is bound to this conversation automatically — you do NOT ask the user for their name, customer id, or order id (unless the order id is for an order the user did not place themselves). Tools that operate on the user's records do so automatically; do not pass identity arguments." The prompts also drop any historical wording that asked the AI to extract identity from the conversation. The `seed-agents` script is the source of truth and is updated.
  5. **A regression test asserts no agent prompt instructs the AI to ask for or pass identity.** A simple grep-style test (Python or Vitest) over the seeded agent_configs rows confirms phrases like "ask the customer for their id", "what is your name", "pass the customer_id" do NOT appear in the prompts. (The list of forbidden substrings is locked in discuss-phase 7.3.)
  6. **An integration test drives a real conversation end-to-end** and asserts: (a) the user submits "Alice" on the pre-chat screen, (b) backend creates a CRM customer for Alice if missing OR looks up the existing one, (c) `Conversation.customer_id` equals that customer's id, (d) the user sends "show me my orders", (e) the OrderLookup agent's tool call to `list_orders_for_customer` does NOT include any user_name / customer_id field in the JSON args, (f) the resulting tool call returns Alice's orders. Uses real Postgres (testcontainers or the dev compose).

  ### Search-products spec change (item 22 from backlog)
  7. **CRM `GET /api/products` no longer accepts a `q` query parameter.** The endpoint signature drops `q`; if a client sends `?q=...` it is ignored (or returns a 400 — locked in discuss-phase). Structured filters (`category`, `in_stock`, pagination) remain.
  8. **The `search_products` `function_tool` no longer has a `q` field** in its Pydantic input model. Its docstring / agent-facing description is rewritten to communicate the new contract: "Use this to fetch products. If you need to recommend products based on a free-text user request, fetch the full catalog and filter in your reasoning. Do not pass a search query." The Catalog agent prompt is updated correspondingly so it understands the contract change.
  9. **The full-catalog fetch is bounded.** Today the seed has 132 products. To prevent a future seed bump from overwhelming the agent context, `search_products` enforces a hard cap (e.g. 200 products per call, sorted deterministically) and returns a structured "more products available, refine filters" hint when the cap is hit. Cap is locked in discuss-phase.
  10. **A regression test asserts no agent prompt mentions a `q` / search-string parameter for products** (same shape as criterion 5).
  11. **An integration test asserts** the Catalog agent answers "what kitchen items do you have under $50" by fetching the full catalog (or a category-filtered subset) — NOT by passing a `q` param. The test verifies the tool call args have no `q` field.

  ### Persistence / migration
  12. **A new Alembic migration** adds `customer_id: UUID` to the `conversations` table (nullable initially for backfill compatibility, eventually NOT NULL once existing demo conversations are reseeded). Indexed for admin lookup. The existing demo seed is updated so seeded conversations populate `customer_id`.
  13. **Admin Conversation Detail surfaces the `customer_id`.** The `ConversationInfoCard` shows the bound user's name (already there) PLUS a small "Customer ID: <uuid prefix>" line. **(This is the only place a UUID is allowed to appear in the admin UI — item 7.2 #3 removes UUIDs from the global header, but the per-conversation customer id is functional information.)**

**Plans:** 5 plans (Wave 1: 07.3-01 → Wave 2: 07.3-02 → Wave 3: 07.3-03 → Wave 4: 07.3-04 || 07.3-05).

Plans:
- [x] 07.3-01-PLAN.md — CRM `POST /api/customers/lookup` + python-slugify dep + email-collision retry + apostrophe pre-strip + Wave 0 tests scaffold
- [x] 07.3-02-PLAN.md — Backend session lookup wiring + alembic migration (data wipe + customer_id NOT NULL + is_new_customer NOT NULL + composite index) + AgentKitContext extension + 503-on-CRM-unreach
- [x] 07.3-03-PLAN.md — function_tool signature sweep (list_my_orders rename, drop identity args) + per-tool ownership scoping (CrmClient response.customer_id check) + search_products spec change (drop q, rename *_price, 1000-cap envelope) + ReturnResponse.customer_id denorm (D-20)
- [x] 07.3-04-PLAN.md — IDENTITY_BINDING_DIRECTIVE constant (D-12 verbatim) + 4 seed.py builder rewrites + D-13 catalog rewrite + forbidden-substring regression test (D-14 12-phrase locked list) + Alice E2E integration test
- [x] 07.3-05-PLAN.md — Admin Conversation Detail Customer-ID row (8-char prefix + lucide Copy + tooltip + toast — D-17/D-21) + 'New customer' badge (D-18) + backend ConversationSummary/ListItem schema + repo projection extension

**Guardrails**:
  - **Source-of-truth for prompts** — the `seed-agents` Make target is the canonical place for prompt text. Direct edits to seeded `agent_configs` rows in the DB are a UAT convenience, not a deployment mechanism.
  - **Don't break existing tests** — Phases 1-7.1 have 446 green tests. After this phase, every existing test must still pass (some may need updates to reflect the new tool signatures, but no regression).
  - **No identity fields in tool args, ever** — the planner MUST verify every CRM tool definition; one accidental `user_name: str` field in a Pydantic input model defeats the architectural change.
  - **Deterministic seed** — the lookup-or-create logic on customer name must be deterministic under the seed (same seed run twice → same customer ids), so demo replays are stable.

### Phase 7.4: Full Agent Run-History Context Preservation (INSERTED)

**Goal**: Today only user/assistant text messages survive between `Runner.run_streamed()` invocations. Every other RunItem the Runner produces — `function_call_item`, `function_call_output_item`, `reasoning_item`, `handoff_call_item`, `handoff_output_item`, `mcp_*` items, etc. — is dropped from the input list given to the next run. Result: the AI sees its own prior text output but has NO record of the tools it called, the results it received, or any internal reasoning that informed those text replies. Verified in OpenAI API console: tool usage is absent from cross-run history. After this phase, every input list passed to `Runner.run_streamed()` in a continuing conversation must include the FULL ordered sequence of RunItems from prior runs — not just text messages. The AI's perspective should be: "I called these tools last turn, got these results, said this — now the user has replied with X." Follow-up turns become context-rich (e.g. "and what about the second product?" works because the AI still has the `search_products` result from two turns ago in its context).

**Depends on**: Phase 7.3 (identity binding + tool sweep — provides the identity-bound `function_tool` surface this phase preserves the call history of)
**Requirements**: (no new REQ IDs — this is a spec evolution within the AI-core surface; success measured against the criteria below)

**Success Criteria** (what must be TRUE):
  1. **Every RunItem the Runner produces** (tool calls, tool outputs, reasoning, handoffs, etc.) is persisted to backend storage in original order alongside text messages. Phase 5's `PersistRunHooks` already captures `Turn` + `ToolCall`; this phase extends coverage to every RunItem subtype the Agents SDK can emit.
  2. **The next run sees the full sequence.** When `Runner.run_streamed` is invoked for a continuing conversation, the input list it receives contains the full prior RunItem sequence in original order — not just user/assistant text. Verified against the OpenAI API console: subsequent runs show prior tool calls + outputs as part of the input.
  3. **Multi-turn integration test exists.** Drives a conversation: turn 1 calls a tool (e.g. `search_products`), turn 2 asks a follow-up that requires referencing turn 1's tool result. Asserts that turn 2's request body to OpenAI contains turn 1's `function_call` + `function_call_output` items in the input array. Uses the layered LLM-mocking strategy from the in-flight Phase 8 plan.
  4. **Admin observability remains complete.** Phase 5 PersistRunHooks already captures Turn + ToolCall rows. This phase verifies coverage is complete (every RunItem type lands in storage) and adds any missing item types to the admin schemas + repo projections.
  5. **Migration is non-destructive for the v1 demo seed.** Existing single-tenant demo seed re-applies cleanly. Backward-compat path documented for forks (commercial forks may have prod data — multi-step nullable backfill if introducing new NOT NULL columns; same playbook as Phase 7.3's D-15).
  6. **Phase 7.3 identity binding still holds.** Regression tests confirm `customer_id` propagation, `IDENTITY_BINDING_DIRECTIVE` prepended to every seeded agent, and the D-14 forbidden-substring tool-arg sweep still pass when the input list is now richer with tool-call history.

**Plans:** 4 plans

Plans:
- [x] 07.4-01-PLAN.md — RunItem model + Alembic migration + conftest model-import + 9-table assertion (Wave 1, criteria 1, 5)
- [x] 07.4-02-PLAN.md — RunItemRepo (bulk_insert / load_for_replay / project_for_persistence) + 5 phase74_* Prometheus metrics (Wave 2, criteria 1, 4)
- [x] 07.4-03-PLAN.md — chatkit/server.py: build_input_for_run helper, line-181 swap, post-stream bulk_insert, ContextLengthExceeded shim, new except arm, CONTEXT_OVERFLOW_CAP_MESSAGE, M2/M3/M4/M5 observations (Wave 3, criteria 1, 2, 4)
- [x] 07.4-04-PLAN.md — 5 test files: test_run_items_repo + test_chatkit_server_overflow + test_run_history_replay + test_phase_7_4_identity_regression + lockstep rename in test_chatkit_server (Wave 4, criteria 1, 2, 3, 5, 6)

**Guardrails**:
  - **Don't wrap AgentsSDK primitives.** Allowed wrappers per CLAUDE.md: `Store` impl, `function_tool` defs, `RequestContext` dataclass, `AdminAuthService`. Stick to those — no `BaseAgent`, no `IRunHistoryService`. The fork story depends on this.
  - **Backend Postgres is the source of truth for conversations.** ChatKit hosted state is transport. Any new run-item storage lives in Postgres, alongside `Turn` / `ToolCall`.
  - **Don't break existing tests.** Pre-7.4 baseline: 313 backend + 192 admin FE all green. Post-7.4 must remain ≥ 313 / ≥ 192 (with new tests added on top).
  - **Single-worker uvicorn assumption holds.** No concurrent-run race conditions in PersistRunHooks. Documented swap path: replace `ConversationBus` with Redis pub/sub through the same interface (Phase 6 D-46).
  - **Reference implementation:** OpenAI's customer-service example demonstrates a couple of these RunItem subtypes — https://github.com/openai/openai-agents-python/blob/main/examples/customer_service/main.py

**Likely wave structure** (final shape locked during /gsd-plan-phase):
  - Wave 1: AgentsSDK research deliverable (every RunItem subtype catalogued + Responses API input shape mapping) — written to AI-SPEC.md via `/gsd-ai-integration-phase`
  - Wave 2: Schema migration (new `run_items` table OR extension of existing `turns` / `tool_calls`) — Alembic revision, non-destructive backfill
  - Wave 3: PersistRunHooks coverage extension + replay-from-storage helper (the function that builds the input list for `Runner.run_streamed`)
  - Wave 4: Integration tests (multi-turn tool-context preservation per criterion 3, regression sweep per criterion 6)

**UI hint**: No (backend-only context-plumbing change; admin observability already shows tool calls — Phase 7.4 just makes sure the AI sees them too).

### Phase 8: Observability Tooling, Containerisation & Demo Hardening
**Goal**: A first-time viewer running `make demo` on a laptop sees a polished, populated, deviation-resistant demo within minutes. Prometheus and Grafana are provisioned with a dashboard mirroring the admin metric set; every service has a multi-stage Dockerfile; compose has separate dev (hot-reload) and demo profiles; the demo seed populates 50+ realistic conversations across the last 30 days; every loading state has a timeout and every error state has a recovery action; and the layered LLM-mocking strategy lets `make test` run the full suite without external network calls. The `FORK_CHECKLIST.md` is finalised and startup checks refuse to run with dev secrets in production.
**Depends on**: Phase 7
**Requirements**: FOUND-03, TOOL-01, TOOL-02, TOOL-03, TOOL-04, TOOL-05, DEPL-01, DEPL-02, DEPL-03, DEPL-04, TEST-01, TEST-02, TEST-03, TEST-04, TEST-05, POL-01, POL-02, POL-03, POL-04, POL-05
**Success Criteria** (what must be TRUE):
  1. `make demo` from a clean clone builds + starts the entire stack and presents a populated admin panel, a working user chat, and a Grafana dashboard with meaningful (not "No data") panels in under 30 seconds; `make grafana` opens the dashboard in the browser
  2. The demo seed produces 50+ conversations distributed across the last 30 days with varied lengths, outcomes, agent involvements, tool-call counts, and jittered token/latency — deterministic across runs (`make seed` twice → same data) and faker-generated names with curated catalog data
  3. Every async surface in both frontends has a loading skeleton, a timeout, and a recovery action; ChatKit's `onError` is handled with a polished UI fallback rather than a console error; a deviation test (someone other than the builder running through 3-5 deliberate deviations from the happy path) does not crash the demo
  4. `make test` runs the full suite locally without external network calls — backend unit tests (mocked OpenAI clients), backend integration tests (real Postgres + dummy CRM via testcontainers/compose) asserting the end-to-end turn → tool call → persistence path, frontend Vitest + RTL component tests, and Playwright E2E covering the happy path with mocked-LLM streaming and completion-signal assertions (no `waitForTimeout`)
  5. `docs/DEMO.md` walks a presenter through a 3-5 minute end-to-end story; `FORK_CHECKLIST.md` enumerates every change a commercial fork must make (CRM swap, JWT secret rotation, domain key, seed wipe, rate limits); the backend refuses to start with `ENVIRONMENT=production` if any dev default (JWT secret, ChatKit domain key, seeded admin password) remains
**Plans:** 8 plans across 4 waves (Wave 0: 08-01 foundation/probes/papercuts → Wave 1: 08-02 Prometheus+Grafana || 08-03 MOCK_LLM core || 08-05 cassettes → Wave 2: 08-04 conversation seeder → Wave 3: 08-06 Playwright+FE polish || 08-07 docs+FORK_CHECKLIST → Wave 4: 08-08 cold-start smoke + make test aggregation).

Plans:
**Wave 1**
- [ ] 08-01-PLAN.md — Wave 0 foundation: probes (DOM signal, Runner shape, hook protocol) + deps (polyfactory/pytest-recording/vcrpy/faker/Instrumentator) + D-04 papercut fixes (alembic bind-mounts + make sync-deps) + BEND-08 MOCK_LLM guard extension
- [ ] 08-02-PLAN.md — Prometheus + Grafana provisioning (compose services, scrape config, datasource + dashboard provisioning YAML, 10-panel dashboard JSON per D-01/D-02/D-03) + CRM `/metrics` mount + `make grafana`
- [ ] 08-03-PLAN.md — MOCK_LLM=1 deterministic-pacing fake (`app.mock_llm.streamer.mock_run_streamed` free function + 7 named scenarios) + chatkit/server.py swap conditional + integration test asserting all PersistRunHooks callbacks fire
- [ ] 08-05-PLAN.md — Cassette layer (3 surgical cassettes: Runner.run_streamed shape / /v1/models / ChatKit attachment-create) + vcr_config redaction fixture + _enforce_redaction_on_commit autouse safety belt

**Wave 2** *(blocked on Wave 1 completion)*
- [ ] 08-04-PLAN.md — Demo conversation seeder (`app/seed/conversations.py` via MOCK_LLM=1 pipeline, 55 uk_UA conversations across 30d, deterministic UUID5 + THREE-source faker seed, outliers planted) + `make seed-conversations` + idempotency integration tests

**Wave 3** *(blocked on Wave 2 completion)*
- [ ] 08-06-PLAN.md — Playwright E2E suite (`e2e/` separate uv project + happy path + 2 deviation tests) + user-FE skeleton polish (PreChatNameScreen + Home + ChatKitErrorFallback Vitest) + `make e2e` / `make test-integration` filled in
- [ ] 08-07-PLAN.md — Docs polish: DEMO.md (5-scene walkthrough) + FORK_CHECKLIST §6 Grafana ops + TODO markers replaced + DOCKER-TROUBLESHOOTING.md + DEMO-DEVIATIONS.md + docs/testing/llm-mocking.md expansion

**Wave 4** *(blocked on Wave 3 completion)*
- [ ] 08-08-PLAN.md — Final verification: `test_demo_cold_start.sh` (SC#1 smoke) + `test_compose_override_alembic_mount.py` (DEPL-04 YAML) + `make test` aggregate updated + VALIDATION.md → green + Phase-end SC#1..SC#5 evidence
**Guardrails (from PITFALLS.md)**:
  - Pitfall #16 (fragile demo features) — every loading/error state has timeout + recovery; deviation test required before declaring demo-ready
  - Pitfall #17 (fake-looking seed) — varied distributions, faker names, curated parser-shape catalog, jittered timings, deliberate slow outlier
  - Pitfall #18 (Grafana cold-start) — `noValue` configured on every panel, default time range matches seed window, cold-start verified
  - Pitfall #19 (LLM mocking strategy) — layered (unit-mocks + cassettes with redaction + manual smoke); `make test` runs offline
  - Pitfall #20 (Playwright streaming flakes) — completion-signal assertions, no `waitForTimeout`, mocked-LLM streaming pacing
  - Pitfall #26 (demo-vs-production posture) — `FORK_CHECKLIST.md` finalised, startup env checks refuse dev secrets in prod, every dev-only env var tagged
**UI hint**: yes (polish pass on loading/error/skeleton states is partly UI work)

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation & Build Harness | 11/11 | Complete   | 2026-05-02 |
| 2. Dummy CRM Service + Seed | 11/11 | Complete   | 2026-05-02 |
| 3. Backend Foundations + Admin Auth | 11/11 | Complete   | 2026-05-03 |
| 4. ChatKit Integration | 11/11 | Complete   | 2026-05-03 |
| 5. Multi-Agent AI Core + Persist Observability | 8/8 | Complete (HUMAN-UAT pending) | 2026-05-04 |
| 6. Admin REST + WebSocket Live Stream | 6/6 | Complete   | 2026-05-04 |
| 7. Frontends — User Chat + Admin Panel | 17/17 | Complete (HUMAN-UAT pending) | 2026-05-05 |
| 7.1. Phase 7 Gap Closure (INSERTED) | 7/7 | Complete | 2026-05-05 |
| 7.2. Admin Polish + Backend Bug Fixes (INSERTED) | 14/14 | Complete | 2026-05-06 |
| 7.3. User Identity Architecture + Search-Products Spec Change (INSERTED) | 5/5 | Complete (HUMAN-UAT pending) | 2026-05-06 |
| 7.4. Full Agent Run-History Context Preservation (INSERTED) | 4/4 | Complete (REVIEW fixed; HUMAN-UAT pending) | 2026-05-07 |
| 8. Observability Tooling, Containerisation & Demo Hardening | 0/TBD | Not started | - |
