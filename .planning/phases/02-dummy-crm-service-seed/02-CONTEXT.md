# Phase 2: Dummy CRM Service + Seed - Context

**Gathered:** 2026-05-02
**Status:** Ready for planning

<domain>
## Phase Boundary

A standalone FastAPI CRM service at `services/crm/` (extending the Phase 1 stub):

- Owns its own Postgres database (`agentkit_crm`) — separate from the backend's `agentkit` DB. Per `.env.example` Phase 1 calcification (`CRM_DATABASE_URL` points at `${POSTGRES_DB}_crm`). STACK.md's "schema isolation" suggestion is superseded.
- Owns its own Alembic migration history. No shared SQLAlchemy `Base` with the backend (Pitfall #14). Pitfall #9 mitigations applied at first migration: `NullPool` in `env.py`, `%`-escape on URL, explicit model imports asserting `len(target_metadata.tables) > 0`, run out-of-process from Make targets.
- Exposes a REST surface under `/api/{resource}` plural for Catalog (Products), Orders, Returns. **No `/faqs` endpoint** — explicit user removal.
- Serves product images at `/api/images/{slug}.{ext}` from a runtime image directory.
- Reachable from the backend over the docker-compose network only (`crm:8000`); host port `localhost:8001` is dev convenience and is not part of the demo profile's external attack surface.
- Seeded deterministically via two separate Make targets:
  - `make refresh-catalog` — adapts `api_products_maslotom.py`, hits maslotom.com live, discards prior `seed/products.json` + `seed/images/`, writes fresh CRM-shape JSON + downloads product images locally.
  - `make seed-crm` — wipes-and-reseeds the DB from the fixture; generates Customers + Orders + Returns using `faker` with a fixed seed.
- Architectural seam verified by the success criterion: deleting `services/crm/` leaves the rest of the scaffold buildable.

**Out of scope for Phase 2** (covered elsewhere):
- Backend HTTP client to CRM (`services/backend/app/crm/client.py`) — Phase 5 (when agent tools land)
- Live parser as a runtime endpoint — kept as a Make-only one-shot maintenance target
- CRM `/metrics` Prometheus collectors — Phase 8 (TOOL-01)
- Image format optimisation (thumbnails, resize, CDN) — fork-time concern; Phase 8 if needed
- Returns workflow depth (per-item returns, refund tracking) — out of v1
- Customer authentication on CRM endpoints — intentionally open; reachable only over docker network

**Project-spec change (user-directed):** Remove `/faqs` from Phase 2 and project spec. Concretely:
1. **REQUIREMENTS.md:** delete CRM-06.
2. **ROADMAP.md Phase 2 SC4:** drop the `/faqs` reference; reword to "...catalog / orders / returns endpoints..." (drop "/faqs / FAQs").
3. **ROADMAP.md Phase 5 §AI-03:** drop "faqs" from the Returns/Cancel agent's tool subset — agent now grounds policy via its system-prompt instructions (admin-editable in Phase 7 AGNT-03).
4. **REQUIREMENTS.md AI-03:** same edit.
5. **PROJECT.md:** if any FAQ mention exists, remove. (Spot-check in `Active` requirements section — no direct mention; safe.)
6. **research/ARCHITECTURE.md:** §6.2 currently does NOT list a `/faqs` row in the REST table — already consistent. No edit needed there.

These edits are **not done by this workflow**. The planner (or a small precursor patch) applies them at Phase 2 plan time. The CRM build itself simply omits `/faqs`.

</domain>

<decisions>
## Implementation Decisions

### REST surface naming and shape

- **D-01:** **URL shape is `/api/{resource}` plural**, action-style write endpoints. Locks Phase 5 tool URLs.
  - `GET /api/products` — list with filters/pagination (see D-03)
  - `GET /api/products/{slug}` — by natural key (parser `url`)
  - `POST /api/orders` — place order (body: `{customer_id|customer_email, items: [{product_slug, quantity}]}`)
  - `GET /api/orders/{id}` — order detail (status, items, totals)
  - `GET /api/orders?customer_id=` and/or `?customer_name=` — list-by-customer
  - `POST /api/orders/{id}/cancel` — action-style cancel (matches ARCHITECTURE.md §6.2)
  - `POST /api/returns` — create return (body: `{order_id, reason}`)
  - `GET /api/returns/{id}` — return detail
  - `GET /api/customers/{id}` — read-only (Phase 7 admin conversation-info card may reference)
  - `GET /api/images/{slug}.{ext}` — product image served from runtime dir
  - `GET /health` and `GET /ready` — already in Phase 1 stub; Phase 2's `/ready` probes CRM Postgres
  - **No `/faqs`** — explicitly removed per user direction.

- **D-02:** **Customer is an explicit entity.** Schema:
  ```python
  class Customer(Base):
      id: UUID
      name: str                       # faker-generated, Ukrainian-flavoured
      email: str (unique)             # faker.email()
      created_at: datetime
      org_id: UUID                    # FOUND-06 ADR
  ```
  Order schema gains `customer_id: FK → customer.id` plus denormalised `customer_name: str` and `customer_email: str` snapshots so admin display survives Customer renames. `list_orders_for_customer(name)` (Phase 5 tool) does case-insensitive ILIKE against denormalised `Order.customer_name`.

- **D-03:** **`/api/products` filtering is "Practical"**: `q` (free-text ILIKE against name + composition + kbju), `in_stock` (bool), `min_price_cents` (int), `max_price_cents` (int), `limit` (default 20), `offset` (default 0). Returns paginated list `{items: [...], total: N, limit, offset}`. Phase 5 Catalog Q&A agent's tool surface mirrors these as concrete-typed Pydantic fields (Pitfall #5: `extra='forbid'`, no `Dict[str, Any]`).

### Seed approach

- **D-04:** **Two-step Make targets** (separate parse and load):
  - `make refresh-catalog`:
    1. Runs adapted parser against live maslotom.com.
    2. **Discards** prior `services/crm/seed/products.json` and `services/crm/seed/images/`.
    3. Writes fresh CRM-shape `services/crm/seed/products.json` (NOT Django fixture format — drops the Django `model`/`pk`/`fields` envelope from `api_products_maslotom.py`).
    4. Downloads each product's primary image to `services/crm/seed/images/{slug}.{ext}`.
    5. Both fixture JSON and downloaded images are committed to the repo so `make demo` works fully offline.
  - `make seed-crm`:
    1. **Wipes-and-reseeds** — TRUNCATEs `returns`, `order_items`, `orders`, `customers`, `products` in FK order.
    2. Reads `services/crm/seed/products.json` and inserts Products via SQLAlchemy.
    3. Copies `services/crm/seed/images/` into a runtime directory (e.g. `/app/runtime_images/` or a Docker volume) served at `/api/images/{slug}.{ext}` via FastAPI `StaticFiles`.
    4. Generates Customers, Orders, OrderItems, Returns via faker (see D-06).
    5. `make seed` (already exists at root) calls `seed-crm` then `seed-admin` (Phase 3).

- **D-05:** **Products source = adapted parser hitting live maslotom.com.**
  - The original `api_products_maslotom.py` at the repo root remains **read-only reference** (Phase 1 specifics; CLAUDE.md "Reference parser informs the dummy CRM").
  - An **adapted copy** lives at `services/crm/scripts/parse_maslotom.py`. Differences from the original:
    - Drops the Django fixture wrapper (`{"model": ..., "pk": ..., "fields": ...}`); writes plain CRM-shape rows.
    - Adds image download (`requests.get(image_url, stream=True)` → `services/crm/seed/images/{slug}.{ext}`).
    - Output JSON keys map directly to `Product` columns: `slug` (= parser `url` extracted from full path), `name`, `kbju`, `volume`, `composition`, `price_cents` (parser `price` × 100), `discount_cents` (parser `discount` × 100, nullable), `in_stock` (derived from `stock_status`), `image_filename` (relative path).
    - Sync HTTP via `requests` is fine — this is a one-shot maintenance target, not a runtime hot path. No async rewrite needed.
  - The adapted parser is **deletable on fork** — fork-checklist §1 already calls out replacing `services/crm/`.

- **D-06:** **Customers + Orders + Returns generated via faker with fixed seed.**
  - `Faker.seed_instance(42)` (or equivalent fixed value) → deterministic output. ROADMAP SC1 ("same seed run → same data") satisfied by hashing seed counter.
  - **~15-20 Customers**: Ukrainian-flavoured names (`Faker(['uk_UA'])`), `faker.email()`, varied `created_at`.
  - **50+ Orders** distributed across last 30 days, **business-hours clustered** (Mon-Fri 9:00-19:00 UTC+2, lighter weekends), each with 1-4 OrderItems sampled from parsed Products. Status distribution: ~10% `pending`, ~25% `confirmed`, ~50% `shipped`, ~5% `cancelled`. 1-2 deliberate outliers (a 3-week-old `shipped` order; a same-day `cancelled` order) for Pitfall #17 demo polish.
  - **~10% of `shipped` Orders have linked Returns** (~5 returns total). `Return.status` enum: `opened`, `approved`, `rejected`, `resolved`. Reasons sampled from a curated list.
  - All entities carry the single-tenant `org_id` per FOUND-06 ADR.
  - Determinism is verifiable: a smoke test running `make seed-crm` twice and diffing row hashes (or `pg_dump --data-only`) must produce zero diff.

- **D-07:** **`make seed-crm` wipes-and-reseeds on every run.**
  - TRUNCATE order in FK dependency: `returns`, `order_items`, `orders`, `customers`, `products` (children before parents).
  - Predictable reset for demo runs and dev iteration.
  - Optional `--no-truncate` CLI flag may be added later if dev-time additive seeding is needed; not required for Phase 2.

### Claude's Discretion

The user did not select these gray areas — researcher and planner pick concrete details aligned with the locked decisions above.

- **D-08 (delegated):** **Cancel-endpoint shape.** Use action-style `POST /api/orders/{id}/cancel` per ARCHITECTURE.md §6.2 — clean 1:1 with Phase 5 `cancel_order(order_id)` tool. Returns 409 if order is already `cancelled` or `shipped` (status guard).
- **D-09 (delegated):** **Returns lifecycle depth.** Per-order returns in v1 (one Return row per Order, not per OrderItem). Status enum `{opened, approved, rejected, resolved}`. `POST /api/returns` creates with status=`opened`. Admin/dashboard transitions (Phase 7) are out of scope; v1 leaves transitions manual via DB or admin REST in Phase 6.
- **D-10 (delegated):** **Pagination shape.** Offset/limit with `total` count in response envelope. Cursor pagination is overkill for ≤100 product fixture; matches `/api/orders` and `/api/returns` listing too.
- **D-11 (delegated):** **CRM auth posture.** Open (no auth) — reachable only over the `data` Compose network in the demo profile. Already documented in ARCHITECTURE.md §6.2. Fork-checklist §1 calls out adding auth on swap. Host port 8001 is dev-only convenience.
- **D-12 (delegated):** **Original parser fate.** Keep `api_products_maslotom.py` at repo root, **read-only** (per Phase 1 specifics line 134; CLAUDE.md "Reference parser informs the dummy CRM"). The adapted `services/crm/scripts/parse_maslotom.py` is the working copy. Fork-checklist §1 already calls out deleting both on commercial swap.
- **D-13 (delegated):** **Image storage at runtime.** FastAPI `StaticFiles` mount at `/api/images/` from a runtime directory. Two acceptable shapes — planner picks:
  - (a) `seed-crm` copies `services/crm/seed/images/` → `/app/runtime_images/` at startup or seed time; FastAPI serves from `/app/runtime_images/`.
  - (b) Docker volume `crm_images:/app/runtime_images` populated by `seed-crm`; survives container restart but not `docker compose down -v`.
  - Either way: image filenames are `{slug}.{ext}` to make `/api/images/{slug}.{ext}` deterministic.
- **D-14 (delegated):** **`infra/postgres/init.sql`.** Create both `agentkit` and `agentkit_crm` databases on first Postgres boot (mounted at `/docker-entrypoint-initdb.d/init.sql`). Phase 2 introduces this file; Phase 3 backend reads `BACKEND_DATABASE_URL` against `agentkit`. ARCHITECTURE.md §infra already references `infra/postgres/init.sql`.
- **D-15 (delegated):** **Test posture.** pytest + httpx `AsyncClient` against an in-process FastAPI app. Use a Postgres testcontainer or a separate `agentkit_crm_test` database for integration tests. Unit tests for parser shape and fixture loader. Conform to existing `tests/conftest.py` placeholder pattern.
- **D-16 (delegated):** **Parser rate-limit and failure handling.** The original `api_products_maslotom.py` already has `sleep(1)` between category fetches and `sleep(0.5)` between product fetches — keep this. On HTTP 429 / 5xx, log warning and skip the failing product (don't fail the whole refresh). Document expected runtime (~minutes for ~50 products) in `services/crm/scripts/README.md`.

### Folded Todos
None — no pending todos matched this phase.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level (must-read)
- `.planning/PROJECT.md` — Locked stack, key decisions, conventions, out-of-scope
- `.planning/REQUIREMENTS.md` — Phase 2 maps to: **CRM-01, CRM-02, CRM-03, CRM-04, CRM-05, CRM-07, CRM-08**. **CRM-06 (FAQs) is removed by user direction; planner applies the REQUIREMENTS.md edit.**
- `.planning/ROADMAP.md` §"Phase 2: Dummy CRM Service + Seed" — Goal, success criteria (5; SC4 needs "/faqs" removed by planner), guardrails referencing PITFALLS #9, #14, #17
- `CLAUDE.md` — Convention summary; the "Conventions" section is authoritative ("Dummy CRM lives in its own Postgres schema with its own `Base` and its own Alembic. Coupling is HTTP-only via `function_tool`s in a deletable `crm_tools/` module.")

### Stack & architecture (must-read for planner)
- `.planning/research/STACK.md` §"Core Technologies — Dummy CRM API" — Stack pins: Python 3.13, FastAPI 0.136, SQLAlchemy 2.0.49 async, asyncpg 0.31, Alembic 1.18.4, faker, polyfactory (test-data); §"Containerisation" Dockerfile templates already shipped in Phase 1.
- `.planning/research/ARCHITECTURE.md` §6 "CRM ↔ Backend Contract":
  - §6.1 — CRM data model derived from `api_products_maslotom.py` (Product / Order / OrderItem / Return shapes)
  - §6.2 — REST surface (the `/api/{resource}` shape D-01 locks; **`/api/faqs` is NOT in this table**, so removal is consistent)
  - §6.3 — Seeding strategy (mirrored by D-04..D-07)
- `.planning/research/PITFALLS.md`:
  - **#9** Alembic async migration setup — explicit model imports, `NullPool`, `%`-escape, run out-of-process. **First migration in this project lands here.**
  - **#14** CRM coupled into backend — separate Base, separate Alembic, separate database; verified by "delete `services/crm/`" smoke test (Phase 2 SC5).
  - **#17** Fake-looking seed — D-06's realistic clustering + status mix + outliers directly mitigates.
- `.planning/research/SUMMARY.md` — Cross-cutting research synthesis
- `.planning/research/FEATURES.md` — Feature matrix (FAQ row to be removed by planner during REQUIREMENTS edit)

### Phase 1 carry-forward (locked)
- `.planning/phases/01-foundation-build-harness/01-CONTEXT.md` — Locked Phase 1 decisions (D-01..D-14). Phase 2 inherits: D-02 service-stub-shape (Phase 1 minimal `/health` + `/ready`; Phase 2 extends `/ready` to probe CRM Postgres); D-04 production-shape Dockerfile (already shipped); D-07 hyphenated `<action>-<service>` Make-target naming (Phase 2 adds `make refresh-catalog`, `make migrate-crm`, `make seed-crm`); D-08 container-as-canonical-execution; D-12 `org_id` ADR.
- `.planning/phases/01-foundation-build-harness/01-VERIFICATION.md` — 16/16 acceptance criteria green
- `.planning/phases/01-foundation-build-harness/deferred-items.md` — DEF-01-01 (`make dev` requires `uv` in runtime); Phase 2 work runs against `make demo` (not `make dev`) until DEF-01-01 is resolved in Phase 8.

### Conventions and operational context
- `docs/adr/0001-org-id-convention.md` — **`org_id` column shape** (`Mapped[uuid.UUID]` with index, single-tenant default, migration pattern). Every Phase 2 model carries it.
- `FORK_CHECKLIST.md` §1 "Replace dummy CRM" — Phase 2 should ensure the seam is clean enough for the checklist's "delete `services/crm/`" instruction to actually work.
- `docs/testing/llm-mocking.md` — Phase 1 strategy doc; not applicable to Phase 2 (no LLM in CRM).
- `docs/branching.md` — Phase 1 trunk policy; Phase 2 work follows.

### Reference material (read-only — do not modify)
- `PROJECT_KICKOFF.md` (repo root) — Original kickoff brief; "Reference parser informs the dummy CRM" rationale.
- `api_products_maslotom.py` (repo root) — **Reference parser**, kept untouched. The adapted runnable copy lives at `services/crm/scripts/parse_maslotom.py` per D-05. Field mapping crib (parser → CRM):

  > **Crib correction (2026-05-02):** RESEARCH live-API verification corrected three rows below — `price` is a string-with-suffix (not a number), `stock_status` is a descriptive string (not a literal `"in_stock"`), and `image` URLs may have chained extensions. See RESEARCH §"Adapted Parser" Deltas 3/4/5 for the verified evidence and the regex.

  | Parser field | CRM column | Notes |
  |---|---|---|
  | `url` (full path) | `Product.slug` | Last path segment, unique key |
  | `name` | `Product.name` | Cyrillic OK |
  | `kbju` | `Product.kbju` | HTML-stripped per parser |
  | `volume` | `Product.volume` | parser already derives from options + weight |
  | `composition` | `Product.composition` | HTML-stripped |
  | `price` | `Product.price_cents` | STRING with " грн" suffix (e.g. `'80 грн'`); regex-extract digits, then × 100 to store as int. [VERIFIED: live curl maslotom.com/api 2026-05-02] |
  | `discount` (`special`) | `Product.discount_cents` | STRING with " грн" suffix when set, OR Python `False` when no discount; same regex-extract; nullable |
  | `image` (primary) | downloaded → `seed/images/{slug}.{ext}`, `Product.image_filename` references | URLs sometimes have unusual chained extensions like `.jpg.png` — the parser uses `Path(urlparse(url).path).suffix.lower()` which yields the FINAL extension as-is |
  | `stock_status` | `Product.in_stock` | descriptive string (e.g. `"2-3 Days"`, `"In Stock"`, `"Out of Stock"`); phrase-match: contains `"out of stock"` / `"немає"` / `"sold out"` → False, else True (default optimistic for demo). [VERIFIED: live curl maslotom.com/api 2026-05-02] |

### Operational state files
- `.env.example` — Phase 2 connects via `CRM_DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}_crm`. **Phase 2 work activates this** (Phase 1 calcified the line as a comment hint).
- `docker-compose.yml` — `crm` service block already present; Phase 2 adds healthcheck depending on Postgres + initialised DB. Two-network topology (`app` + `data`) keeps CRM away from frontends.
- `docker-compose.override.yml` — dev overlay with bind-mount + hot-reload `command:` for `crm`. Phase 2 work runs primarily against `make demo` until DEF-01-01 is resolved.
- `Makefile` — Phase 1 already has placeholder `migrate-crm` and `seed-crm` targets ("[Phase 1] Placeholder — implementation lands in Phase 2"). Phase 2 fills behaviour. **New target `refresh-catalog` is added by Phase 2** (not present in Phase 1).
- `services/crm/pyproject.toml` — Phase 1 stub deps are `fastapi>=0.136,<0.137`, `uvicorn[standard]`. Phase 2 adds: `sqlalchemy>=2.0,<3`, `asyncpg>=0.31`, `alembic>=1.18,<2`, `pydantic-settings`, `requests` (for parser; sync OK), and `dev` extras `faker`, `polyfactory` (if used), `pytest-asyncio` (already), `httpx` (already).

### Locked decisions (carrying forward — do NOT re-litigate during planning)
- DB isolation = separate database `agentkit_crm` (per `.env.example` Phase 1 calcification — supersedes STACK.md §109 "schema isolation" suggestion)
- No shared SQLAlchemy `Base` with backend (Pitfall #14, CRM-01)
- HTTP-only coupling — backend's CRM client lands in Phase 5; Phase 2 ships only the CRM service
- `org_id` on every persistence model (FOUND-06 ADR)
- Money stored as cents (`int`) — never floats
- Two-network compose topology (`app` + `data`); CRM joins both
- Production-shape multi-stage Dockerfile (Phase 1 D-04 — already shipped)
- Identical-but-duplicated Ruff + mypy lockstep with `.pre-commit-config.yaml` (Phase 1 Pitfall F)
- Container as canonical execution environment (`docker compose exec -T crm uv run …`)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- **`services/crm/app/main.py`** (Phase 1 stub) — `FastAPI(title="AgentKit CRM (Phase 1 stub)")` with `/health` (liveness) and `/ready` (readiness — Phase 2 wires real Postgres probe). Phase 2 adds router registration for `/api/products`, `/api/orders`, `/api/returns`, `/api/customers`, `/api/images`.
- **`services/crm/Dockerfile`** — production-shape multi-stage already includes `uv` in runtime (per Phase 1 CR-01 fix). No changes needed for Phase 2; Alembic and SQLAlchemy resolve via `uv sync --frozen --no-dev`.
- **`services/crm/pyproject.toml`** — Pinned FastAPI 0.136 + uvicorn standard. Phase 2 adds SQLAlchemy 2 + asyncpg + Alembic + pydantic-settings + requests; adds `faker` + `polyfactory` to `dev` extras for seed generation (matches STACK.md).
- **`services/crm/tests/conftest.py`** — placeholder ("Phase 2+ adds real fixtures"). Phase 2 implements: a session-scoped event loop, an `AsyncClient` against the FastAPI app, a Postgres-test fixture (testcontainer or `agentkit_crm_test` DB), and a `seed_db` factory yielding fully-populated CRM state.
- **`services/crm/tests/test_health.py`** — pattern for endpoint smoke tests. Phase 2 mirrors this for `/api/products`, `/api/orders/{id}`, `/api/returns/{id}`, etc.
- **`api_products_maslotom.py`** (repo root) — read-only reference. The adapted copy at `services/crm/scripts/parse_maslotom.py` (D-05) reuses the parser logic with the listed adjustments.

### Established Patterns
- **`/health` (liveness) + `/ready` (readiness)** — pattern set in Phase 1 stub. Phase 2's `/ready` performs `SELECT 1` against the CRM Postgres pool and returns `503` when unreachable.
- **`docker compose exec -T crm uv run <cmd>`** — canonical execution environment for tests, lint, format, Alembic. Phase 2 must keep this working.
- **Identical-but-duplicated Ruff + mypy lockstep** (Phase 1 Pitfall F) — when adding deps, the per-service `pyproject.toml` and root `.pre-commit-config.yaml` must stay in sync. Mypy `[[tool.mypy.overrides]]` block in Phase 1 stub `pyproject.toml` is pre-staged for Phase 2-bound libraries (`asyncpg.*`, `alembic.*`, etc.) that may need `ignore_missing_imports = true`.
- **`org_id` column shape** (ADR 0001) — `org_id: Mapped[uuid.UUID] = mapped_column(default=ORG_ID_SINGLE_TENANT, index=True)`. **First time this ADR is applied** — Phase 2 sets the precedent for Phase 3's backend models.
- **No top-level `packages/shared/`** — CRM Pydantic schemas don't bleed into backend; backend writes its own client schemas in Phase 5 (ARCHITECTURE.md §3.1 `services/backend/app/crm/schemas.py`).
- **`.PHONY` Make targets, hyphenated `<action>-<service>` naming** (Phase 1 D-07) — Phase 2 adds `refresh-catalog` (new), fills in `migrate-crm` and `seed-crm` (placeholders).

### Integration Points
- **`crm:8000` internal / `localhost:8001` external** — already wired in `docker-compose.yml`. Phase 5 backend tools resolve `crm:8000` over the `app` network.
- **Postgres healthcheck (`pg_isready`)** — already wired with `start_period=30s` and `service_healthy` dep on `crm`. Phase 2 adds a CRM-side healthcheck variant in the Dockerfile (already present — `python -c urlopen('/health')`); Phase 2 may upgrade to probe `/ready` once Postgres is wired.
- **`infra/postgres/init.sql`** — **does not exist yet**. Phase 2 introduces this file to create both `agentkit` and `agentkit_crm` databases on first Postgres boot. Mounted at `/docker-entrypoint-initdb.d/init.sql` via `docker-compose.yml` volume.
- **`env_file: .env`** — already wired on the `crm` service. Phase 2 reads `CRM_DATABASE_URL` (constructed from `POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_HOST`/`POSTGRES_PORT`/`POSTGRES_DB`-derived `agentkit_crm`) via `pydantic-settings`. Note: `.env.example` line 20 already shows the expected URL shape.
- **`Makefile` lifecycle entries** — Phase 1's `dev-crm`, `lint-crm`, `fmt-crm`, `test-crm` targets already exist and call into the container. Phase 2 must keep them green — adding deps means the `dev` overlay's `uv run uvicorn` starts cleanly with the new packages.
- **Pre-commit hooks** — Ruff lockstep enforced; new files in `services/crm/app/` and `services/crm/scripts/` must pass `make lint-crm` (Ruff + mypy in container) before commit.

</code_context>

<specifics>
## Specific Ideas

- **User explicitly removed `/faqs`** from Phase 2 and the project spec. Returns/Cancel agent (Phase 5) grounds policy via its system-prompt instructions — admin-editable from Phase 7 AGNT-03. CRM-06, ROADMAP Phase 2 SC4 reference, and Phase 5 AI-03 tool subset all need editing by the planner / a small precursor patch.
- **User explicitly chose live-parser-driven catalog seed** using the existing `api_products_maslotom.py` at repo root. The adapted runnable copy at `services/crm/scripts/parse_maslotom.py` is the working version; the original stays as read-only reference (Phase 1 specifics line 134).
- **User explicitly required product images** in the seed pipeline. The parser must download images locally; the CRM serves them at `/api/images/{slug}.{ext}` so the demo works fully offline once `make refresh-catalog` has been run at least once and the fixture + image dir is committed.
- **User explicitly chose two separate Make targets** — `make refresh-catalog` (parses live, discards prior data) and `make seed-crm` (loads into DB). The seed target wipes-and-reseeds; predictability-by-default, with the option to add `--no-truncate` later if needed.
- **User explicitly chose realistic clustering + status mix** for orders (Pitfall #17 mitigation) — business-hours clustered timestamps, 10/25/50/5/10 status distribution with 1-2 deliberate outliers.
- **User confirmed ARCHITECTURE.md `/api/{resource}` plural URL shape** — the action-style cancel endpoint, explicit Customer entity, and practical filter set (`q + in_stock + price`) match what the Phase 5 Catalog Q&A and Order Lookup agents will likely ask for.

</specifics>

<deferred>
## Deferred Ideas

### From this discussion
- **Live parser as a runtime endpoint** (e.g., `POST /admin/refresh-catalog`) — Phase 2 keeps the parser as a Make-only one-shot maintenance target. Future demo-polish phase could expose a button if useful.
- **Image format optimisation** (WebP conversion, multi-resolution thumbnails, lazy loading) — fork-time concern; Phase 8 polish if needed; out of Phase 2.
- **Real CDN for images** — fork-checklist concern; Phase 2 serves from local disk only.
- **Returns lifecycle depth** — per-item returns, refund tracking, automated transitions, partial returns — out of v1; v2 if business demands.
- **Customer authentication on CRM endpoints** — open by design (docker-network-only); fork-checklist §1 calls out adding auth on swap.
- **Cross-DB joins** between backend's conversation tables and CRM's order tables — explicitly forbidden by Pitfall #14; backend reads order data via HTTP only.
- **Cancel/return webhooks** to backend — out of scope; backend polls or queries on demand via tool calls.

### Implicit deferrals (already mapped in ROADMAP.md)
- Backend HTTP client wrapping CRM (`services/backend/app/crm/client.py` + `schemas.py`) — Phase 5 (when agent tools land)
- CRM `/metrics` Prometheus endpoint — Phase 8 (TOOL-01)
- CRM in Grafana dashboard panels — Phase 8 (TOOL-02, TOOL-03)
- Production posture (auth on CRM, image CDN, real DB) — fork-time / FORK_CHECKLIST.md
- Conversation-driven seed (50+ realistic conversations driving CRM data) — Phase 8 (POL-01)

### Reviewed Todos (not folded)
None — no pending todos matched this phase.

</deferred>

---

*Phase: 02-dummy-crm-service-seed*
*Context gathered: 2026-05-02*
