# Phase 8: Observability Tooling, Containerisation & Demo Hardening - Context

**Gathered:** 2026-05-18
**Status:** Ready for planning

<domain>
## Phase Boundary

The final pre-v1 phase. Turn "competent features" into "demo-ready":

1. **Observability tooling (TOOL-01..05)** — Provision Prometheus + Grafana via docker-compose with JSON-as-code dashboards. Add `/metrics` to the CRM (backend already has one with 9+ custom collectors).
2. **Containerisation polish (DEPL-01..04, FOUND-03)** — Multi-stage Dockerfiles hardened; demo vs dev profiles finalised; `make demo` boots a populated stack in <30s from a clean clone; `make dev` keeps hot-reload; the 2 documented docker papercuts (alembic-versions sync, macOS overlay-fs pyproject inode race) are fixed and/or documented.
3. **Testing harness (TEST-01..05)** — Layered LLM-mocking strategy lands (unit-mocks + cassettes + manual smoke); `make test` runs the full suite offline; Playwright E2E covers the happy path against a `MOCK_LLM=1`-pacing backend.
4. **Demo polish (POL-01..05)** — 50+ jittered conversations seeded across the last 30 days; every loading state has timeout + recovery; ChatKit `onError` polished UI fallback; `FORK_CHECKLIST.md` finalised; `docs/DEMO.md` walkthrough committed.
5. **Demo-vs-production posture** — Backend already refuses to start with `ENVIRONMENT=production` if dev defaults remain (BEND-08 done Phase 3); Phase 8 finalises FORK_CHECKLIST callouts and audits dev-default coverage.

**SC#1 contract:** `make demo` from a clean clone builds + starts the entire stack and presents a populated admin panel, a working user chat, AND a Grafana dashboard with meaningful (not "No data") panels — under 30 seconds. A deviation test (non-builder running 3-5 deliberate deviations) does not crash the demo.

**Demo state at entry:** Ukrainian **mono-agent** (quick-260517-i8g, 2026-05-17). Multi-agent triage/handoff code is intact and seeded-row-controlled — forks re-enable by reseeding `agent_configs`. Seed and DEMO.md narrative must reflect mono-agent today and call out the fork path to multi-agent.

</domain>

<decisions>
## Implementation Decisions

### Grafana scope + demo cold-start posture

- **D-01 (LOCKED): Grafana panel set mirrors admin 1:1 PLUS an ops layer.** The dashboard ships the 5 admin chart surfaces (Volume, Latency p50/p95, Tool-usage breakdown, Duration/messages distribution, KPI strip) AND an ops row (per-service uptime, HTTP request rate by route, 4xx/5xx error rate, DB-pool gauge, AI-turn duration histogram). Total panel count ~9-11. Rationale: the kickoff frames Grafana as a sales artifact ("polished enough to be part of the demo") and TOOL-03 already requires the superset. Source: `.planning/REQUIREMENTS.md` TOOL-03; Pitfall #18.

- **D-02 (LOCKED): Default dashboard time range = Last 7d. Per-panel `noValue` config + custom empty-state messages.** No synthetic Prometheus pre-population at seed time. The seed window is 30d (POL-01) but the dashboard opens on 7d for denser visuals on a width-1200 chart. Postgres-backed panels (Volume, Tool-usage, Duration) show real seed data immediately; Prometheus-backed panels (HTTP request rate, latency histo, 4xx/5xx) fill in within ~60s of activity — acceptable inside the SC#1 30-second cold-start envelope because they're the *ops row*, not the hero KPIs. Every panel sets a `noValue` payload AND an empty-state message ("No conversations in this window — try the demo flow" or domain-appropriate equivalent). Source: TOOL-04, Pitfall #18.

- **D-03 (LOCKED): Per-agent dimension preserved on every relevant Grafana panel.** Latency-by-agent, Tool-usage-by-agent, Volume-by-agent all carry the `agent` dimension. Today's mono-agent demo shows single stripes; commercial forks re-enabling handoff get a populated by-agent view with zero JSON edits. `docs/DEMO.md` carries a one-line callout ("commercial forks enable multi-agent handoff via seeded `agent_configs`"). Source: PersistRunHooks already stamps `agent_name` on every Turn/ToolCall row (Phase 5); fork-readiness invariant from PROJECT.md.

- **D-04 (LOCKED): Both docker papercuts get a code fix in a DEPL-04 plan, plus `docs/DOCKER-TROUBLESHOOTING.md` for the workarounds.**
  - **Papercut 1 (alembic-versions/host out-of-sync):** Add `./services/backend/alembic:/app/alembic` (and `./services/crm/alembic:/app/alembic` for symmetry) to `docker-compose.override.yml`. 1-line fix; closes the `docker compose cp` workaround documented in plans 04-04 / 04-06 / 06-01 / 06-03.
  - **Papercut 2 (macOS overlay-fs `pyproject.toml` inode race):** Investigate root cause. If structurally unfixable (it's a Docker Desktop quirk), add a `make sync-deps` target that wraps `docker compose restart backend` + `uv sync --extra dev`; document the workaround.
  - **docs/DOCKER-TROUBLESHOOTING.md** lists both papercuts + their workarounds for fork operators.

### Claude's Discretion

The user delegated the other three gray areas to research + planner. Sensible defaults to anchor downstream:

#### Demo seed strategy (POL-01/02) — DELEGATED

Sensible default: **run conversations through the agent at seed time with `MOCK_LLM=1`** (the same env-mode TEST-05 introduces for Playwright). Pitfall #17's recommendation. Pro: exercises the persistence pipeline + ConversationBus end-to-end; gives realistic `tool_calls` / `run_items` shape for free. Con: requires `MOCK_LLM=1` infra to exist before seed runs — researcher should sequence this. Locale: Ukrainian to match the mono-agent demo persona; product catalog is the existing curated maslotom-shape data. Plant deliberate outliers per Pitfall #17 (slow-tool turn, attachment turn, cancelled order, returns flow, very long convo, weekend cluster). 50+ across 30 days, deterministic (faker seeded), idempotent (`make seed` twice → same data). Researcher should confirm with the user before locking the MOCK_LLM-vs-INSERT call — both work; preferring MOCK_LLM if the engineering cost is bounded.

#### Layered test + deviation strategy (TEST-05, POL-03/04) — DELEGATED

Sensible default: **Three layers + a deviation manual.**
1. Unit tests: mock `openai.AsyncOpenAI` at the SDK boundary. Already largely in place.
2. Cassette tests via `pytest-recording` / `vcrpy` — minimal, surgical coverage on the 2-3 places where schema drift would silently break (e.g., the post-mono-agent `Runner.run_streamed` shape). **Critical:** `vcr_config` redacts `Authorization` headers before commit; never commit a cassette without verification (Pitfall #19).
3. `MOCK_LLM=1` env-mode for Playwright streaming-pacing tests (Pitfall #20). Deterministic deltas at fixed intervals.

User-FE loading/error state coverage scope: at minimum, add skeletons to the pre-chat name screen + ChatKit panel-init wait state; the existing `ChatKitErrorFallback.tsx` covers the in-chat error path. Admin FE already has 40 skeleton hits.

Deviation tests (Pitfall #16): codify the high-frequency 2 (empty conversation list pre-seed; CRM down during a tool call) as Playwright tests; document the rest as a `docs/DEMO-DEVIATIONS.md` manual checklist that a non-builder runs through (OpenAI 5xx, WS dropped, cancelled-order-that-doesn't-exist, very-long conv, attachment-with-broken-MIME).

#### FORK_CHECKLIST + DEMO.md narrative (POL-05) — DELEGATED

Sensible default for FORK_CHECKLIST (replacing the 4 Phase-8 TODO markers):
- §2 verify line: enumerate the exact env vars the BEND-08 prod-secret guard checks (already documented in `app/settings.py`).
- §3 tables-to-truncate: `admin_users` (optional), `conversations`, `turns`, `tool_calls`, `run_items`, `chatkit_threads`, `chatkit_items`, `chatkit_attachments`, `agent_configs`, plus CRM-side `customers`, `orders`, `order_items`, `returns`, `products` if CRM is kept on fork.
- §5 theme-token paths: `services/user-frontend/src/index.css` + Tailwind config + `services/admin-frontend/src/index.css` + Tailwind config + the lucide accent-colour values.
- Add a Grafana ops callout: forks rotate `GRAFANA_ADMIN_PASSWORD` + decide on dashboard scope (the demo dashboard's by-agent panels work as-is for multi-agent forks).

Sensible default for `docs/DEMO.md`: 3-5 minute walkthrough script targeting a sales-engineer (not the technical CTO). Narrative shape:
1. (~30s) "Here's the user side — Ukrainian chat customer asks about a product."
2. (~60s) Walk through buy → status check → cancel a non-existent order (deviation #1: handled gracefully).
3. (~30s) Hop to admin panel — show Conversations list, click into the live conversation, expand a turn to show tool-call metadata + token usage.
4. (~30s) Pop the Grafana tab — show the populated dashboard, point at the ops row, mention "forks add the by-agent dimension on day one".
5. (~30s) Wrap: "Here's the FORK_CHECKLIST.md — one hour of work to go from demo to commercial deployment."

One-line callout in DEMO.md that the demo is mono-agent today; multi-agent is fork-time choice.

### Other Claude-handled Phase 8 specifics

- **CRM `/metrics`:** Add `prometheus-fastapi-instrumentator` to CRM `pyproject.toml`; mount the stock HTTP collector. TOOL-01 explicitly covers both backend AND CRM. Custom collectors on the CRM side are out of scope for v1 — stock HTTP is sufficient for the per-service uptime + 4xx/5xx panels.
- **Obs stack default-on in `make demo`:** Yes — SC#1 explicitly requires "a Grafana dashboard with meaningful panels" as part of `make demo`. No flag-gating. `make grafana` opens the URL in a browser per TOOL-05.
- **`--workers 1` posture in demo profile:** Stays at 1. BEND-07 is locked; the in-process ConversationBus is single-worker (Pitfall #3). Documented swap path to Redis pub/sub via ConversationBusProtocol (D-39 Phase 6).
- **Image-size ceilings:** Same as Phase 1 baseline — backend/crm ≤250MB, FE ≤80MB. Current images are well under (52MB backend, 20MB FE per Phase 1 D-04); Phase 8 hardening shouldn't regress.
- **Compose profile shape:** Keep the existing two-file pattern (`docker-compose.yml` + `docker-compose.override.yml`) rather than migrate to Compose `profiles:` keyword. Already validated through 7 phases of demo + dev cycles (D-05 LOCKED Phase 1).

### Folded Todos

None — no pending todos matched Phase 8 in the cross-reference scan.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project anchors
- `.planning/PROJECT.md` — Project context, requirements buckets, key decisions.
- `.planning/REQUIREMENTS.md` — Full Phase 8 requirement IDs (TOOL-01..05, DEPL-01..04, TEST-01..05, POL-01..05, FOUND-03).
- `.planning/ROADMAP.md` §"Phase 8" — Goal, depends_on, success criteria (5), guardrails, UI hint, plans-TBD note.
- `.planning/STATE.md` — Current position; HUMAN-UAT outstanding for 7.3 + 7.4.

### Research artifacts
- `.planning/research/STACK.md` — Grafana provisioning convention; polyfactory for seed data; pytest-recording/vcrpy for cassette layer; MSW for FE; pytest-playwright 0.7.2 + playwright 1.59.0.
- `.planning/research/ARCHITECTURE.md` — Service boundaries; in-process ConversationBus rationale; single-worker pin.
- `.planning/research/PITFALLS.md` §16 (fragile demo features), §17 (fake seed), §18 (Grafana cold-start), §19 (LLM mocking strategy), §20 (Playwright streaming flakes), §22 (Makefile-as-orchestrator), §26 (demo-vs-prod posture).
- `.planning/research/FEATURES.md`, `.planning/research/SUMMARY.md` — Broader project context.

### ADRs & convention docs
- `docs/adr/0001-org-id-convention.md` — `org_id` invariant (every read/write filtered).
- `docs/branching.md` — Trunk policy.
- `docs/testing/llm-mocking.md` — Phase 1 placeholder; Phase 8 expands.

### Phase 1 baseline (don't regress)
- `Makefile` — 33 documented targets; `make help` discoverable; `make test-integration` + `make e2e` are stub echoes Phase 8 fills.
- `docker-compose.yml` (production shape; loaded by `make demo` with explicit `-f`).
- `docker-compose.override.yml` (dev auto-merge; loaded by `make dev`).
- `services/{backend,crm,user-frontend,admin-frontend}/Dockerfile` — already multi-stage.
- `infra/postgres/init.sql` — dual-DB bootstrap script (CRM + crm_test).
- `infra/README.md` — Forward-pointer to `infra/prometheus/` + `infra/grafana/provisioning/` paths Phase 8 creates.
- `FORK_CHECKLIST.md` — 4 Phase-8 TODO markers + 1 Phase-7 TODO marker (theme tokens).
- `.env.example` — `[Phase 8]` group already exists with `GRAFANA_ADMIN_PASSWORD`.

### Backend observability + seed surfaces
- `services/backend/app/obs/metrics.py` — Existing Prometheus collectors (Instrumentator stock HTTP + 9 custom: `ai_turn_duration_seconds`, `ai_tool_call_duration_seconds`, `db_pool_in_use`, `phase74_*` x5, identity-guard counter).
- `services/backend/app/settings.py` — BEND-08 prod-secret guard at L150; refuses dev defaults under `ENVIRONMENT=production`.
- `services/backend/app/seed/` — `admin.py` + `run.py` (admin + agents seeders); Phase 8 adds `conversations.py` (or similar) for POL-01/02.
- `services/backend/app/pubsub/bus.py` — ConversationBusProtocol surface (Phase 6 D-39); single-worker pin reason.
- `services/backend/app/agents/seed.py` — Seeded agent configs (mono-agent post-quick-260517-i8g).
- `services/crm/app/main.py` — No `/metrics` mount yet; TOOL-01 adds it.
- `services/crm/seed/products.json` — Curated maslotom-shape catalog (132 products); reused for conversation seed.

### Frontend polish surfaces
- `services/user-frontend/src/components/ChatKitErrorFallback.tsx` — Existing ChatKit error UI fallback (POL-04 baseline).
- `services/user-frontend/src/App.tsx` — `handleSessionError` + pre-chat retry path (POL-03 baseline).
- `services/admin-frontend/src/` — 40 skeleton/loading hits (POL-03 admin coverage is mature).

### Reference data
- `api_products_maslotom.py` (repo root) — Original parser; reference for CRM seed data shape (already consumed Phase 2).
- `products.json` (repo root) — Parser output; reference for CRM seed.

### Outstanding HUMAN-UAT carryovers (review during Phase 8)
- `.planning/phases/07.3-user-identity-architecture-search-products-spec-change-inser/07.3-HUMAN-UAT.md` — 4 visual items pending.
- `.planning/phases/07.4-full-agent-run-history-context-preservation-inserted/07.4-HUMAN-UAT.md` — live-LLM 2-turn replay + Docker alembic idempotency pending.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets

- **Backend Prometheus surface** — `services/backend/app/obs/metrics.py` already exposes `/metrics` with prometheus-fastapi-instrumentator + 9 custom collectors. Phase 8 reuses these directly for the Grafana dashboard's Latency/Tool-usage panels. **CRM is the missing leg** — needs the same Instrumentator mount.
- **ConversationBus + PersistRunHooks** — Phase 5/6 surface is the source of truth for Turn / ToolCall / run_items rows. The conversation seed (POL-01) reuses the same models (`app.persistence.models`); if seed runs through `MOCK_LLM=1` + real `Runner.run_streamed`, persistence is exercised end-to-end.
- **`services/backend/app/seed/` framework** — `run.py` orchestrates admin + agents seeders; `make seed` chains them. POL-01 adds a `conversations.py` (or `demo_conversations.py`) seeder following the same idempotent-upsert pattern.
- **CRM seed pipeline** — `services/crm/seed/products.json` + `make seed-crm` already produces 132 products / 18 customers / 55 orders / 105 items / 2 returns. POL-01 conversations reference these as tool-call subjects.
- **Existing Makefile structure** — Sectioned `##@` headers (`@@ Data`, `@@ Tests`, etc.); 33 documented targets. New targets (`make grafana`, `make sync-deps`, `make test-integration`, `make e2e`) slot into existing sections.
- **ChatKit error UI** — `services/user-frontend/src/components/ChatKitErrorFallback.tsx` is the POL-04 baseline; POL-04 extends it (or wraps `ChatKitPanel`'s `onError` more thoroughly).
- **Skeleton patterns** — Admin FE already has 40 `Skeleton`/`isLoading`/`isPending` instances; user FE has 0. POL-03 work concentrates on user FE.
- **`.env.example` Phase-8 group** — `GRAFANA_ADMIN_PASSWORD` already declared (L68-71); Phase 8 adds `PROMETHEUS_RETENTION` (or equivalent) to the same block.

### Established Patterns

- **Single-worker uvicorn (BEND-07 + D-39).** In-process ConversationBus is single-worker; Redis pub/sub swap path is documented. Phase 8 demo profile preserves `--workers 1`. ConversationBusProtocol surface guarantees swap-readiness.
- **Two-file Compose pattern (D-05 Phase 1).** `make demo` uses `docker compose -f docker-compose.yml` (skips override). `make dev` uses bare `docker compose` (auto-merges override). Phase 8 keeps this — does NOT migrate to Compose `profiles:` keyword.
- **Test-inside-container.** `make test-backend` execs into the backend container; tests use the dev-extra-installed venv. Phase 8 integration tests follow the same shape (real Postgres + real CRM via the docker-compose network).
- **`org_id` filtering invariant (ADR 0001).** Every repo SELECT/UPDATE/DELETE goes through filtered fetch. Seed-side conversations carry the canonical `SINGLE_TENANT_ORG_ID`.
- **Layered LLM mocking precedent.** Phase 5 PersistRunHooks tests already mock at the SDK boundary; Phase 4 `chatkit.types` discriminated-union deserialization uses a cached TypeAdapter. Phase 8 cassette layer wraps over these without retrofit.
- **Pre-commit guardrails (FOUND-05).** Ruff + Prettier + ESLint + gitleaks + `Runner.run_sync` ban. Phase 8 cassette commits must clear the gitleaks check (Authorization redacted before commit).
- **Demo / dev / commercial fork posture trio.** PROJECT.md frames everything as fork-friendly; FORK_CHECKLIST.md is the load-bearing artifact; BEND-08 prod-secret guard is the runtime enforcement.

### Integration Points

- **`docker-compose.yml`** — New `prometheus` + `grafana` services land in the `services:` block; both join the `data` network (per WR-08 two-network topology). `make demo` includes them by default.
- **`docker-compose.override.yml`** — Add `./services/backend/alembic:/app/alembic` + `./services/crm/alembic:/app/alembic` bind-mounts (D-04 papercut #1 fix).
- **`Makefile`** — Fill `test-integration` body (testcontainers or compose-spun-up Postgres + CRM); fill `e2e` body (Playwright); add `make grafana` (TOOL-05); add `make sync-deps` (D-04 papercut #2 workaround); ensure `make test` aggregates everything offline.
- **`infra/prometheus/`** — NEW. `prometheus.yml` scrape config + any rule files.
- **`infra/grafana/provisioning/`** — NEW. Datasource YAML + dashboard JSON (the by-agent / by-route / by-tool dashboard).
- **`infra/grafana/dashboards/`** — NEW. Committed dashboard JSON (version-controlled).
- **`services/crm/app/main.py`** — Mount Instrumentator + `/metrics`. Mirrors `services/backend/app/main.py:198`.
- **`services/crm/pyproject.toml`** — Add `prometheus-fastapi-instrumentator` to dependencies.
- **`services/backend/pyproject.toml`** — Add `polyfactory` (POL-01/02 seed) + `pytest-recording`/`vcrpy` (TEST-05 cassette layer) under `dev` extra.
- **`services/backend/app/seed/conversations.py`** — NEW. Idempotent demo-conversation seeder. Locale = uk_UA; faker-driven names; planted outliers.
- **`services/backend/app/main.py` or settings** — Add `MOCK_LLM=1` env-mode switch that swaps `Runner.run_streamed` for a deterministic-pacing fake. Used by Playwright + seed.
- **`services/user-frontend/src/`** — POL-03 skeleton additions; POL-04 onError polish.
- **`FORK_CHECKLIST.md`** — Replace the 4 Phase-8 TODOs; add a Grafana ops callout.
- **`docs/DEMO.md`** — NEW. 3-5 minute walkthrough script (Ukrainian mono-agent narrative).
- **`docs/DOCKER-TROUBLESHOOTING.md`** — NEW. Both docker papercuts + workarounds.
- **`docs/DEMO-DEVIATIONS.md`** — NEW. Manual deviation-test checklist for non-builder.
- **`docs/testing/llm-mocking.md`** — EXPAND. Phase 1 placeholder becomes the canonical layered-strategy doc.
- **`.env.example`** — Extend `[Phase 8]` block with any new vars (e.g., `MOCK_LLM`, Prometheus retention).
- **`tests/` (repo root) or `e2e/`** — Playwright suite location. Stack file recommends pytest-playwright in `e2e/`.

</code_context>

<specifics>
## Specific Ideas

- **Demo persona is Ukrainian + mono-agent.** Seed locale (`uk_UA` faker), DEMO.md narrative, sample tool-call flows all reflect this. Commercial forks re-enabling multi-agent get a one-line callout in DEMO.md ("Forks enable multi-agent handoff via seeded `agent_configs`") and a fully-populated by-agent Grafana view immediately.
- **Grafana panel set is admin-mirror PLUS ops.** ~9-11 panels total; sales-engineer sees "your team's metrics + my ops team's metrics in one tab."
- **Default dashboard time range is Last 7d.** Tight enough for a screenshot, dense enough that demo viewers see populated charts; seed window is 30d so the time-range click expands gracefully.
- **`noValue` configured per panel** with custom empty-state messages tuned to the domain ("No conversations in this window — try the demo flow" or similar). Pitfall #18 mitigation.
- **Both docker papercuts get code fixes in DEPL-04.** Alembic-versions bind-mount is a 1-line override edit; macOS overlay-fs race gets a `make sync-deps` wrapper if root-cause is unfixable. `docs/DOCKER-TROUBLESHOOTING.md` carries both workarounds for fork operators.
- **Cassette layer is surgical, not exhaustive.** Only the 2-3 places where schema drift would silently break (`Runner.run_streamed` post-mono-agent shape; OpenAI `/v1/models` discovery; ChatKit attachment-create response shape). Heavy unit-mock layer stays the default.
- **`MOCK_LLM=1` env-mode does double duty:** Playwright streaming-pacing tests (Pitfall #20) AND demo conversation seed (POL-01/02, Pitfall #17). Single deterministic-delta backend mode serves both.

</specifics>

<deferred>
## Deferred Ideas

- **Synthetic Prometheus pre-population at seed time** — Considered for cold-start ops-row visuals (Pitfall #18 mentions it). Deferred: real activity fills the histo within ~60s; not worth the seed-script complexity for v1.
- **Loki for log aggregation in Grafana** — STACK.md lists it as optional. Deferred to v1.1 / per-fork concern; stdout + `docker logs` is sufficient for v1 demo.
- **Postgres LISTEN/NOTIFY or Redis pub/sub swap for ConversationBus** — Documented swap path (D-39); not exercised in v1.
- **CI pipeline (GitHub Actions)** — Explicit OOS per PROJECT.md; per-fork concern.
- **Per-tenant rate limits** — OOS per PROJECT.md / FOUND-06 single-tenant scaffold; FORK_CHECKLIST callout exists.
- **CRM custom Prometheus collectors** — Stock HTTP via Instrumentator is sufficient for v1 panels; CRM-specific collectors deferred to forks that need them.
- **Compose `profiles:` keyword migration** — D-05 LOCKED on the two-file pattern; not revisiting in v1.
- **Pre-populating admin / agent_configs as multi-agent at seed time** — Mono-agent post-quick-260517-i8g is the demo today; forks reseed to enable multi-agent.

</deferred>

---

*Phase: 8-Observability Tooling, Containerisation & Demo Hardening*
*Context gathered: 2026-05-18*
