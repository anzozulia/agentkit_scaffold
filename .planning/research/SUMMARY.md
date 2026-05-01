# Project Research Summary

**Project:** AgentKit Scaffold
**Domain:** Multi-microservice AI customer-support solution (sales demo + reusable internal scaffold)
**Researched:** 2026-05-01
**Confidence:** HIGH (stack pinned to verified PyPI/npm releases; ChatKit + Agents SDK patterns lifted from official `openai-chatkit-advanced-samples/customer-support`)

## Executive Summary

AgentKit Scaffold is, in industry terms, an **idiomatic OpenAI Agents-SDK + ChatKit reference implementation packaged as a four-service Docker Compose monorepo** (FastAPI backend, FastAPI dummy CRM, ChatKit-based user FE, TailAdmin-based admin FE). The genre is well-trodden: OpenAI itself ships a near-identical example (`customer-support`) we can fork. The novelty in our scope is the **observability-grade admin panel** built on a Postgres source-of-truth — that's what turns a generic chat demo into a credible client artifact.

The recommended approach is to **mount official SDK primitives directly on FastAPI** (no wrappers), use a **single custom `Store[RequestContext]`** for ChatKit persistence, and capture rich observability via a **single `PersistRunHooks` class** that writes normalized `turns`/`tool_calls` rows alongside ChatKit's JSONB blobs. Both writes are intentional: ChatKit needs schema-flexible JSONB, the admin needs queryable columns. This dual-write is the load-bearing architectural pattern; everything else (admin REST, WebSocket live-stream, Grafana dashboards) reads from the normalized side.

The biggest risks are not technical novelty but **discipline drift**: wrapping SDK primitives "for cleanliness" (kills the fork story), letting ChatKit hosted state and our DB drift apart, multi-worker uvicorn silently breaking the in-process WebSocket bus, and OpenAI strict-schema mismatches in tool definitions that work in dev and explode in production. Mitigation is mostly conventions set on day one (lint rules, schema unit tests, single source of truth for thread persistence) — getting them right early is dramatically cheaper than retrofitting.

## Key Findings

### Recommended Stack

The stack is mostly locked by the kickoff. Research filled gaps with current-as-of-2026-05-01 stable pins, prescriptively chosen with explicit "do not use" flags. See `STACK.md` for the full version table and rationale.

**Backend core:** Python 3.13 + FastAPI 0.136 + Uvicorn — required floor for ChatKit/Agents SDK; what every official sample ships against.

**AI core:** `openai-chatkit==1.6.x` mounted as a single `POST /api/chatkit` endpoint + `openai-agents==0.15.x` for the triage + 3 subagent topology. Default subagents on `gpt-5.4-mini`; triage on `gpt-5.5`. Models loaded *dynamically* from `/v1/models` — never hardcoded.

**Persistence:** SQLAlchemy 2.0 async + asyncpg + Alembic + PostgreSQL 17. Single Postgres instance, two logical databases (backend + CRM) — never one shared schema.

**Auth:** PyJWT 2.12 + argon2-cffi. Avoid `passlib` (lapsed) and `python-jose` (abandoned).

**User FE:** Fork `openai-chatkit-advanced-samples/examples/customer-support` (Vite 7 + React 19 + `@openai/chatkit-react@^1.5` + Tailwind 3.4). Add only a pre-chat name screen.

**Admin FE:** Fork `TailAdmin/free-react-tailwind-admin-dashboard` (React 19 + TS + Tailwind v4 + TanStack Query 5 + TanStack Table 8 + Recharts 3 + native `WebSocket`). MIT-licensed; no `socket.io`, no `swr`.

**Tests:** pytest + pytest-asyncio + httpx AsyncClient (backend), Vitest + RTL (FE), `pytest-playwright` 0.7 + Playwright 1.59 (E2E). Layered LLM mocking strategy (unit-mocks + cassettes + manual smoke), never one-or-the-other.

**Containers:** `python:3.13-slim` multi-stage with `uv` + `node:22-alpine` builder → `nginx:1.27-alpine` runtime. No `version:` key in compose.

### Expected Features

The product is multi-surface; "table stakes" differs per surface. Full categorization in `FEATURES.md`. The cross-cutting takeaway:

**Must have (table stakes — credibility floor):**
- ChatKit defaults end-to-end: streaming, retry, regenerate, attachments, thread persistence (we implement `Store`, ChatKit owns the UX)
- Pre-chat name screen → `POST /api/chatkit/session` mints client_secret server-side
- Backend Postgres persistence of every turn, tool call, timing, token usage (foundational dependency for everything admin)
- Admin: KPI tile row + volume + latency p50/p95 overlay + tool-usage breakdown + duration distribution + time-range/granularity controls — all wired to the locked metric set
- Admin Conversations: filterable table with active-filter chips + URL-encoded state + empty/loading/error states
- Admin Conversation Detail: two-column layout, expandable per-AI-turn metadata (tool calls, latencies, token usage), live WebSocket mode with auto-scroll-at-bottom + jump-to-latest
- Admin Agents: edit form with model dropdown (dynamically populated), CodeMirror prompt editor, tool allowlist, handoff config, temperature
- Triage + 3 specialists with native Agents SDK `handoff()`, per-conversation `Session` memory, parallel tool calls when independent
- Dummy CRM with realistic seed data parsed from the `api_products_maslotom.py` shape, plus a `/faqs` endpoint that the Returns agent uses as policy ground truth
- Grafana dashboard provisioned as code, mirroring the admin metric set

**Should have (differentiators — turns competent into compelling):**
- Inline handoff indicator in the user-FE chat ("Connecting you with Returns specialist…")
- ChatKit widgets for order/return cards (visible-wow within 30 seconds)
- Period-over-period delta on KPI tiles
- Click-through from tool-usage chart to filtered conversations
- Test-prompt panel on agent edit (single most demo-relevant differentiator)
- Agent topology graph showing triage → 3 specialists
- Anti-hallucination soft guardrail in every agent's instructions ("if unsure, say so")
- Cohesive accent + hover states + skeleton loaders + dark mode

**Defer (v2+ — explicitly out of v1):**
- Human handoff / agent takeover (kickoff-deferred)
- Cost / token-spend dashboard widgets (kickoff §4.7 carve-out — per-turn tokens still surface at conversation detail)
- CSAT/NPS, audit logs, multi-tenancy, voice, real CRM integrations, CI/CD, real end-user auth (all kickoff-deferred)
- Conversation summary memory, prompt version history with diff, "replay turn with different model"

### Architecture Approach

Four services in a monorepo (`services/{backend,crm,user-frontend,admin-frontend}/`). Backend is the spine: hosts ChatKit + Agents SDK, owns the Postgres source-of-truth, exposes REST + a single sanctioned WebSocket for admin live-stream. CRM is fully isolated (own DB schema, own Alembic, accessed only via HTTP from agent tools). Both frontends are static-built Vite bundles served by nginx that reverse-proxies `/api/*`. See `ARCHITECTURE.md` for the full diagram, contracts, and data-flow walkthrough.

**Major components:**
1. **Backend `chatkit/`** — `AgentKitServer(ChatKitServer)` mounted at `POST /api/chatkit`; `PgChatKitStore` writes thread/item JSONB
2. **Backend `agents/`** — `AgentFactory.build_triage()` rebuilt per-request from live `agent_configs` rows; triage + 3 subagents with curated tool subsets
3. **Backend `persistence/`** — SQLAlchemy 2 async; `Conversation`/`Turn`/`ToolCall`/`AgentConfig`/`AdminUser` (normalized) + `chatkit_threads`/`chatkit_items` (JSONB)
4. **Backend `pubsub/ConversationBus`** — in-process asyncio queues; swappable interface for Redis later
5. **Backend `agents/hooks.PersistRunHooks`** — single integration seam for normalized writes + Prometheus metrics + WS event publishing
6. **Backend `obs/`** — structlog JSON logs, Prometheus collectors, `/metrics`
7. **Dummy CRM service** — separate FastAPI + Postgres schema; reachable only over docker network; tools call it via `httpx.AsyncClient`
8. **Admin FE** — Login → Dashboard / Conversations (list + detail) / Agents pages; WebSocket via subprotocol JWT; TanStack Query cache as single source of truth for live updates
9. **User FE** — NameScreen → ChatKit panel; minimal, intentionally forkable

**Architectural patterns to follow:**
- ChatKit-as-transport, normalized-tables-as-truth (dual-write)
- Fresh-built agent graph per request (admin edits apply immediately, no restart)
- RunHooks as the single observability seam (deletable in a fork without touching agents/tools)
- In-process bus with swap-ready interface
- Hexagonal at the system seam (backend↔CRM, backend↔OpenAI, backend↔Postgres) — NOT internally; that would over-engineer the fork story

**Anti-patterns to avoid:**
- Wrapping SDK primitives ("BaseAgent", "IChatService" — kills fork story)
- Postgres LISTEN/NOTIFY for v1 (premature; in-process is enough for single-process backend)
- Auto-generated TS types from OpenAPI (codegen noise; hand-write)
- Service layer that just calls repos
- Mono-image Docker builds

### Critical Pitfalls

The full file (`PITFALLS.md`) has 26 pitfalls. The five with highest blast radius — these must be designed against from day one, not patched:

1. **Treating ChatKit hosted state as canonical alongside Postgres** — leads to silent drift; admin counts disagree with user-visible state. Mitigation: one `Store[RequestContext]` subclass owns thread persistence; admin observability comes from RunHooks writing normalized rows alongside, in the same transaction-equivalent window. No code path writes to "thread state" outside `Store`.

2. **Wrapping ChatKit / Agents SDK behind custom abstractions** — kills the fork story (the explicit purpose of the project). Mitigation: codify "no wrappers" as a code-review checklist item. Allowed wrappers are exactly: the `Store` impl, `function_tool` definitions for the dummy CRM, the `RequestContext` dataclass, and `AdminAuthService` (auth genuinely needs portability).

3. **Multi-worker uvicorn breaking in-process WebSocket pub/sub silently** — works in dev with one worker, dies in demo. Mitigation: pin to `--workers 1` in v1 with a comment explaining why. If multi-worker is ever wanted, swap `ConversationBus` for Redis pub/sub through the same interface (one-file change). Test with `--workers 2` and two admin tabs.

4. **Pydantic / OpenAI strict-schema mismatch in tool definitions** — `Dict[str, Any]`, bare `list`, `Optional[Union[A,B,C]]` work in dev, 4xx in prod. Mitigation: every tool input model uses concrete typed fields with `model_config = ConfigDict(extra='forbid')`. Add a `make test-tool-schemas` target that imports every tool and asserts no banned constructs in the generated JSON schema.

5. **Hardcoded model IDs in admin selector** — `gpt-5`/`gpt-4o` retired Feb 2026; reasoning-token billing surprises (5–10× cost). Mitigation: dropdown populated from `/v1/models` at startup with caching; server-side validation on save; explicit "Recommended" labelling; capture and surface `usage.reasoning_tokens` per turn.

Two more deserve top-tier flagging because they shape the data model:

- **`org_id`/`tenant_id` column from day one** even though we're single-tenant — the difference between "fork-friendly single-tenant" (`org_id` everywhere with a hardcoded singleton) and "rip-and-rewrite single-tenant" (no tenant column at all) is one migration. Get it right once.
- **Dummy CRM coupled to backend's `Base.metadata`** — if the `Order` model lives next to `Conversation`, removing the dummy CRM during a commercial fork becomes a forklift. Mitigation: separate database/schema, separate `Base`, separate Alembic, only HTTP coupling via `function_tool`s in a `crm_tools/` module designed to be deleted.

## Implications for Roadmap

The architecture and pitfalls research converge on the same build order. The dependency graph is genuinely linear at the spine (CRM → backend foundations → AI core → admin REST → frontends → polish), with one parallelizable arm (user FE and admin FE can be built concurrently once backend contracts are stubbed).

### Phase 1: Foundation & Build Harness
**Rationale:** Every other phase depends on this. Conventions calcify; getting Make targets, .env hygiene, lint rules, the `org_id` posture, and the migration story right here saves churn for the remainder.
**Delivers:** Repo layout per `ARCHITECTURE.md §2`, root Makefile with thin delegating targets, `docker-compose.yml` with Postgres + Redis only, root `.env.example` with all variables documented, pre-commit hooks (Ruff + Prettier + secret scan), `FORK_CHECKLIST.md` skeleton.
**Avoids:** Pitfalls #21 (.env sprawl), #22 (Makefile-as-orchestrator), #6 (Runner.run_sync lint rule), #13 (org_id posture), #9 (Alembic async setup with explicit model imports), #19 (test posture decision).

### Phase 2: Dummy CRM Service + Seed
**Rationale:** Zero upstream deps; unblocks tool wiring in Phase 4. Doing it first prevents the temptation to merge CRM and backend `Base.metadata`.
**Delivers:** `services/crm/` FastAPI service with Product/Order/OrderItem/Return models per `api_products_maslotom.py`-derived shape, REST endpoints (catalog list/detail/availability, orders list/get/tracking/cancel, returns create/get, FAQs), Alembic migrations on its own schema, seed loader from `parsed_data/` JSON, latency injection (50–200ms).
**Avoids:** Pitfall #14 (CRM coupled into backend's data model). Locks in the architectural seam that makes commercial forks "delete `crm_tools/` and the service" rather than "rewrite half the data model".

### Phase 3: Backend Foundations
**Rationale:** Heaviest service; forms the spine. Auth, persistence, settings, JWT, structured logging, `/metrics` are all preconditions for any AI work.
**Delivers:** FastAPI app factory + lifespan, pydantic-settings, JWT auth with bootstrap admin, persistence models (`Conversation`/`Turn`/`ToolCall`/`AgentConfig`/`AdminUser`/`ChatKitThreadRow`/`ChatKitItemRow`) with `org_id` columns, Alembic with explicit model imports + NullPool + `%`-escaping, structlog JSON config, prometheus-client base collectors.
**Avoids:** Pitfalls #8 (SQLAlchemy session lifecycle), #9 (Alembic gotchas), #13 (seeded admin posture), #21 (.env hygiene continued).

### Phase 4: ChatKit Integration
**Rationale:** Once the spine exists, mount ChatKit as the official sample shows. Doing this before the agents are written keeps the integration honest — no temptation to wrap.
**Delivers:** `PgChatKitStore` (the single source of thread persistence), `AgentKitServer(ChatKitServer)` skeleton with echo `respond()`, `POST /api/chatkit` + `POST /api/chatkit/session` + `POST /api/chatkit/refresh` + attachments endpoints, attachment validation (size + MIME sniff + type allowlist), `domain_pk_local_dev` startup check.
**Avoids:** Pitfalls #1 (canonical state confusion — `Store` is THE write path), #10 (attachment validation), #11 (client_secret/domain-key misconfig).
**Research flag:** YES — verify ChatKit token refresh mechanics and attachment storage convention against current SDK before final design.

### Phase 5: Agents + Tools + RunHooks
**Rationale:** Most novel piece; depends on Phases 2 and 4. The dual-write observability pattern is the centerpiece of the scaffold.
**Delivers:** Triage agent + Order Lookup, Catalog Q&A, Returns/Cancel subagents with native Agents SDK `handoff()` (one-way, no cycles for v1), per-subagent curated tools wired to `httpx.AsyncClient` CRM calls, `AgentFactory` rebuilt per request, `PersistRunHooks` writing normalized turns/tool_calls + emitting Prometheus metrics + publishing to `ConversationBus`, anti-hallucination soft guardrail in instructions, `max_turns` cap with handoff `input_filter`, schema unit tests.
**Avoids:** Pitfalls #2 (no wrappers), #5 (strict-schema), #6 (no run_sync), #7 (unbounded context), #12 (handoff loops), #4 (dynamic model loading).
**Research flag:** YES — Agents SDK hook semantics for cancellation, errors mid-tool, handoff token attribution. Pin SDK version explicitly.

### Phase 6: Backend Admin REST + WS + Bus
**Rationale:** Once turns/tool_calls are being persisted, the admin needs to read them. WS is built last in the backend so the in-process bus is wired against working RunHooks.
**Delivers:** `/api/admin/auth/*`, `/api/admin/conversations` (list with filters + detail), `/api/admin/agents` (list + edit), `/api/admin/stats/*`, `WS /api/admin/ws/conversations/{id}` with subprotocol JWT auth and snapshot-on-connect + live event stream, `ConversationBus` in-process publishing.
**Avoids:** Pitfalls #3 (single-worker decision codified), #8 (WS session lifecycle — release per message, never hold for connection lifetime).

### Phase 7: User Frontend
**Rationale:** Depends only on Phase 4 (`/api/chatkit/session` exists). Can run in parallel with Phase 8.
**Delivers:** NameScreen → ChatKit panel, `useChatKit()` mount, `getClientSecret()` refresh handler, theme tokens (accent + light/dark), empty-state with example prompts, inline handoff indicator surfaced from agent events.
**Avoids:** Pitfall #11 (session auth — `/chatkit/session` requires server-side identity binding, not client-claimed).

### Phase 8: Admin Frontend
**Rationale:** Depends on Phase 6. Can run in parallel with Phase 7 if two FE devs.
**Delivers:** Login → Dashboard (KPI tiles + volume/latency/tool-usage/duration charts + time-range/granularity/auto-refresh) → Conversations List (filters + chips + URL state) → Conversation Detail (two-column + expandable per-turn metadata + WS live mode with auto-scroll/jump-to-latest) → Agents (table + edit form with CodeMirror + tool allowlist + handoff config + Test panel + topology graph). Mobile-responsive across `sm`/`md`/`lg` breakpoints.
**Avoids:** Pitfalls #15 (TanStack Query + WS double-source — WS handler does `setQueryData`, not local state), #23 (mobile responsiveness), #24 (Tailwind v4 vs library v3 mix — pin TailAdmin's major), #25 (license — free MIT only).

### Phase 9: Observability Polish
**Rationale:** Final demo polish; needs metrics already emitting from Phase 5.
**Delivers:** Prometheus scrape config, Grafana datasource + dashboard provisioning JSON in `infra/grafana/`, panels mirroring the admin metric set + per-service uptime/error-rate, `noValue` configuration on every panel, dashboard time-range default matched to seed data range.
**Avoids:** Pitfall #18 (Grafana cold-start "No data" panels), #17 (seed data quality — see Phase 10).

### Phase 10: Demo Hardening + `make demo`
**Rationale:** "Demo-ready" is a quality bar, not a feature. Allocating an explicit phase prevents demo features that work happy-path and crash on deviation.
**Delivers:** Realistic seed (50+ conversations spread over 30 days, varied lengths/outcomes, faker-generated names + curated catalog, jittered token/latency), every loading state has a timeout, every error state has a recovery action, ChatKit `onError` handled thoughtfully, deviation-test pass (someone other than the builder tries to break it), `FORK_CHECKLIST.md` finalized, env-var startup checks (refuse to start with dev secrets in `ENVIRONMENT=production`), Playwright tests with completion-signal assertions and mocked-LLM streaming mode, layered LLM test strategy verified.
**Avoids:** Pitfalls #16 (deviation crashes), #17 (fake-looking seed), #18 (cold-start dashboards), #19 (mocking strategy), #20 (Playwright streaming flakes), #26 (demo-vs-production posture confusion).

### Phase Ordering Rationale

- **CRM before backend** because backend tools call CRM; doing CRM first prevents the "shared metadata" antipattern.
- **ChatKit integration before agents** because the `Store` contract is what makes ChatKit and Postgres consistent — getting that right first means the agents are written against a working persistence layer.
- **RunHooks observability bundled with agents** (Phase 5, not a later "observability phase") — they're the same code; separating them invites parallel write paths.
- **Admin REST + WS bundled together** (Phase 6) — both depend on the same persistence schema; building them together avoids round-tripping the WS contract.
- **Frontends can parallelize** but only after their backend contracts are real — this is why Phase 7 follows Phase 4 and Phase 8 follows Phase 6.
- **Demo hardening as an explicit phase** is non-obvious but research-driven — Pitfalls #16/17/18/26 are not features, they are a quality bar that needs allocated time.

### Research Flags

Phases warranting deeper research before implementation:
- **Phase 4 (ChatKit Integration):** ChatKit token refresh mechanics, attachment storage convention, `getClientSecret(currentToken)` client-side pattern. SDK is at 1.6.x; verify against current docs.
- **Phase 5 (Agents + RunHooks):** Hook semantics for cancellation, errors mid-tool, and handoff token attribution. SDK 0.15 was released the day of this research; some hook edge-cases may need cookbook-level investigation.
- **Phase 8 (Admin Frontend live mode):** WS reconnection UX, snapshot-replay merge with live events, sequence-number protocol for resync. Pitfall #15 is genuinely tricky and deserves a focused planning pass.

Phases with standard patterns (skip research-phase, proceed on documented best practice):
- Phase 1 (Foundation): Make/.env/Compose/Alembic setup is well-documented.
- Phase 2 (Dummy CRM): plain FastAPI CRUD; nothing novel.
- Phase 3 (Backend Foundations): SQLAlchemy 2 async + JWT + structlog patterns are settled.
- Phase 6 (Admin REST): standard FastAPI REST + Pydantic schemas.
- Phase 7 (User FE): the `customer-support` sample is a near-1:1 reference; just add the name screen.
- Phase 9 (Observability): Grafana provisioning JSON-as-code is mature.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All package versions verified against PyPI/npm registries on 2026-05-01; ChatKit + Agents SDK patterns lifted from official `openai-chatkit-advanced-samples` source. |
| Features | HIGH for ChatKit/Agents surface (vendor docs); MEDIUM-HIGH for admin/dashboard conventions (multi-source agreement); MEDIUM for visual-polish specifics (taste-driven). |
| Architecture | HIGH | Cross-checked against Context7-indexed `chatkit-python`, `openai-agents-python`, and `openai-chatkit-advanced-samples`; pattern is the official one. |
| Pitfalls | HIGH for ChatKit/Agents/SQLAlchemy/WebSocket-scaling pitfalls; MEDIUM for Tailwind v4 + TailAdmin specifics; MEDIUM for testing posture (industry consensus, not vendor-mandated). |

**Overall confidence:** HIGH. The locked stack and the official OpenAI customer-support reference implementation eliminate most "what should we build" uncertainty; the open questions are edge-cases (hook semantics, WS reconnection UX) flagged for phase-level research.

### Gaps to Address

- **Hosted-vs-self-hosted ChatKit token refresh details** — verify in Phase 4 against current SDK.
- **Agents SDK hook behaviour on cancellation/error mid-tool** — Phase 5 research; the documented hooks need an explicit error path test.
- **Admin WebSocket snapshot-replay merge protocol** — Phase 8 research; sequence numbers vs timestamps vs server-side cursor.
- **Realistic seed data generation strategy** — defer concrete decision to Phase 10.
- **Single-worker pin enforcement** — Phase 3/6 decision; codify in Compose + Makefile + a startup log warning.

## Sources

### Primary (HIGH confidence — verified via official repos / Context7)

- `openai/openai-chatkit-advanced-samples` — `examples/customer-support` is the canonical FastAPI + ChatKit + Agents SDK integration pattern.
- `openai/chatkit-python` (1.6.x) — `ChatKitServer`, `Store` interface, FastAPI mount pattern, attachments.
- `openai/openai-agents-python` (0.15.x) — `Agent`, `Runner.run_streamed`, `RunHooks`, `RunContextWrapper`, `function_tool`, `handoff`.
- `developers.openai.com/api/docs/models/all` — current GPT-5 family identifiers.
- PyPI release pages (FastAPI 0.136, SQLAlchemy 2.0.49, asyncpg 0.31, Pydantic 2.13, Alembic 1.18, etc.) — all verified 2026-05-01.
- `TailAdmin/free-react-tailwind-admin-dashboard` — MIT-licensed React 19 + TS + Tailwind v4 base.

### Secondary (MEDIUM confidence — multi-source agreement)

- PatternFly filter / primary-detail / drawer design guidelines.
- Smashing Magazine — designing stable interfaces for streaming content (2026-04).
- TestDriven.io / Berk Karaal / dev.to FastAPI + SQLAlchemy 2 async + Alembic guides.
- Yuma / Genesys / Siena anti-hallucination best practices.
- Grafana community on cold-start dashboard patterns.
- `prometheus-fastapi-instrumentator` README.

### Reference material in this repo

- `/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.planning/PROJECT.md` — locked decisions and constraints.
- `/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/PROJECT_KICKOFF.md` — full kickoff document.
- `/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/api_products_maslotom.py` — reference parser; defines CRM data model shape.
- `/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.planning/research/STACK.md`, `FEATURES.md`, `ARCHITECTURE.md`, `PITFALLS.md` — full research depth behind this synthesis.

---
*Research completed: 2026-05-01*
*Ready for roadmap: yes*
