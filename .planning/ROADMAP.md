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
**Plans**: TBD (parallel: TOOL-* / Grafana provisioning, DEPL-* / Dockerfiles + compose profiles, TEST-* / test harness, POL-* / seed + polish + DEMO walkthrough can largely run concurrently — tie them together at the `make demo` cold-start verification)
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
| 8. Observability Tooling, Containerisation & Demo Hardening | 0/TBD | Not started | - |
