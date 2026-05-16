# AgentKit Scaffold

## What This Is

A multi-microservice AI chat-based customer support solution serving two purposes: (1) a polished technical demo for prospective clients, and (2) a reusable internal scaffold that can be reworked into commercial projects with low effort. The stack is built around OpenAI's ChatKit (server-hosted) and Agents SDK so the AI portion ports cleanly into client engagements; the dummy CRM is a generic e-commerce stand-in that gets replaced when forking.

## Core Value

Show clients a working, polished AI customer-support solution that proves we can ship real agentic systems — and give our own team a clean foundation to fork from when starting commercial projects.

## Requirements

### Validated

<!-- Shipped and confirmed valuable. -->

- [x] Dockerized end-to-end with docker-compose for both local dev and "production"-style demo deployment — *Validated in Phase 1: Foundation & Build Harness (`make demo` produces 6 healthy containers; `docker-compose.yml` + `docker-compose.override.yml` shipped)*
- [x] All configuration via `.env` files — *Validated in Phase 1 (`.env.example` documents 18+ phase-annotated variables; zero per-service env-file leaks)*
- [x] Makefile-driven workflow: every common dev/ops action (run, build, test, migrate, seed, lint, etc.) is a Make target — *Validated in Phase 1 (33 documented targets; `make help` discoverable)*
- [x] Dummy CRM API: basic e-commerce operations (catalog list, place order, cancel order, order status, etc.) — designed around the data shape produced by the reference parser in `api_products_maslotom.py` — *Validated in Phase 2: Dummy CRM Service + Seed (FastAPI + SQLAlchemy 2.0 async + Alembic; 132 products / 18 customers / 55 orders / 105 items / 2 returns seeded; CRM-01..CRM-08 green; 12/12 acceptance battery; Pitfall #14 architectural seam preserved with own Base/Alembic/schema)*
- [x] Main backend in Python/FastAPI: only place persistent data lives — *Validated in Phase 3: Backend Foundations + Admin Auth (BEND-01..BEND-08 green; FastAPI app factory + lifespan; 7 SQLAlchemy 2.0 models with `org_id`; Alembic migration creates schema cleanly; structlog JSON logs with request/conversation/turn correlation IDs; `/health` + `/ready` + `/metrics` Prometheus endpoint with 6 custom collectors; pydantic-settings prod-secret validator; single-worker uvicorn for in-process pubsub)*
- [x] Admin Login screen — JWT auth against a seeded admin user (credentials provisioned via env) — *Validated in Phase 3 (AUTH-01..AUTH-04 green; argon2-cffi password hashing; PyJWT HS256 with required-claim enforcement; `make seed-admin` idempotent; router-level bearer guard returns 401 on every malformed credential including missing-claim and non-UUID-sub forged tokens after gap closure plan 03-11)*
- [x] Backend DB (Postgres) is the source of truth for conversation history, turn metadata, tool calls, timings, and token usage — admin reads from DB — *Validated in Phase 6: Admin REST + WebSocket Live Stream (REST-01/02/05 green; ConversationRepo + StatsRepo read normalised tables Phase 5 PersistRunHooks populates; `GET /api/admin/conversations` paginated with 8 filters, `GET /api/admin/conversations/{id}` returns full detail with embedded tool_calls + chatkit_items, `GET /api/admin/stats/overview` aggregates volume + p50/p95 latency + tool-usage via `percentile_cont` over the same Postgres rows)*
- [x] WebSocket interface for the admin panel to stream live chat history; everything else (agents config, dashboard, conversations list/filters) is plain REST — *Validated in Phase 6 (WS-01..04 green; single sanctioned `WS /api/admin/ws/conversations/{id}` with `Bearer.<jwt>` subprotocol auth, snapshot-on-connect, live event pump from `ConversationBus`, 30s server-sent ping; WS-04 hard cap enforced — only one WS endpoint in the repo; `--workers 1` pin + `ConversationBusProtocol` swap-ready surface satisfies SC#5 OR-clause; AUTH-05 server-side WS protocol + AUTH-06 server-side logout endpoint stub verified via `test_admin_no_unauth.py`)*

### Active

<!-- Current scope. Building toward these. -->

- [ ] Four microservices in a monorepo: user frontend (chat), main backend (core), admin panel (React), dummy CRM API
- [ ] User chat frontend based on OpenAI's self-hosted ChatKit demo, with a single pre-chat screen capturing the user's name
- [ ] Main backend runs ChatKit server + Agents SDK orchestration, integrates with dummy CRM via agent tools (FastAPI scaffold + persistence + auth landed in Phase 3; ChatKit + Agents SDK integration is Phase 4)
- [ ] WebSocket interface for the admin panel to stream live chat history; everything else (agents config, dashboard, conversations list/filters) is plain REST
- [ ] Admin panel: React + Tailwind, sidebar layout (Dashboard / Conversations / Agents settings), responsive across viewport sizes including mobile
- [ ] Admin Dashboard — stats and graphs covering volume + trends, latency (turn p50/p95 and tool-call timings), tool usage breakdown, and durations + average messages per chat
- [ ] Admin Conversations — table with filters at the top; clicking a row opens a details page with two cards: chat history (left, real chat styling, expandable per-AI-turn metadata showing tool calls, timings, token usage) and conversation info (right)
- [ ] Admin Agents management — table of agents; clicking opens an edit form to change at minimum the agent's model and prompt instructions
- [ ] Multi-agent AI setup: triage agent + 3 specialised subagents (e.g. Order Lookup, Catalog/Product Q&A, Returns/Cancel) — kept simple and idiomatic for clean per-client forks
- [ ] Per-agent model configurable from the admin panel (default to OpenAI flagship GPT-5 family)
- [ ] Native ChatKit + Agents SDK media handling: images and documents as inputs, limited to types OpenAI's models support
- [ ] Single-tenant scaffold (one "company" in the demo); multi-tenancy is a per-client concern when forking
- [ ] Structured logs + Prometheus metrics + a Grafana dashboard, polished enough to be part of the demo
- [ ] Local Docker demo (`make demo`-style) is the primary deliverable; a hosted demo URL is a follow-on, not blocking
- [ ] Thorough automated testing: unit + integration on the backend, frontend tests via Vite/Playwright

### Out of Scope

<!-- Explicit boundaries. Includes reasoning to prevent re-adding. -->

- Human handoff / agent-takeover flow — out of v1; demo focuses on AI capability and admin observability/configuration. May come back as a future feature once core scaffold is solid.
- End-user authentication beyond a name input — kickoff explicitly calls for minimal user FE; richer auth is a per-client concern.
- Multi-tenancy in the data model — single-tenant scaffold; clients fork and add their own tenancy model.
- CI/CD pipelines — local Makefile only for now; CI can be added later without affecting the architecture.
- Real CRM integrations — the dummy CRM is intentionally throwaway; commercial forks plug in the client's real APIs.
- AI cost / token-spend dashboard widgets — not selected as part of the v1 metric set; per-turn token usage is still captured at the conversation-detail level for observability.
- Voice / audio input modalities — only image and document inputs supported in v1.
- Real-time AI cost ROI dashboards, satisfaction scoring, audit trails for admin changes — not part of v1; can be revisited later.

## Context

- **Purpose is dual-use.** This is simultaneously a sales artifact and an internal scaffold. Every architectural choice should be readable as a reference implementation a teammate could fork next quarter.
- **AI portion must be idiomatic.** ChatKit and the Agents SDK are the load-bearing AI dependencies. Usage should match OpenAI's official patterns so that lifting the AI layer into a client project is a small change, not a rewrite. Don't wrap or hide ChatKit/Agents primitives behind unnecessary abstractions.
- **Reference parser informs the dummy CRM.** `api_products_maslotom.py` (from a prior project) defines the data shape the dummy CRM should produce. Analyse it before designing the CRM's models and seed/population mechanism. The parser itself will not run in this project — it's reference material for the CRM design.
- **Polish matters.** "Demo-ready" means polished + observability working: Grafana dashboards live, admin feels responsive and lively (hover states, colour accents, optional minimal gradients — not formal). TailAdmin is a useful visual reference. The ease the AI brings should be reflected in how the admin panel feels.
- **Backend-first observability.** Persisting every turn, tool call, timing, and token usage in Postgres is what powers both the admin conversation-detail metadata view and the Grafana dashboards. ChatKit is treated as transport, not as the system of record.
- **Communication shape.** REST for everything except the admin's live-chat-history stream, which is WebSocket. Don't proliferate WebSocket usage to other features.

## Constraints

- **Tech stack — backend**: Python 3 + FastAPI — chosen to align with OpenAI Agents SDK ergonomics and team familiarity.
- **Tech stack — AI**: OpenAI ChatKit (server-hosted) + Agents SDK + GPT-5 family — locked because the whole point is portability into commercial OpenAI work.
- **Tech stack — data**: PostgreSQL primary, Redis as needed for caching/JWT — Postgres is the system of record for conversation observability.
- **Tech stack — frontend (admin)**: React + Tailwind, dashboard layout (TailAdmin as reference) — must be responsive including mobile.
- **Tech stack — frontend (user)**: React via OpenAI's self-hosted ChatKit demo — intentionally minimal.
- **Repo shape**: Monorepo containing all four services.
- **Inter-service communication**: REST default; WebSocket only for admin live chat-history streaming.
- **Containerisation**: Docker for every service; docker-compose orchestrates both dev and demo deployments.
- **Configuration**: `.env` files only, no other config sources.
- **Project automation**: Makefile is the canonical entry point for all dev/ops actions.
- **Auth — admin**: JWT against seeded admin user (credentials from env).
- **Auth — user**: Single name input, no password, no persistent identity beyond chat session.
- **Tenancy**: Single-tenant by design.
- **CI/CD**: None for now — local Makefile targets only.
- **Timeline**: No hard deadline — quality over speed, since this is a reusable scaffold.

## Key Decisions

<!-- Decisions that constrain future work. Add throughout project lifecycle. -->

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Monorepo over polyrepo | Four services, one team, shared lifecycle, easier fork story | — Pending |
| Backend DB is source of truth for conversations, not ChatKit hosted state | Powers both the admin metadata view and Grafana dashboards; gives us full control of observability | — Pending |
| REST default + WebSocket only for live-chat-history streaming | Avoids accidental WS proliferation; keeps the rest of the API simple to reason about | — Pending |
| 3 specialised subagents under a triage agent | "A few" pinned to 3 — covers e-commerce demo (Order Lookup, Catalog Q&A, Returns/Cancel) without over-engineering the topology | — Pending |
| Per-agent model selection editable from admin panel | Required by kickoff; makes per-client tuning a config change, not a code change | — Pending |
| Single-tenant scaffold | Multi-tenancy is a per-client fork concern; single-tenant keeps the demo focused | — Pending |
| Local Docker demo first, hosted demo later | Sales engineers can run on a laptop; hosting story doesn't block initial release | — Pending |
| No CI in v1 | Makefile gives us the actions we need locally; CI can be bolted on without architectural changes | — Pending |
| Human handoff out of v1 | Demo's value prop is the AI; handoff comes back when the scaffold has stabilised | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-05-16 — Phase 7.4 (Full Agent Run-History Context Preservation) complete (REVIEW status: fixed; HUMAN-UAT pending for live-LLM 2-turn replay + Docker alembic idempotency). Every RunItem subtype the Agents SDK emits (function_call, function_call_output, reasoning, handoff_call, handoff_output, mcp_*) is now persisted to `run_items` (Alembic `9c7d2f3a4e10`) and replayed in original order into the next `Runner.run_streamed()` input — so follow-up turns retain prior tool context (verified in 5/6 must-haves; the live-LLM check sits in 07.4-VERIFICATION.md `human_verification`). 4 critical + 7 warning + 5 info REVIEW findings auto-fixed in 13 atomic commits (last 5: d2e2b2b / d116719 / 8edb60b / 12ad0a9 / 2d3e3b3). `CONTEXT_OVERFLOW_CAP_MESSAGE` shim handles `ContextLengthExceeded`; 5 phase74_* Prometheus metrics emit per replay. Phase 7.3 identity binding regression still holds. Phase 8 (Observability Tooling, Containerisation & Demo Hardening — Grafana provisioning, multi-stage Dockerfiles, deviation-tested `make demo`, demo seed of 50+ jittered conversations, FORK_CHECKLIST finalisation, layered LLM-mocking for offline `make test`) is the final phase to v1.0. Prior footer continues below for history.*

*2026-05-06 — Phase 7.3 (User Identity Architecture + Search-Products Spec Change) complete; identity is now minted at the application boundary and threaded implicitly via `AgentKitContext.customer_id`. CRM ships `POST /api/customers/lookup` (D-19 apostrophe-stable normalize, D-03 `{slug}@demo.local` synthetic email, D-04 single email-collision retry). Backend `POST /api/chatkit/session` is atomic identity-bound: lookup → INSERT Conversation with `customer_id` UUID + `is_new_customer` bool + composite `(org_id, customer_id)` index (Alembic `a427eb3aa96c`, guarded by `ALEMBIC_PHASE_7_3_ALLOW_WIPE` per WR-04) → JWT/cookie. 503 on CRM unreachable (D-07) with broader exception catch (`httpx.HTTPError | KeyError | TypeError | ValueError`) per BL-01. AgentKitContext is 6-field. All 9 CRM `function_tool`s drop identity args; `list_my_orders` zero-arg via context; per-tool ownership scoping (`expected_customer_id` → canonical 404-shape on mismatch — order vs return helpers per BL-03 prevent existence leak); `cancel_order` re-checks ownership on POST 4xx (BL-02); `search_products` drops `q` and ships 1000-cap `ProductsTruncatedPage` envelope. `IDENTITY_BINDING_DIRECTIVE` (D-12 LOCKED) prepends every seeded agent; Catalog rewritten per D-13. D-14 12-entry forbidden-substring regression test reads live `seed-agents` output. Alice E2E test drives full conversation flow with non-vacuous tool_calls coverage. Admin Conversation Detail surfaces customer_id (8-char prefix + lucide `<Copy />` + tooltip + `role="status"` toast — clipboard feature-detect per WR-07) AND 'New customer' pill. 309 backend + 48 CRM + 35 user-FE + 171 admin-FE = **563 tests, 0 failures**. Code review (deep, 39 files): 3 BLOCKERs + 8 WARNINGs all auto-fixed in iter-1 + iter-2 (8 atomic commits + 3 BL commits). 4 visual/UX items tracked in 07.3-HUMAN-UAT.md (pill rendering, Copy icon SVG, clipboard toast, pre-chat 503 retry). Phase 8 (Observability Tooling, Containerisation & Demo Hardening) up next.*
