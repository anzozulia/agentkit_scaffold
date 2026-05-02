# Phase 2: Dummy CRM Service + Seed — Research

**Researched:** 2026-05-02
**Domain:** Standalone FastAPI CRM microservice — SQLAlchemy 2.0 async + asyncpg + Alembic + faker, parser-derived seed, FastAPI StaticFiles for product images, two Make targets (`refresh-catalog`, `seed-crm`), `infra/postgres/init.sql` introduces dual-DB bootstrap.
**Confidence:** HIGH (every package version verified against PyPI on the research date; Alembic async patterns, FastAPI lifespan / StaticFiles patterns, and SQLAlchemy 2.0 `Mapped` enum patterns verified via Context7 against `alembic.sqlalchemy.org`, `fastapi.tiangolo.com`, `docs.sqlalchemy.org/en/20`. Parser image-URL and price-string shape verified by live calls to `maslotom.com/api/index.php` during research.)

## Summary

Phase 2 builds the dummy CRM as the first real application service in the project. Three load-bearing patterns land here for the first time: (1) the **Pitfall #9 Alembic async pattern** — explicit model imports + assertion guard + `NullPool` + `%`-escape + out-of-process Make execution — which sets the precedent the Phase 3 backend will copy; (2) the **Pitfall #14 architectural seam** — separate database, separate `Base`, separate Alembic, no shared imports — verified by the SC5 "delete `services/crm/`" smoke test plus an explicit no-import guard in tests; (3) the **org_id ADR** (FOUND-06) applied for the first time on every persistence model.

Per CONTEXT.md (16 user decisions), the planner does NOT need to re-explore: REST URL shape (D-01 plural `/api/{resource}`), no `/faqs` (user removal), Customer entity (D-02), filter set (D-03), two-step Make targets (D-04), live-parser-driven catalog with image download (D-05), faker with `seed=42` (D-06), wipe-and-reseed (D-07). All "Claude's discretion" items (D-08..D-16) are RESEARCHED below with concrete recommendations, not re-litigated as alternatives.

**Primary recommendation:** Build the CRM in this Wave order — Wave 0 (deps + config + folder skeleton + `infra/postgres/init.sql`) → Wave 1 (models + first Alembic migration with the Pitfall #9 mitigations) → Wave 2 (FastAPI app structure: db.py, dependency wiring, StaticFiles mount, upgraded `/ready`) → Wave 3 (REST routers + Pydantic schemas with `extra='forbid'`) → Wave 4 (adapted parser at `services/crm/scripts/parse_maslotom.py` + commit fixture & images) → Wave 5 (faker seed module + `make seed-crm` target body) → Wave 6 (test suite — endpoints, parser shape, determinism, no-import guard, `delete services/crm/` smoke). Wave 0 must include a "verifier-as-it-goes" task (per Phase 1 learnings: Plan 11's Rule-1 fixes) that asserts each new file actually does what its docstring claims before the next wave starts.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**REST surface naming and shape**
- **D-01:** URL shape is `/api/{resource}` plural, action-style write endpoints. Locks Phase 5 tool URLs.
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

- **D-02:** Customer is an explicit entity. Schema:
  ```python
  class Customer(Base):
      id: UUID
      name: str                       # faker-generated, Ukrainian-flavoured
      email: str (unique)             # faker.email()
      created_at: datetime
      org_id: UUID                    # FOUND-06 ADR
  ```
  Order schema gains `customer_id: FK → customer.id` plus denormalised `customer_name: str` and `customer_email: str` snapshots. `list_orders_for_customer(name)` (Phase 5 tool) does case-insensitive ILIKE against denormalised `Order.customer_name`.

- **D-03:** `/api/products` filtering is "Practical": `q` (free-text ILIKE against name + composition + kbju), `in_stock` (bool), `min_price_cents` (int), `max_price_cents` (int), `limit` (default 20), `offset` (default 0). Returns paginated list `{items: [...], total: N, limit, offset}`. Phase 5 Catalog Q&A agent's tool surface mirrors these as concrete-typed Pydantic fields (Pitfall #5: `extra='forbid'`, no `Dict[str, Any]`).

**Seed approach**
- **D-04:** Two-step Make targets — `make refresh-catalog` (live parse + image download, discards prior data, writes fresh CRM-shape JSON; both fixture and images committed) and `make seed-crm` (wipes-and-reseeds DB, copies images to runtime dir, generates Customers/Orders/Returns via faker).
- **D-05:** Products source = adapted parser hitting live maslotom.com. Original `api_products_maslotom.py` at repo root stays read-only. Adapted copy at `services/crm/scripts/parse_maslotom.py` drops the Django `{model, pk, fields}` wrapper, adds image download, maps fields per crib table.
- **D-06:** Customers + Orders + Returns generated via faker with fixed seed (`Faker.seed_instance(42)`). ~15-20 Customers (Ukrainian names via `Faker(['uk_UA'])`), 50+ Orders distributed across last 30 days business-hours-clustered (Mon-Fri 9-19 UTC+2), status mix ~10/25/50/5/10, 1-2 deliberate outliers, ~5 Returns. All entities carry `org_id`. Determinism verifiable via two-run row-hash diff.
- **D-07:** `make seed-crm` wipes-and-reseeds on every run. TRUNCATE order: `returns`, `order_items`, `orders`, `customers`, `products` (children before parents).

### Claude's Discretion

- **D-08:** Cancel endpoint is action-style `POST /api/orders/{id}/cancel`; returns 409 if order is already `cancelled` or `shipped`.
- **D-09:** Per-order returns in v1 (one Return row per Order). Status enum `{opened, approved, rejected, resolved}`. `POST /api/returns` creates with status=`opened`. Admin transitions out of v1.
- **D-10:** Pagination = offset/limit with `total` count in envelope.
- **D-11:** CRM auth posture = open (no auth); reachable only over `data` Compose network. Host port 8001 is dev-only convenience.
- **D-12:** Original `api_products_maslotom.py` stays read-only at repo root; adapted `services/crm/scripts/parse_maslotom.py` is the working copy.
- **D-13:** Image storage at runtime via FastAPI `StaticFiles` mount at `/api/images/`. Two acceptable shapes — planner picks: (a) `seed-crm` copies `services/crm/seed/images/` → `/app/runtime_images/` at startup or seed time; or (b) Docker volume populated by `seed-crm`. Image filenames are `{slug}.{ext}`.
- **D-14:** `infra/postgres/init.sql` — Phase 2 introduces. Creates both `agentkit` and `agentkit_crm` databases on first Postgres boot. Mounted at `/docker-entrypoint-initdb.d/init.sql`.
- **D-15:** Test posture = pytest + httpx `AsyncClient` against in-process FastAPI app. Use Postgres testcontainer or separate `agentkit_crm_test` DB. Unit tests for parser shape and fixture loader.
- **D-16:** Parser keeps `sleep(1)` / `sleep(0.5)` rate limits. On HTTP 429/5xx, log warning and skip; document expected runtime in `services/crm/scripts/README.md`.

### Deferred Ideas (OUT OF SCOPE)

- Live parser as a runtime endpoint (`POST /admin/refresh-catalog`) — Make-only one-shot maintenance target.
- Image format optimisation (WebP, thumbnails, multi-resolution) — fork-time / Phase 8.
- Real CDN for images — fork-checklist concern.
- Returns lifecycle depth (per-item returns, refund tracking, partial returns, automated transitions) — out of v1.
- Customer authentication on CRM endpoints — open by design; fork-checklist §1.
- Cross-DB joins between backend conversation tables and CRM order tables — explicitly forbidden by Pitfall #14.
- Cancel/return webhooks to backend — out of scope; backend polls via tool calls.
- Backend HTTP client wrapping CRM (`services/backend/app/crm/client.py` + `schemas.py`) — Phase 5.
- CRM `/metrics` Prometheus endpoint — Phase 8 (TOOL-01).
- CRM in Grafana dashboard panels — Phase 8.
- Production posture (auth on CRM, image CDN, real DB) — fork-time.
- Conversation-driven seed (50+ conversations) — Phase 8 (POL-01).

</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| **CRM-01** | Dummy CRM is a separate FastAPI service with its own Postgres database/schema and its own Alembic migrations — never shares `Base.metadata` with the backend | Architectural seam section + no-import guard test (Test Strategy) + `infra/postgres/init.sql` creates `agentkit_crm` separately |
| **CRM-02** | CRM data model is designed around the field shape produced by `api_products_maslotom.py` plus order/return entities derived from it | Domain Model section maps every parser field per the CONTEXT.md crib table; live API check confirmed `image` is an absolute URL string and `price` is a string with " грн" suffix that the adapted parser must strip |
| **CRM-03** | CRM exposes catalog endpoints: list (with filters/pagination), detail, availability check | REST Endpoints section §`/api/products` — D-03 filter set with offset/limit envelope |
| **CRM-04** | CRM exposes order endpoints: list by customer, get by id, place order, cancel order, status/tracking | REST Endpoints section §`/api/orders` — D-08 cancel returns 409 on bad state |
| **CRM-05** | CRM exposes return endpoints: create return, get return status | REST Endpoints section §`/api/returns` — D-09 lifecycle depth |
| **CRM-06** | ~~CRM exposes a `/faqs` endpoint~~ | **REMOVED by user direction.** The planner edits REQUIREMENTS.md, ROADMAP Phase 2 SC4, ROADMAP Phase 5 §AI-03, REQUIREMENTS AI-03 in a precursor patch task. Returns/Cancel agent grounds policy via system-prompt instructions in Phase 5/7. |
| **CRM-07** | A Make target seeds the CRM with realistic data (50+ products + customers + orders distributed across the last 30 days) | Faker Seed Strategy section + Make Targets §`make seed-crm` — D-06 distributions and D-07 wipe-and-reseed |
| **CRM-08** | CRM is reachable from the backend over the docker-compose network and is not exposed externally in the demo profile | docker-compose.yml already wires `crm` on `app + data` networks (Phase 1); D-11 host port 8001 is dev-only; demo profile section in Pitfalls (additive) |

</phase_requirements>

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Product / Customer / Order / Return persistence | API / Backend (CRM) | Database / Storage (Postgres `agentkit_crm`) | CRM service owns the schema; Phase 5 backend ONLY reads via HTTP per Pitfall #14 |
| REST endpoints (`/api/products`, `/orders`, `/returns`, `/customers`) | API / Backend (CRM) | — | Public CRM surface; backend agent tools call these in Phase 5 |
| Product image serving (`/api/images/{slug}.{ext}`) | API / Backend (CRM) | Static files (FastAPI `StaticFiles`) | Local disk is fine for demo; CDN is fork-time concern |
| Database migrations (Alembic) | API / Backend (CRM) | Database / Storage | Separate Alembic history per Pitfall #14 / CLAUDE.md |
| Live catalog refresh (`make refresh-catalog`) | Build tooling (`scripts/parse_maslotom.py`) | External service (maslotom.com) | One-shot maintenance task, not runtime; scripts live outside `app/` |
| Demo seed (`make seed-crm`) | Build tooling (CRM `app/seed/`) | Database / Storage | Read fixture JSON + faker generation; single transactional wipe-and-reseed |
| Dual-DB bootstrap (`infra/postgres/init.sql`) | Database / Storage (Postgres init) | Build tooling | One-time on first volume init; idempotent re-runs are not required (volume reset is the lifecycle) |

## Standard Stack

### Core (runtime — added to `services/crm/pyproject.toml [project] dependencies`)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `fastapi` | `>=0.136,<0.137` | HTTP framework | Already pinned in Phase 1 stub; matches CLAUDE.md and STACK.md |
| `uvicorn[standard]` | `>=0.46,<0.47` | ASGI server | Already pinned in Phase 1 stub |
| `sqlalchemy[asyncio]` | `>=2.0.49,<2.1` | ORM + async session | Locked by STACK.md; `[asyncio]` extra brings `greenlet` needed for async ORM |
| `asyncpg` | `>=0.31,<0.32` | Postgres async driver | Locked by STACK.md; URL shape `postgresql+asyncpg://...` |
| `alembic` | `>=1.18,<2` | DB migrations | Locked by STACK.md; first migration in project lands here |
| `pydantic-settings` | `>=2.5` | `.env` config reading | Project convention: `.env` is the only config source |
| `requests` | `>=2.32,<3` | Sync HTTP for parser | One-shot maintenance script — sync OK per CONTEXT.md D-05; do NOT use httpx (would imply runtime async coupling) |

[VERIFIED: PyPI `pip index versions` 2026-05-02] — `alembic 1.18.4`, `sqlalchemy 2.0.49`, `asyncpg 0.31.0`, `pydantic-settings 2.14.0`, `requests 2.33.1`.

### Supporting (dev — added to `services/crm/pyproject.toml [project.optional-dependencies] dev`)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `faker` | `>=40,<41` | Realistic name/email/timestamp generation | Customers + Returns reasons; Ukrainian locale via `Faker(['uk_UA'])` |
| `polyfactory` | `>=2.22,<4` | Pydantic-aware test factories | Unit tests for endpoints that don't need a real DB row; e.g. validating Pydantic write payloads |
| `pytest` | `>=8` | Test runner | Already in Phase 1 stub |
| `pytest-asyncio` | `>=1.3` | Async test fixtures (mode = `auto`) | Already in Phase 1 stub `[tool.pytest.ini_options]` |
| `httpx` | `>=0.27` | `AsyncClient` for in-process endpoint tests | Already in Phase 1 stub `dev` extras |
| `aiosqlite` | `>=0.20` (optional) | If using SQLite-in-memory for the no-import guard | NOT recommended; use the real `agentkit_crm_test` Postgres DB so `Mapped[uuid.UUID]` and JSONB behaviour matches prod |
| `ruff` | `==0.15.12` | Linter + formatter | EXACT pin (Phase 1 Pitfall F lockstep with `.pre-commit-config.yaml`) |
| `mypy` | `>=1.13` | Type checker | Already in Phase 1 stub |

[VERIFIED: PyPI `pip index versions` 2026-05-02] — `faker 40.15.0`, `polyfactory 3.3.0`, `pytest-asyncio 1.3.0`, `httpx 0.28.1`.

**Mypy override block to add to `services/crm/pyproject.toml`** (asyncpg + Alembic ship without bundled stubs in 2026):

```toml
[[tool.mypy.overrides]]
module = ["asyncpg.*", "alembic.*"]
ignore_missing_imports = true
```

[CITED: PyPI metadata + Phase 1 Pitfall F note in `pyproject.toml`]

### Pre-commit lockstep check

Phase 1 Pitfall F: when adding deps, `.pre-commit-config.yaml` Ruff `rev: v0.15.12` MUST stay in lockstep with `services/crm/pyproject.toml [project.optional-dependencies] dev` `ruff==0.15.12`. **No bump in Phase 2.** If a planner needs a new Ruff rule, both lines move together in the same commit.

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `asyncpg` | `psycopg[async]>=3.2` | psycopg 3 is fine; asyncpg locked by STACK.md and faster on chat-style workloads; no reason to deviate |
| `requests` (parser) | `httpx` (sync mode) | `requests` is the established Python web-scraping default; the original parser uses it; no async needed for one-shot Make target |
| `faker` | `mimesis` | mimesis is faster but no `uk_UA` parity; faker has 80+ locales including Ukrainian — D-06 needs this |
| Postgres testcontainers | Reuse `agentkit_crm_test` DB created by `init.sql` | testcontainers add 5-10s per test session; reusing a test DB is faster and matches what Phase 8 TEST-02 will do |
| FastAPI `StaticFiles` | nginx sidecar | nginx adds a container for ~50 product images — overkill; `StaticFiles` is built-in and uses `os.commonpath` directory-traversal protection [VERIFIED: Context7 `/websites/fastapi_tiangolo` `lookup_path` source] |

### Installation (incremental — added to existing Phase 1 stub `pyproject.toml`)

```bash
# Inside the crm container after editing pyproject.toml + uv.lock:
docker compose exec -T crm uv sync --frozen --extra dev
```

If the dev override hot-reloads on `pyproject.toml` change (it does — see Phase 1 override `command:` which already calls `uv sync --frozen --extra dev`), restart the crm container after the edit.

## Architecture Patterns

### System Architecture Diagram

```
                     ┌──────────────────────────────────────┐
                     │ make refresh-catalog                  │
                     │  (one-shot maintenance target)        │
                     └──────────────┬───────────────────────┘
                                    │ docker compose exec -T crm
                                    ▼
                     ┌──────────────────────────────────────┐
                     │ services/crm/scripts/parse_maslotom.py│
                     │  - GET maslotom.com /api category     │
                     │  - GET maslotom.com /api product      │
                     │  - download images via requests.get   │
                     │    stream=True                         │
                     └────┬───────────────────────────┬─────┘
                          ▼                           ▼
              services/crm/seed/products.json   services/crm/seed/images/
                          │ committed              │ committed
                          │                        │
                          ▼                        ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ make seed-crm                                                           │
│  docker compose exec -T crm uv run python -m app.seed.run               │
│  ├─ TRUNCATE returns, order_items, orders, customers, products          │
│  ├─ load products.json → INSERT Product rows                            │
│  ├─ copy seed/images/ → /app/runtime_images/                            │
│  └─ Faker(['uk_UA']).seed_instance(42); generate Customers/Orders/      │
│     OrderItems/Returns                                                  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ services/crm/  (FastAPI app — port 8000 inside docker, 8001 host)       │
│ ┌──────────────────────────────────────────────────────────────────┐    │
│ │ app/main.py — FastAPI factory + lifespan + StaticFiles mount      │    │
│ │   on startup:  engine = create_async_engine(settings.url)          │    │
│ │   on shutdown: await engine.dispose()                              │    │
│ │   mounted: /api/images/ → /app/runtime_images/  (StaticFiles)     │    │
│ └──────────────┬───────────────────────────────────────────────────┘    │
│                ▼                                                         │
│   ┌────────────────────────┐                                             │
│   │ app/db.py              │                                             │
│   │  async_sessionmaker    │                                             │
│   │  get_session() Depends │                                             │
│   └──────────┬─────────────┘                                             │
│              │                                                           │
│   ┌──────────▼──────────────────────────────────────────────────────┐   │
│   │ app/routers/                                                     │   │
│   │  products.py → GET /api/products(filters), /api/products/{slug}  │   │
│   │  orders.py   → POST /api/orders, GET /api/orders/{id},           │   │
│   │                GET /api/orders?customer_id|customer_name,        │   │
│   │                POST /api/orders/{id}/cancel  ← 409 on bad state │   │
│   │  returns.py  → POST /api/returns, GET /api/returns/{id}          │   │
│   │  customers.py → GET /api/customers/{id}                          │   │
│   │  health.py   → GET /health (liveness), /ready (DB SELECT 1)      │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                              │                                          │
│              ┌───────────────▼───────────────────┐                      │
│              │ app/models/  (SQLAlchemy Mapped)  │                      │
│              │  Product, Customer, Order,        │                      │
│              │  OrderItem, Return                │                      │
│              │  ALL carry org_id (ADR 0001)      │                      │
│              └─────────────────┬─────────────────┘                      │
└────────────────────────────────┼──────────────────────────────────────────┘
                                 │ asyncpg
                                 ▼
              ┌──────────────────────────────────────────┐
              │ Postgres 17 (data network only)          │
              │  ├─ database `agentkit`     (Phase 3)    │
              │  └─ database `agentkit_crm` (Phase 2)    │
              │     created by infra/postgres/init.sql   │
              │     on first volume initialisation       │
              └──────────────────────────────────────────┘
```

### Recommended Project Structure

Phase 2 grows the `services/crm/` tree to:

```
services/crm/
├── pyproject.toml             # Phase 2 adds sqlalchemy, asyncpg, alembic,
│                              # pydantic-settings, requests + faker, polyfactory dev
├── uv.lock                    # regenerated after pyproject edit
├── Dockerfile                 # unchanged (Phase 1 production-shape)
├── alembic.ini                # NEW — async-aware Alembic config
├── alembic/                   # NEW
│   ├── env.py                 # Pitfall #9 mitigations live HERE
│   ├── import_models.py       # NEW — explicit model imports module
│   ├── script.py.mako         # standard Alembic template (alembic init scaffolds)
│   └── versions/
│       └── 0001_initial_schema.py   # NEW — first migration in project
├── app/
│   ├── __init__.py
│   ├── main.py                # extended: routers + lifespan + StaticFiles
│   ├── config.py              # NEW — pydantic-settings Settings(BaseSettings)
│   ├── db.py                  # NEW — engine, async_sessionmaker, get_session()
│   ├── models/                # NEW
│   │   ├── __init__.py        # re-exports all models for the import_models.py
│   │   ├── base.py            # DeclarativeBase + SINGLE_TENANT_ORG_ID constant
│   │   ├── product.py
│   │   ├── customer.py
│   │   ├── order.py           # Order + OrderItem
│   │   └── return_.py         # Return (file is `return_.py` to avoid `return` keyword)
│   ├── schemas/               # NEW — Pydantic v2 (request/response, all `extra='forbid'`)
│   │   ├── __init__.py
│   │   ├── product.py
│   │   ├── customer.py
│   │   ├── order.py
│   │   ├── return_.py
│   │   └── pagination.py      # generic Page[T] wrapper
│   ├── routers/               # NEW
│   │   ├── __init__.py
│   │   ├── products.py
│   │   ├── orders.py
│   │   ├── returns.py
│   │   ├── customers.py
│   │   └── health.py          # /health + /ready (Phase 1 stub moves here)
│   └── seed/                  # NEW
│       ├── __init__.py
│       ├── run.py             # entrypoint for `python -m app.seed.run`
│       ├── products_loader.py # reads seed/products.json → INSERT Product rows
│       ├── customers.py       # faker-driven Customer generator
│       ├── orders.py          # faker-driven Order + OrderItem generator
│       ├── returns.py         # faker-driven Return generator
│       └── return_reasons.py  # curated list (10 realistic Ukrainian reasons)
├── scripts/                   # NEW
│   ├── README.md              # documents `make refresh-catalog` runtime expectations
│   └── parse_maslotom.py      # adapted from repo-root reference
├── seed/                      # NEW (committed alongside fixture)
│   ├── products.json          # written by parse_maslotom.py; planner commits
│   └── images/                # downloaded by parse_maslotom.py; planner commits
│       ├── plitochka-z-matcheju-ta-katayifi.png
│       └── ...
└── tests/
    ├── conftest.py            # extended: AsyncClient, db fixture, seeded factory
    ├── test_health.py         # existing — verifies /health and /ready
    ├── test_products.py       # NEW
    ├── test_orders.py         # NEW
    ├── test_returns.py        # NEW
    ├── test_customers.py      # NEW
    ├── test_seed.py           # NEW — determinism check (run twice, diff)
    ├── test_parser.py         # NEW — parser shape unit test against sample HTML
    ├── test_no_backend_import.py  # NEW — architectural seam guard
    └── fixtures/
        └── sample_product_response.json  # captured maslotom.com payload for offline parser tests
```

**Why `scripts/` lives outside `app/`:** the adapted parser is one-shot maintenance tooling, not part of the runtime image. The CRM Dockerfile only copies `app/` into the runtime image — `scripts/` is for the dev/seed lifecycle only and is bind-mounted in the dev override (the override already mounts the entire service dir for hot-reload).

### Pattern 1: SQLAlchemy 2.0 Mapped style with org_id ADR

**What:** Every persistence model carries `org_id` per ADR 0001, uses typed `Mapped[]` style, indexes on `(org_id)` standalone for tenant scans + composite `(org_id, id)` for tenant-scoped lookups.
**When to use:** Every Phase 2 model (Product, Customer, Order, OrderItem, Return).
**Example:** [CITED: `docs/adr/0001-org-id-convention.md` §"Column shape"]

```python
# services/crm/app/models/base.py
import uuid
from sqlalchemy.orm import DeclarativeBase

# The single-tenant sentinel from ADR 0001. The same value the backend uses;
# document this in the file so any change is a coordinated edit across services.
SINGLE_TENANT_ORG_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


class Base(DeclarativeBase):
    """The CRM's own DeclarativeBase. NEVER imported by services/backend/.
    Pitfall #14 verified by tests/test_no_backend_import.py.
    """
    pass
```

```python
# services/crm/app/models/product.py
import uuid
from datetime import datetime, timezone
from sqlalchemy import Index, String, Text, Boolean, Integer, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SINGLE_TENANT_ORG_ID


class Product(Base):
    __tablename__ = "products"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    kbju: Mapped[str | None] = mapped_column(Text)
    volume: Mapped[str | None] = mapped_column(String(64))
    composition: Mapped[str | None] = mapped_column(Text)
    price_cents: Mapped[int] = mapped_column(Integer, nullable=False)  # int, never float
    discount_cents: Mapped[int | None] = mapped_column(Integer)
    in_stock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    image_filename: Mapped[str | None] = mapped_column(String(255))  # e.g. "plitochka-z-matcheju.png"
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False,
    )

    __table_args__ = (
        Index("ix_products_org_id_id", "org_id", "id"),
    )
```

[VERIFIED: SQLAlchemy 2.0 docs `docs.sqlalchemy.org/en/20/orm/declarative_tables.html` via Context7 — `Mapped[]` typed columns are the 2.0 idiom; `Mapped[str | None]` is the canonical nullable shape]

### Pattern 2: SQLAlchemy 2.0 enum mapping (Order.status, Return.status)

**What:** Map Python `enum.Enum` (or `Literal`) directly via `Mapped[Status]`; SQLAlchemy emits a Postgres `CREATE TYPE ... AS ENUM` (named enum) with values in the lowercase form.
**When to use:** `Order.status` and `Return.status`.
**Example:** [VERIFIED: SQLAlchemy 2.0 docs via Context7 `/websites/sqlalchemy_en_20`]

```python
# services/crm/app/models/order.py
import enum

class OrderStatus(str, enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    CANCELLED = "cancelled"
    DELIVERED = "delivered"


class Order(Base):
    __tablename__ = "orders"
    # ... id, org_id ...
    status: Mapped[OrderStatus] = mapped_column(nullable=False, default=OrderStatus.PENDING)
```

[CITED: SQLAlchemy 2.0 — `Mapped[Status]` with enum.Enum maps to native ENUM by default; on Postgres this emits `CREATE TYPE order_status AS ENUM (...)`. Use `name="order_status"` if you want to fix the auto-generated type name. Alembic will autogenerate `op.execute("CREATE TYPE ...")` lines.]

**Pitfall warning (additive):** Postgres ENUMs are awkward to evolve (adding/removing values requires explicit `ALTER TYPE`). For v1 the enum sets are LOCKED; if a future phase needs to add `OrderStatus.REFUNDED`, the migration must be hand-written, not autogenerated. Document in `services/crm/scripts/README.md`.

### Pattern 3: FastAPI lifespan + async engine disposal

**What:** Use the `@asynccontextmanager` lifespan pattern (FastAPI 0.115+ canonical). Build engine + sessionmaker on startup; `await engine.dispose()` on shutdown. The `/ready` probe runs `SELECT 1` through the pool to verify both the engine is alive and Postgres is reachable.
**When to use:** `services/crm/app/main.py`.
**Example:** [VERIFIED: Context7 `/websites/fastapi_tiangolo` — `tutorial/lifespan` and SQLAlchemy 2.0 docs `async_sessionmaker` example]

```python
# services/crm/app/main.py
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncEngine

from app.config import settings
from app.routers import products, orders, returns, customers, health


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Startup
    engine: AsyncEngine = create_async_engine(
        str(settings.crm_database_url),
        echo=False,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=5,
    )
    app.state.engine = engine
    app.state.sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    yield
    # Shutdown
    await engine.dispose()


app = FastAPI(title="AgentKit CRM", lifespan=lifespan)

# Routers (no /api prefix on health — kept at root for Dockerfile HEALTHCHECK)
app.include_router(health.router)
app.include_router(products.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(returns.router, prefix="/api")
app.include_router(customers.router, prefix="/api")

# Image serving — D-13 option (a): runtime dir populated by `make seed-crm`
app.mount(
    "/api/images",
    StaticFiles(directory=settings.runtime_images_dir),  # e.g. "/app/runtime_images"
    name="images",
)
```

### Pattern 4: Async session dependency

**What:** Async `Depends()` that yields a session within `async with`. Per Pitfall #8 — never hold a session across requests; always per-request scope.
**When to use:** Every router endpoint that touches the DB.
**Example:** [VERIFIED: FastAPI docs via Context7 + SQLAlchemy `async_sessionmaker` pattern]

```python
# services/crm/app/db.py
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def get_sessionmaker(request: Request) -> async_sessionmaker[AsyncSession]:
    return request.app.state.sessionmaker


async def get_session(
    sessionmaker: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
) -> AsyncIterator[AsyncSession]:
    async with sessionmaker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# Type alias for routers
SessionDep = Annotated[AsyncSession, Depends(get_session)]
```

### Pattern 5: Pydantic v2 schemas with `extra='forbid'` + `from_attributes=True`

**What:** Every write payload uses `model_config = ConfigDict(extra='forbid')` (project convention + Pitfall #5 anticipation for Phase 5 tools). Read responses use `from_attributes=True` for SQLAlchemy → Pydantic conversion.
**When to use:** All `app/schemas/*.py`.
**Example:**

```python
# services/crm/app/schemas/order.py
import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.order import OrderStatus


class OrderItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_slug: str = Field(min_length=1, max_length=255)
    quantity: int = Field(ge=1, le=100)


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_id: uuid.UUID | None = None
    customer_email: EmailStr | None = None
    items: list[OrderItemCreate] = Field(min_length=1, max_length=20)


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    product_slug: str
    quantity: int
    price_cents_snapshot: int


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    customer_email: str
    status: OrderStatus
    total_cents: int
    placed_at: datetime
    items: list[OrderItemRead]
```

### Pattern 6: StaticFiles directory-traversal protection (built-in)

**What:** FastAPI/Starlette's `StaticFiles` already prevents directory traversal via `os.commonpath` checks in `lookup_path`. No additional middleware needed. Just point it at the runtime images dir; filenames map directly.
**When to use:** `app.mount("/api/images", StaticFiles(directory=...))`.
[VERIFIED: Context7 `/websites/fastapi_tiangolo` — `lookup_path` source code]

The relevant guard from the Starlette source:

```python
if os.path.commonpath([full_path, directory]) != str(directory):
    # Don't allow misbehaving clients to break out of the static files directory.
    continue
```

So a request like `GET /api/images/../../etc/passwd` is rejected at the path-resolution layer — no extra code in our app.

### Anti-Patterns to Avoid

- **Importing CRM models from backend** (Pitfall #14). Will violate the seam. Verified in tests by an explicit no-import guard.
- **Sync `def` endpoints** (Pitfall #6 / #8). Every endpoint must be `async def`; every `Depends(get_session)` must `async with sessionmaker()`.
- **Holding a session across the response lifetime** (Pitfall #8). The dependency yields, then the `async with` closes — no leakage.
- **Floats for money.** All prices in `Mapped[int]` cents.
- **`Dict[str, Any]` in any Pydantic schema.** Anticipates Pitfall #5 — Phase 5 tools mirror these schemas.
- **Hardcoding `agentkit_crm` in Settings.** Read `CRM_DATABASE_URL` from env via `pydantic-settings`; Phase 1 calcified the env-var line.
- **Auto-generating Alembic migrations from inside an async startup hook.** Pitfall #9 #3 — must run from the Make target out-of-process.
- **Putting `infra/postgres/init.sql` *inside* the Postgres image.** Mount it via the `volumes:` block at `/docker-entrypoint-initdb.d/`; this is a one-time on-first-volume-init contract.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Async DB session lifecycle | Custom session manager | SQLAlchemy `async_sessionmaker` + `get_session()` `Depends` | Battle-tested; matches FastAPI docs; correct rollback / close semantics |
| Static file serving with directory traversal protection | Custom `FileResponse` route | FastAPI `StaticFiles` mount | Built-in `os.commonpath` guard; correct ETag + Last-Modified headers |
| Postgres connection pooling | Custom pool | SQLAlchemy engine `pool_size` + `max_overflow` | Tuned default behaviour; observable via SQLAlchemy events |
| Cyrillic / Ukrainian name generation | Hand-curated lists | `Faker(['uk_UA'])` | 80+ locales; consistent quality; reproducible with `seed_instance(42)` |
| Migration generation | Hand-write CREATE TABLE statements | `alembic revision --autogenerate` (with model imports + assertion) | Detects schema drift; mitigations in Pitfall #9 section make autogen reliable |
| Image format detection | `python-magic` for product images | Trust the extension from `parse_maslotom.py` | Parser writes deterministic `.png` filenames; no UGC threat model |
| Money handling | Float arithmetic | `int` cents | Project convention; no float drift; matches CONTEXT.md crib (`price * 100`) |
| Determinism in seed | `random.seed()` alone | `Faker.seed_instance(42)` AND `random.seed(42)` (separately) | Faker uses its own RNG instance; project-level `random` calls are NOT seeded by `Faker.seed_instance` (additive Pitfall — see §Pitfalls) |

**Key insight:** This phase is mostly framework idiom + ADR application. The two places where hand-rolling is tempting are (1) the seed orchestration (resist; the wipe-and-reseed in D-07 is straightforward `text("TRUNCATE ... CASCADE")`) and (2) the parser's output JSON shape (resist; map directly to the Product model so the seeder can do `Product(**row)` with no transformation layer).

## Runtime State Inventory

This is a greenfield phase (no rename/refactor). The categories below are answered explicitly to confirm "nothing found."

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | None — Phase 1 created no application data; the Postgres `agentkit_crm` database does not exist yet (this phase creates it via `infra/postgres/init.sql`) | None |
| Live service config | None — n8n / Tailscale / Datadog / Cloudflare Tunnel are not in this project's stack | None |
| OS-registered state | None — no Task Scheduler / launchd / systemd / pm2 in the demo stack; everything runs in docker-compose | None |
| Secrets / env vars | `CRM_DATABASE_URL` is forward-declared as a comment in `.env.example` line 20 (Phase 1 calcification). Phase 2 activates it. No rotation needed (still dev sentinel `dev-change-me`). | Planner uncomments the line in `.env.example` and adds the actual var; env value flows from existing `POSTGRES_*` vars. |
| Build artifacts | Phase 1's `services/crm/.venv/` exists locally (host-side) for IDE convenience. Phase 2's `pyproject.toml` edit will trigger `uv sync --extra dev` rerun in the dev overlay. | Document in `services/crm/README.md` that local `.venv` may need a manual `uv sync` if anyone uses host-side IDE integration. |

## Alembic Async Migration Pattern (Pitfall #9)

This is the **first Alembic migration in the project**. The Pitfall #9 mitigations land here and set the precedent Phase 3 backend will copy. There are FOUR specific gotchas; the planner's tasks must address each one explicitly with a verification step.

### Step 1 — Initialise Alembic with the async template

Inside the crm container:

```bash
docker compose exec -T crm uv run alembic init -t async alembic
```

This creates `alembic/env.py`, `alembic/script.py.mako`, `alembic/versions/`, and `alembic.ini` in the crm working dir.

### Step 2 — `services/crm/alembic.ini` — minimal, async-aware

The default `alembic.ini` is fine, but two edits land:

1. Set `script_location = alembic` (relative to where `alembic` is invoked from = `/app` in container).
2. **Leave `sqlalchemy.url` BLANK** in the file. We populate it in `env.py` from env vars. This avoids ConfigParser `%`-escape headaches at the `.ini` level.

```ini
# services/crm/alembic.ini (key sections only)
[alembic]
script_location = alembic
prepend_sys_path = .
sqlalchemy.url =                 ; intentionally blank — env.py reads from CRM_DATABASE_URL

[loggers]
keys = root,sqlalchemy,alembic
# ... default logger config ...
```

### Step 3 — `services/crm/alembic/env.py` — Pitfall #9 mitigations

This is the load-bearing file. Each mitigation is explicit:

```python
# services/crm/alembic/env.py
"""Alembic env.py — Pitfall #9 mitigated.

Mitigations applied (in order of appearance below):
1. Explicit model imports via app.models import * → target_metadata.tables non-empty
2. assert len(target_metadata.tables) > 0 — fails LOUDLY if autogenerate finds no models
3. NullPool — Alembic's connection does not collide with the test pool
4. URL escape: we set sqlalchemy.url AT RUNTIME via config.set_main_option, but BEFORE
   that we %-escape the URL string for ConfigParser interpolation safety.
"""

import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# --- Mitigation #1: explicit model imports (autogenerate sees ALL models) ---
# This single import triggers app/models/__init__.py which imports every model
# module. Removing it means autogenerate produces empty migrations silently.
from app.models.base import Base  # noqa: E402,F401
from app.models import (  # noqa: E402,F401
    customer,
    order,
    product,
    return_,
)

target_metadata = Base.metadata

# --- Mitigation #2: assert non-empty (fails loudly on misconfiguration) ---
assert len(target_metadata.tables) > 0, (
    "alembic/env.py: target_metadata.tables is empty. "
    "This means autogenerate will produce empty migrations. "
    "Check that app/models/__init__.py imports every model module."
)

# Standard Alembic config object (reads alembic.ini)
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# --- Mitigation #4: URL %-escape for ConfigParser safety ---
# Reading from env directly (NOT via .ini interpolation) sidesteps the
# ConfigParser `%` interpolation gotcha. We still %%-escape before
# set_main_option so that any code path that round-trips through
# config.get_main_option() works correctly even with `%` in the password.
raw_url = os.environ["CRM_DATABASE_URL"]  # KeyError if missing — explicit failure
escaped_url = raw_url.replace("%", "%%")
config.set_main_option("sqlalchemy.url", escaped_url)


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,           # detect column TYPE changes (default since 1.12)
        compare_server_default=True, # detect server_default changes
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    # --- Mitigation #3: NullPool — no contention with test pool / app pool ---
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (generate SQL without DB connection)."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

[VERIFIED: Alembic docs `alembic.sqlalchemy.org` via Context7 — `async_engine_from_config` + `pool.NullPool` is the cookbook async pattern; `config.set_main_option("sqlalchemy.url", url)` requires `%` to be escaped to `%%` per ConfigParser; the SQLAlchemy URL escape doc shows `stringified_sqlalchemy_url.replace("%", "%%")` as the safe transform.]

[VERIFIED: PITFALLS.md #9 §"How to avoid"]

### Step 4 — `services/crm/app/models/__init__.py` — explicit re-exports

This file is the SINGLE source of truth for "every model the CRM has." `env.py` imports from here; `import_models.py` is unnecessary if `__init__.py` does the work.

```python
# services/crm/app/models/__init__.py
"""Re-export every model module so alembic/env.py picks up Base.metadata.

DO NOT remove unused-import warnings here — these imports are load-bearing
for Alembic autogenerate. The `__all__` makes intent explicit.
"""

from app.models import customer, order, product, return_  # noqa: F401
from app.models.base import Base, SINGLE_TENANT_ORG_ID

__all__ = ["Base", "SINGLE_TENANT_ORG_ID", "customer", "order", "product", "return_"]
```

### Step 5 — Generate the first migration

From outside the running uvicorn (Pitfall #9 #3 — separate process):

```bash
docker compose exec -T crm uv run alembic revision --autogenerate -m "initial_schema"
```

**Expected output:** Alembic creates `alembic/versions/<hash>_initial_schema.py` containing `op.create_table("products", ...)`, `op.create_table("customers", ...)`, etc., AND `op.execute("CREATE TYPE order_status AS ENUM (...)")` for the enum types.

**Verification step (Wave 0 task — verifier-as-it-goes per Phase 1 learning):**

```bash
# 1. The migration file exists
ls services/crm/alembic/versions/*_initial_schema.py

# 2. The migration is non-empty (has op.create_table calls)
grep -c "op.create_table" services/crm/alembic/versions/*_initial_schema.py | grep -v ":0$"

# 3. All five tables present
for t in products customers orders order_items returns; do
  grep -q "create_table.*['\"]${t}['\"]" services/crm/alembic/versions/*_initial_schema.py \
    || (echo "MISSING table: $t" && exit 1)
done

# 4. Enum CREATE TYPE present
grep -q "CREATE TYPE.*order_status" services/crm/alembic/versions/*_initial_schema.py

# 5. org_id index present on every table
for t in products customers orders order_items returns; do
  grep -q "${t}_org_id" services/crm/alembic/versions/*_initial_schema.py \
    || (echo "MISSING org_id index on: $t" && exit 1)
done
```

If any of these fail, the autogenerate didn't see the models — the Pitfall #9 mitigations are the first thing to debug.

### Step 6 — Apply and verify

```bash
docker compose exec -T crm uv run alembic upgrade head
docker compose exec -T crm uv run alembic current
# Expected: <hash> (head)

# Verify tables actually exist in the agentkit_crm DB
docker compose exec -T postgres psql -U agentkit -d agentkit_crm -c "\dt"
# Expected output includes: alembic_version, products, customers, orders, order_items, returns
```

### `make migrate-crm` — concrete body

```makefile
# Replace the Phase 1 placeholder body in services/crm/'s Make target
migrate-crm: ## Run Alembic migrations in the crm container (autogenerate-aware)
	docker compose exec -T crm uv run alembic upgrade head

# Optional companion target for generating new revisions during dev
migrate-crm-revision: ## Generate a new Alembic revision (use: make migrate-crm-revision MSG="...")
	@test -n "$(MSG)" || (echo "Usage: make migrate-crm-revision MSG=\"description\"" && exit 1)
	docker compose exec -T crm uv run alembic revision --autogenerate -m "$(MSG)"
```

**Why out-of-process** (Pitfall #9 #3): Alembic's async template uses `asyncio.run()`. Calling that from inside an existing event loop (e.g. from a FastAPI startup hook) raises `RuntimeError: asyncio.run() cannot be called from a running event loop`. The Make target invokes `alembic` via `docker compose exec` in a fresh shell — no parent event loop.

**Why NOT auto-migrate on container start:** the dev override could theoretically run `alembic upgrade head` before `uvicorn` starts, but this hides migration failures from CI-style verification and racy double-starts (two crm containers in a horizontal demo) would both attempt to migrate. Keep migrations explicit via `make migrate-crm`.

## FastAPI App Structure

### `services/crm/app/config.py` — Settings via pydantic-settings

```python
# services/crm/app/config.py
from pathlib import Path
from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # other services' env vars present in .env are fine
    )

    crm_database_url: PostgresDsn  # Required — KeyError on startup if missing
    runtime_images_dir: Path = Path("/app/runtime_images")  # default Docker path
    seed_images_dir: Path = Path("/app/seed/images")        # source dir inside the container


settings = Settings()  # eager — fails loud on first import if env is missing
```

**Note:** `BaseSettings` reads `CRM_DATABASE_URL` from env (the Pydantic field name `crm_database_url` is auto-mapped from the upper-case env var). The full URL format from `.env.example` line 20: `postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}_crm`.

### `services/crm/app/main.py` — full structure

See Pattern 3 above for the lifespan + app factory. The full file replaces the Phase 1 stub and is ~50 lines.

### `services/crm/app/db.py` — see Pattern 4

### `services/crm/app/models/` — see Pattern 1

## REST Endpoints (per D-01)

### `app/routers/products.py`

```python
# services/crm/app/routers/products.py — sketch
from typing import Annotated
from fastapi import APIRouter, Query, HTTPException
from sqlalchemy import or_, select, func

from app.db import SessionDep
from app.models.product import Product
from app.schemas.product import ProductRead
from app.schemas.pagination import Page

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=Page[ProductRead])
async def list_products(
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    in_stock: Annotated[bool | None, Query()] = None,
    min_price_cents: Annotated[int | None, Query(ge=0)] = None,
    max_price_cents: Annotated[int | None, Query(ge=0)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[ProductRead]:
    stmt = select(Product)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(
            Product.name.ilike(like),
            Product.composition.ilike(like),
            Product.kbju.ilike(like),
        ))
    if in_stock is not None:
        stmt = stmt.where(Product.in_stock == in_stock)
    if min_price_cents is not None:
        stmt = stmt.where(Product.price_cents >= min_price_cents)
    if max_price_cents is not None:
        stmt = stmt.where(Product.price_cents <= max_price_cents)

    total = (await session.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    items = (await session.execute(stmt.order_by(Product.name).offset(offset).limit(limit))).scalars().all()
    return Page(items=list(items), total=total, limit=limit, offset=offset)


@router.get("/{slug}", response_model=ProductRead)
async def get_product(slug: str, session: SessionDep) -> ProductRead:
    product = (await session.execute(
        select(Product).where(Product.slug == slug)
    )).scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail=f"Product '{slug}' not found")
    return ProductRead.model_validate(product)
```

### `app/routers/orders.py`

```python
# services/crm/app/routers/orders.py — sketch
from typing import Annotated
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Query, HTTPException
from sqlalchemy import select

from app.db import SessionDep
from app.models.customer import Customer
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product
from app.schemas.order import OrderCreate, OrderRead
from app.schemas.pagination import Page

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("", response_model=OrderRead, status_code=201)
async def place_order(payload: OrderCreate, session: SessionDep) -> OrderRead:
    # Resolve customer
    if payload.customer_id is None and payload.customer_email is None:
        raise HTTPException(400, "Either customer_id or customer_email is required")
    if payload.customer_id is not None:
        customer = (await session.execute(
            select(Customer).where(Customer.id == payload.customer_id)
        )).scalar_one_or_none()
        if customer is None:
            raise HTTPException(404, f"Customer {payload.customer_id} not found")
    else:
        customer = (await session.execute(
            select(Customer).where(Customer.email == payload.customer_email)
        )).scalar_one_or_none()
        if customer is None:
            raise HTTPException(404, f"Customer {payload.customer_email} not found")

    # Resolve products + compute totals
    slugs = [it.product_slug for it in payload.items]
    products = {p.slug: p for p in (await session.execute(
        select(Product).where(Product.slug.in_(slugs))
    )).scalars().all()}
    missing = set(slugs) - set(products.keys())
    if missing:
        raise HTTPException(404, f"Unknown products: {sorted(missing)}")

    items = []
    total = 0
    for it in payload.items:
        prod = products[it.product_slug]
        snap = prod.discount_cents if prod.discount_cents is not None else prod.price_cents
        items.append(OrderItem(
            product_id=prod.id,
            product_slug=prod.slug,
            quantity=it.quantity,
            price_cents_snapshot=snap,
        ))
        total += snap * it.quantity

    order = Order(
        customer_id=customer.id,
        customer_name=customer.name,
        customer_email=customer.email,
        status=OrderStatus.PENDING,
        total_cents=total,
        placed_at=datetime.now(timezone.utc),
        items=items,
    )
    session.add(order)
    await session.flush()
    await session.refresh(order, attribute_names=["items"])
    return OrderRead.model_validate(order)


@router.get("/{order_id}", response_model=OrderRead)
async def get_order(order_id: uuid.UUID, session: SessionDep) -> OrderRead:
    # ... select with selectinload(Order.items) ...

@router.get("", response_model=Page[OrderRead])
async def list_orders(
    session: SessionDep,
    customer_id: Annotated[uuid.UUID | None, Query()] = None,
    customer_name: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[OrderRead]:
    # ILIKE on Order.customer_name when customer_name is set (D-02)
    ...

@router.post("/{order_id}/cancel", response_model=OrderRead)
async def cancel_order(order_id: uuid.UUID, session: SessionDep) -> OrderRead:
    # D-08: 409 if status in {CANCELLED, SHIPPED}
    order = (await session.execute(
        select(Order).where(Order.id == order_id)
    )).scalar_one_or_none()
    if order is None:
        raise HTTPException(404, f"Order {order_id} not found")
    if order.status in {OrderStatus.CANCELLED, OrderStatus.SHIPPED}:
        raise HTTPException(409, f"Cannot cancel order in status '{order.status.value}'")
    order.status = OrderStatus.CANCELLED
    return OrderRead.model_validate(order)
```

### `app/routers/returns.py`

```python
# services/crm/app/routers/returns.py — sketch
@router.post("", response_model=ReturnRead, status_code=201)
async def create_return(payload: ReturnCreate, session: SessionDep) -> ReturnRead:
    order = (await session.execute(
        select(Order).where(Order.id == payload.order_id)
    )).scalar_one_or_none()
    if order is None:
        raise HTTPException(404, f"Order {payload.order_id} not found")
    # D-09: only one Return per Order in v1
    existing = (await session.execute(
        select(Return).where(Return.order_id == payload.order_id)
    )).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(409, "Return already exists for this order")
    ret = Return(
        order_id=order.id,
        reason=payload.reason,
        status=ReturnStatus.OPENED,
        opened_at=datetime.now(timezone.utc),
    )
    session.add(ret)
    await session.flush()
    return ReturnRead.model_validate(ret)
```

### `app/routers/customers.py`

```python
@router.get("/{customer_id}", response_model=CustomerRead)
async def get_customer(customer_id: uuid.UUID, session: SessionDep) -> CustomerRead:
    customer = (await session.execute(
        select(Customer).where(Customer.id == customer_id)
    )).scalar_one_or_none()
    if customer is None:
        raise HTTPException(404, f"Customer {customer_id} not found")
    return CustomerRead.model_validate(customer)
```

### `app/routers/health.py`

See §"Healthcheck & Readiness Upgrade" below.

## Static Image Serving

### Decision (planner — recommend D-13 option (a)):

**Use option (a):** `seed-crm` copies `services/crm/seed/images/` → `/app/runtime_images/` at seed time. The runtime dir is mounted via FastAPI `StaticFiles`. No Docker volume — keeps `make demo` reproducible and `docker compose down -v` resetting cleanly.

**Why option (a) over (b):**
- Option (a) couples image presence to seed runs — natural and predictable.
- Option (b) (Docker volume `crm_images:/app/runtime_images`) survives container restart but introduces a "ghost state" anti-pattern: a dev who runs `make demo` after `make refresh-catalog` but before `make seed-crm` would see images from the previous seed even though the DB is empty.
- Option (a) needs the Dockerfile to be aware of `/app/runtime_images/` — add `RUN mkdir -p /app/runtime_images && chown app:app /app/runtime_images` (or rely on `make seed-crm` to `mkdir -p` first).

### Concrete Dockerfile addition

```dockerfile
# In services/crm/Dockerfile runtime stage, after `WORKDIR /app`:
RUN mkdir -p /app/runtime_images /app/seed && chown -R app:app /app/runtime_images /app/seed
```

### Production-image-includes-seed/ trade-off

The `seed/images/` directory is committed to the repo BUT the production Dockerfile (Phase 1) only copies `app/`, NOT `seed/`. So in `make demo`, `seed/images/` is NOT in the runtime image — the seed step needs to bring them in. Two options:

- **Option A (recommended):** `make seed-crm` does `docker compose cp services/crm/seed/. crm:/app/seed/` BEFORE running the seeder. Files end up in the container. Seeder copies `/app/seed/images/` → `/app/runtime_images/`.
- **Option B:** Add `COPY --from=builder /app/seed /app/seed` to the Dockerfile (after the parser writes them once, they're committed and shipped).

Recommend **Option B** for simplicity: the parser writes infrequently (one-shot maintenance), the images are small (~50 PNGs at ~50 KB each ≈ 2.5 MB), and shipping them in the runtime image makes `make demo` work without any docker cp dance.

```dockerfile
# In services/crm/Dockerfile runtime stage, alongside the venv copy:
COPY --from=builder --chown=app:app /app/seed /app/seed
```

And the Phase 2 `Dockerfile` builder stage needs:

```dockerfile
# In services/crm/Dockerfile builder stage (after COPY app ./app):
COPY seed ./seed
```

The `make seed-crm` body (below) then handles copying `/app/seed/images/` → `/app/runtime_images/` at seed time.

### StaticFiles mount

Already shown in Pattern 3:

```python
app.mount("/api/images", StaticFiles(directory=settings.runtime_images_dir), name="images")
```

A request to `GET /api/images/plitochka-z-matcheju-ta-katayifi.png` resolves to `/app/runtime_images/plitochka-z-matcheju-ta-katayifi.png`. Built-in `os.commonpath` guard rejects path traversal.

### MIME type detection

`StaticFiles` uses Python's `mimetypes` module. `.png` → `image/png`, `.jpg`/`.jpeg` → `image/jpeg`. The parser must preserve the extension from the source URL — see Parser section below for the `{slug}.{ext}` derivation.

## Adapted Parser (`services/crm/scripts/parse_maslotom.py`)

### Concrete delta from `api_products_maslotom.py` at repo root

The original parser is a Django-fixture writer. The adapted version is a CRM-shape JSON writer + image downloader. Five concrete differences:

#### Delta 1 — Drop the Django wrapper

In `create_django_fixture()`, the original wraps each product as `{"model": "main.maslotomproductsiteparser", "pk": product['url'], "fields": {...}}`. The adapted version writes plain dicts:

```python
# OLD (api_products_maslotom.py line 325-336):
fixture_entry = {
    "model": "main.maslotomproductsiteparser",
    "pk": product['url'],
    "fields": {...},
}

# NEW (services/crm/scripts/parse_maslotom.py):
crm_row = {
    "slug": derive_slug(product['url']),  # see Delta 2
    "name": product['name'],
    "kbju": product['kbju'],
    "volume": product['volume'],
    "composition": product['composition'],
    "price_cents": parse_price_cents(product['price']),  # see Delta 3
    "discount_cents": parse_price_cents(product['discount']) if product['discount'] else None,
    "in_stock": derive_in_stock(product.get('stock_status', '')),  # see Delta 4
    "image_filename": image_filename,  # set by Delta 5 download step
}
```

#### Delta 2 — `slug` derivation

Parser `url` is the FULL URL like `https://maslotom.com/product/plitochka-z-matcheju-ta-katayifi`. The CRM stores the LAST path segment as the natural key:

```python
def derive_slug(full_url: str) -> str:
    """Last path segment of the product URL — the natural key.
    >>> derive_slug("https://maslotom.com/product/plitochka-z-matcheju-ta-katayifi")
    'plitochka-z-matcheju-ta-katayifi'
    """
    return full_url.rstrip("/").split("/")[-1]
```

#### Delta 3 — `price_cents` parsing (CRITICAL — CONTEXT.md is INCORRECT here)

The CONTEXT.md crib says `price_cents = parser.price * 100`. **This is wrong.** Live API verification (during research) showed that `price` is a STRING with a Ukrainian currency suffix:

```
price: '80 грн'      special: False
price: '160 грн'     special: '125 грн'
```

[VERIFIED: live `curl https://maslotom.com/api/index.php?route=api/product&product_seo=plitochka-z-matcheju-ta-katayifi&lang=uk` 2026-05-02]

So the parser must extract the integer with regex and multiply by 100:

```python
import re

PRICE_RE = re.compile(r"(\d+(?:[.,]\d+)?)")  # captures "80" from "80 грн", "1234.56" from "1234.56 грн"

def parse_price_cents(price_str: str | None | bool) -> int | None:
    """Parse maslotom.com price string ('80 грн' or '1234,56 грн') into integer cents.
    Returns None when the input is empty / False / no digits found.
    `special` can be `False` (boolean) when no discount is set — handle that.
    """
    if not price_str or price_str is False or not isinstance(price_str, str):
        return None
    m = PRICE_RE.search(price_str)
    if not m:
        return None
    val_str = m.group(1).replace(",", ".")
    return int(round(float(val_str) * 100))
```

**Planner action:** include a unit test in `tests/test_parser.py` that asserts `parse_price_cents("80 грн") == 8000`, `parse_price_cents("1234,56 грн") == 123456`, `parse_price_cents(False) is None`, `parse_price_cents("") is None`. Update the CONTEXT.md crib table during planning to read "`price` (string with currency suffix) → `Product.price_cents` (integer cents, parsed via regex)".

#### Delta 4 — `in_stock` derivation (CONTEXT.md ASSUMES `"in_stock"` literal — VERIFY)

CONTEXT.md crib says `"in_stock"` → `True`. **Live verification showed `stock_status: "2-3 Days"`.** [VERIFIED: live `curl` 2026-05-02]

The actual production API uses descriptive strings (`"2-3 Days"`, `"In Stock"`, etc.). The safest mapping: derive from a phrase match.

```python
def derive_in_stock(stock_status: str | None) -> bool:
    """Map maslotom.com stock_status string to a CRM boolean.
    Empirically observed values: "In Stock", "2-3 Days", "Out of Stock", "Pre-order".
    Treat anything except explicit out-of-stock signals as in-stock for demo purposes.
    """
    if not stock_status:
        return True  # default optimistic; demo wants populated catalog
    s = stock_status.lower()
    if any(token in s for token in ("out of stock", "немає", "sold out", "discontinued")):
        return False
    return True
```

**Planner action:** include a unit test asserting `derive_in_stock("2-3 Days") is True`, `derive_in_stock("Out of Stock") is False`. Document the mapping in `services/crm/scripts/README.md`.

#### Delta 5 — Image download

After extracting product data, download the primary image. The `image` field is an absolute URL. Live example: `https://maslotom.com/image/catalog/plytochka/mini/mini-chocolate-plytochka-matcha-kataifi-27g-maslotom.jpg.png` (note the unusual `.jpg.png` — the parser must use the URL's actual final extension, not guess).

```python
import re
from pathlib import Path
from urllib.parse import urlparse
import requests

IMAGES_DIR = Path("seed/images")  # relative to services/crm/

def download_image(image_url: str, slug: str, session: requests.Session) -> str | None:
    """Download `image_url` to `services/crm/seed/images/{slug}.{ext}`.
    Returns the relative filename (e.g. 'foo.png') for storage on Product.image_filename,
    or None if the download fails (logged, skipped — D-16).
    """
    if not image_url:
        return None
    parsed = urlparse(image_url)
    # Take the FINAL extension as-is, even if oddly chained (e.g. ".jpg.png" → ".png")
    ext = Path(parsed.path).suffix.lower() or ".png"
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
        return None  # don't accept exotic types
    filename = f"{slug}{ext}"
    out_path = IMAGES_DIR / filename
    try:
        with session.get(image_url, stream=True, timeout=30) as r:
            r.raise_for_status()
            with out_path.open("wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
        return filename
    except (requests.HTTPError, requests.RequestException) as e:
        # D-16: log and skip; don't fail the whole refresh on a single bad image
        print(f"[parse_maslotom] WARN image download failed for {slug}: {e}")
        return None
```

#### Delta 6 — Output JSON file

The output goes to `services/crm/seed/products.json` (NOT timestamped — single canonical file the seeder reads):

```python
OUTPUT_JSON = Path("seed/products.json")  # relative to services/crm/

# In create_crm_fixture(), replace create_django_fixture():
def write_crm_fixture(self) -> None:
    rows = []
    for product in self.final_products:
        if not product.get('url'):
            continue
        slug = derive_slug(product['url'])
        image_filename = self.download_image(product.get('image'), slug, self.session)
        crm_row = {
            "slug": slug,
            "name": product['name'],
            "kbju": product['kbju'],
            "volume": product['volume'],
            "composition": product['composition'],
            "price_cents": parse_price_cents(product['price']),
            "discount_cents": parse_price_cents(product['discount']) if product['discount'] else None,
            "in_stock": derive_in_stock(product.get('stock_status', '')),
            "image_filename": image_filename,
        }
        rows.append(crm_row)

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    with OUTPUT_JSON.open("w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print(f"Wrote {len(rows)} products to {OUTPUT_JSON}")
```

#### Delta 7 — Discard prior data on each run (D-04)

```python
def run(self) -> None:
    # D-04 step 2: discard prior fixture + images BEFORE writing fresh data
    if OUTPUT_JSON.exists():
        OUTPUT_JSON.unlink()
    if IMAGES_DIR.exists():
        for f in IMAGES_DIR.iterdir():
            if f.is_file():
                f.unlink()
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    # ... existing step1/step2/step3/step4 ...
    self.write_crm_fixture()
```

### Rate limiting (D-16)

Keep the original `sleep(1)` between category fetches and `sleep(0.5)` between product fetches. Document expected runtime in `services/crm/scripts/README.md`:

> Expected runtime: ~3-5 minutes for 4 categories × ~50 products. The script is rate-limited (`sleep(1)` per category, `sleep(0.5)` per product). On HTTP 429 / 5xx, the script logs a warning and skips that product — partial fixtures are acceptable for demo data.

### Where to commit

Both `services/crm/seed/products.json` AND `services/crm/seed/images/*.png` are committed to git. This is the offline-first contract: `make demo` should work with no external network calls. `make refresh-catalog` is the maintenance flow that updates both, run by a developer when the upstream catalog drifts.

**`.gitignore` should NOT exclude these.** `services/crm/seed/` should be committed in its entirety.

## Faker Seed Strategy (D-06)

### `app/seed/run.py` — entrypoint

```python
# services/crm/app/seed/run.py
"""Wipe and reseed the CRM database.

Invoked by `make seed-crm`. Deterministic via Faker.seed_instance(42).
"""

import asyncio
import json
import random
import shutil
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from faker import Faker

from app.config import settings
from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.product import Product
from app.models.customer import Customer
from app.models.order import Order, OrderItem, OrderStatus
from app.models.return_ import Return, ReturnStatus
from app.seed.customers import generate_customers
from app.seed.orders import generate_orders
from app.seed.returns import generate_returns


SEED = 42  # locked — same seed twice produces identical data


async def main() -> None:
    # 1. Determinism: seed BOTH faker AND stdlib random (additive Pitfall — see §Pitfalls)
    fake = Faker(["uk_UA"])
    Faker.seed(SEED)            # global Faker seed
    fake.seed_instance(SEED)    # instance-level seed
    random.seed(SEED)           # stdlib random (used for choices in distributions)

    engine = create_async_engine(str(settings.crm_database_url))
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    async with sessionmaker() as session:
        # 2. Wipe (D-07: child-before-parent FK order)
        await session.execute(text("TRUNCATE TABLE returns, order_items, orders, customers, products RESTART IDENTITY CASCADE"))
        # `RESTART IDENTITY` resets sequences; `CASCADE` covers any FK we missed.

        # 3. Load products from fixture
        with Path(settings.seed_images_dir.parent / "products.json").open("r", encoding="utf-8") as f:
            product_rows = json.load(f)
        products = [Product(**row, org_id=SINGLE_TENANT_ORG_ID) for row in product_rows]
        session.add_all(products)
        await session.flush()
        print(f"Inserted {len(products)} products")

        # 4. Generate customers (D-06: ~15-20)
        customers = generate_customers(fake, count=18)
        session.add_all(customers)
        await session.flush()
        print(f"Inserted {len(customers)} customers")

        # 5. Generate orders (D-06: 50+ across 30 days, business-hours-clustered, status mix)
        orders = generate_orders(fake, customers, products, count=55)
        session.add_all(orders)
        await session.flush()
        print(f"Inserted {len(orders)} orders + {sum(len(o.items) for o in orders)} order items")

        # 6. Generate returns (~10% of shipped orders → ~5)
        returns = generate_returns(fake, orders)
        session.add_all(returns)
        await session.flush()
        print(f"Inserted {len(returns)} returns")

        await session.commit()

    # 7. Copy images from baked-in /app/seed/images to runtime mount /app/runtime_images
    settings.runtime_images_dir.mkdir(parents=True, exist_ok=True)
    for img in settings.seed_images_dir.glob("*"):
        if img.is_file():
            shutil.copy(img, settings.runtime_images_dir / img.name)
    print(f"Copied {sum(1 for _ in settings.runtime_images_dir.iterdir())} images to runtime dir")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
```

### `app/seed/customers.py`

```python
# services/crm/app/seed/customers.py
from datetime import datetime, timedelta, timezone
from faker import Faker
from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.customer import Customer

def generate_customers(fake: Faker, count: int) -> list[Customer]:
    """~15-20 customers with Ukrainian names, varied created_at."""
    out = []
    now = datetime.now(timezone.utc)
    for _ in range(count):
        # Ukrainian first + last name from uk_UA locale
        name = fake.name()  # e.g. "Олена Мельник"
        # email — deterministic for a given seed
        email = fake.unique.email()
        # created_at jittered across the last 60 days (so not all customers are recent)
        created_at = now - timedelta(days=fake.pyint(min_value=0, max_value=60),
                                      hours=fake.pyint(min_value=0, max_value=23))
        out.append(Customer(
            name=name,
            email=email,
            created_at=created_at,
            org_id=SINGLE_TENANT_ORG_ID,
        ))
    return out
```

### `app/seed/orders.py` — business-hours clustering

```python
# services/crm/app/seed/orders.py
import random
from datetime import datetime, timedelta, timezone
from faker import Faker
from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.customer import Customer
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product

# D-06: 10% pending, 25% confirmed, 50% shipped, 5% cancelled, 10% delivered
STATUS_DISTRIBUTION = (
    [OrderStatus.PENDING] * 10
    + [OrderStatus.CONFIRMED] * 25
    + [OrderStatus.SHIPPED] * 50
    + [OrderStatus.CANCELLED] * 5
    + [OrderStatus.DELIVERED] * 10
)


def _cluster_business_hours(now: datetime, days_back: int) -> datetime:
    """Sample a timestamp in the last `days_back` days, clustered into Mon-Fri 9-19 UTC+2.

    Weekends contribute ~25% as much traffic as weekdays.
    """
    while True:
        days = random.randint(0, days_back)
        candidate_date = (now - timedelta(days=days)).date()
        weekday = candidate_date.weekday()  # Mon=0 ... Sun=6
        if weekday >= 5:  # weekend
            if random.random() > 0.25:  # accept only 25% of weekend candidates
                continue
        # Hour: business cluster 9-19 (peak 11-15)
        if random.random() < 0.7:
            hour = random.choices(range(9, 20),
                                  weights=[1, 2, 3, 4, 5, 5, 4, 3, 2, 2, 1])[0]
        else:
            hour = random.randint(0, 23)  # off-hour scatter
        minute = random.randint(0, 59)
        # UTC+2 → subtract 2 to convert to UTC
        local_naive = datetime.combine(candidate_date, datetime.min.time()).replace(
            hour=hour, minute=minute, tzinfo=timezone(timedelta(hours=2))
        )
        return local_naive.astimezone(timezone.utc)


def generate_orders(
    fake: Faker, customers: list[Customer], products: list[Product], count: int,
) -> list[Order]:
    out = []
    now = datetime.now(timezone.utc)
    for i in range(count):
        cust = random.choice(customers)
        # 1-4 items per order
        n_items = random.choices([1, 2, 3, 4], weights=[40, 30, 20, 10])[0]
        chosen = random.sample(products, k=min(n_items, len(products)))
        items = []
        total = 0
        for prod in chosen:
            qty = random.choices([1, 2, 3], weights=[70, 25, 5])[0]
            snap = prod.discount_cents if prod.discount_cents is not None else prod.price_cents
            items.append(OrderItem(
                product_id=prod.id,
                product_slug=prod.slug,
                quantity=qty,
                price_cents_snapshot=snap,
            ))
            total += snap * qty

        status = random.choice(STATUS_DISTRIBUTION)
        placed_at = _cluster_business_hours(now, days_back=30)

        # Two deliberate outliers (D-06 / Pitfall #17)
        if i == 0:
            status = OrderStatus.SHIPPED
            placed_at = now - timedelta(days=21, hours=4)  # 3-week-old shipped
        elif i == 1:
            status = OrderStatus.CANCELLED
            placed_at = now.replace(hour=10, minute=15)    # same-day cancelled

        out.append(Order(
            customer_id=cust.id,
            customer_name=cust.name,      # denormalised snapshot per D-02
            customer_email=cust.email,    # denormalised snapshot per D-02
            status=status,
            total_cents=total,
            placed_at=placed_at,
            org_id=SINGLE_TENANT_ORG_ID,
            items=items,
        ))
    return out
```

### `app/seed/returns.py`

```python
# services/crm/app/seed/returns.py
import random
from datetime import timedelta
from faker import Faker

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.order import Order, OrderStatus
from app.models.return_ import Return, ReturnStatus
from app.seed.return_reasons import RETURN_REASONS


def generate_returns(fake: Faker, orders: list[Order]) -> list[Return]:
    """~10% of shipped orders → linked Return (~5 returns total for 50 orders)."""
    shipped = [o for o in orders if o.status == OrderStatus.SHIPPED]
    n_returns = max(1, len(shipped) // 10)
    chosen = random.sample(shipped, k=min(n_returns, len(shipped)))
    out = []
    for order in chosen:
        reason = random.choice(RETURN_REASONS)
        # Mostly "opened", a few "approved" for variety
        status = random.choices(
            [ReturnStatus.OPENED, ReturnStatus.APPROVED, ReturnStatus.RESOLVED],
            weights=[60, 25, 15],
        )[0]
        opened_at = order.placed_at + timedelta(days=random.randint(2, 14))
        out.append(Return(
            order_id=order.id,
            reason=reason,
            status=status,
            opened_at=opened_at,
            org_id=SINGLE_TENANT_ORG_ID,
        ))
    return out
```

### `app/seed/return_reasons.py` — curated, domain-appropriate

```python
# services/crm/app/seed/return_reasons.py
"""Curated return reasons for the maslotom.com health-food domain.
Mix of Ukrainian and English to mirror real customer support data.
"""

RETURN_REASONS: list[str] = [
    "Не сподобався смак",
    "Прийшов пошкодженим під час доставки",
    "Замовив неправильний розмір/обʼєм",
    "Алергічна реакція на склад",
    "Не відповідає опису на сайті",
    "Damaged packaging",
    "Wrong product delivered",
    "Quality below expectations",
    "Doesn't match the photos online",
    "Late delivery — no longer needed",
]
```

### Determinism verification

Two runs of `make seed-crm` MUST produce byte-identical row data. The check:

```bash
# Round 1
docker compose exec -T crm uv run python -m app.seed.run > /dev/null
docker compose exec -T postgres pg_dump -U agentkit -d agentkit_crm \
    --data-only --no-owner --no-privileges --column-inserts \
    -t products -t customers -t orders -t order_items -t returns \
    | sha256sum > /tmp/seed_round1.sha256

# Round 2
docker compose exec -T crm uv run python -m app.seed.run > /dev/null
docker compose exec -T postgres pg_dump -U agentkit -d agentkit_crm \
    --data-only --no-owner --no-privileges --column-inserts \
    -t products -t customers -t orders -t order_items -t returns \
    | sha256sum > /tmp/seed_round2.sha256

# Must match
diff /tmp/seed_round1.sha256 /tmp/seed_round2.sha256
```

This becomes the `tests/test_seed.py::test_determinism` check (using SQLAlchemy queries instead of pg_dump):

```python
@pytest.mark.asyncio
async def test_seed_is_deterministic(seeded_db_factory):
    async with seeded_db_factory() as session1:
        rows1 = await _fetch_all_data_hashes(session1)
    async with seeded_db_factory() as session2:
        rows2 = await _fetch_all_data_hashes(session2)
    assert rows1 == rows2, "Seed is not deterministic — same seed produced different data"
```

## Make Targets (concrete bodies)

The Phase 1 Makefile has placeholder bodies for `migrate-crm` and `seed-crm`, and NO `refresh-catalog`. Phase 2 fills these in:

```makefile
# Replace lines 136-137 (migrate-crm placeholder):
migrate-crm: ## Run Alembic migrations in the crm container (Phase 2)
	docker compose exec -T crm uv run alembic upgrade head

migrate-crm-revision: ## Generate a new Alembic revision in the crm container; usage: make migrate-crm-revision MSG="..."
	@test -n "$(MSG)" || (echo "Usage: make migrate-crm-revision MSG=\"description\"" && exit 1)
	docker compose exec -T crm uv run alembic revision --autogenerate -m "$(MSG)"

# Replace lines 141-142 (seed-crm placeholder):
seed-crm: migrate-crm ## Wipe-and-reseed the CRM database from seed/products.json + faker
	docker compose exec -T crm uv run python -m app.seed.run

# NEW (after seed-crm):
refresh-catalog: ## Re-parse maslotom.com (live) and rewrite seed/products.json + seed/images/
	docker compose exec -T crm uv run python scripts/parse_maslotom.py
	@echo "Catalog refreshed. Run 'make seed-crm' to reload the database."
```

### `.PHONY` block update

Add to the `.PHONY` lines near the top of the Data section:

```makefile
.PHONY: migrate seed migrate-backend migrate-crm migrate-crm-revision seed-crm seed-admin refresh-catalog
```

### Dependency ordering

- `seed-crm` depends on `migrate-crm` so a fresh `make demo` followed by `make seed-crm` works without an explicit migrate step.
- `refresh-catalog` does NOT depend on `seed-crm` — it just rewrites the fixture; the dev separately runs `make seed-crm` afterward to reload.
- Neither target depends on `make demo` — the planner adds a precondition check (assertion message) so a developer who hasn't started the stack gets a clear error:

```makefile
seed-crm: migrate-crm
	@docker compose ps -q crm 2>/dev/null | grep -q . || \
	 (echo "ERROR: crm container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T crm uv run python -m app.seed.run
```

### Why `docker compose exec -T` (not `docker compose run`)

Phase 1 D-08 locks the canonical execution environment as `docker compose exec -T <svc>` against an already-running container. This honors:

- The dev override mounts source — `exec` runs against the live mounted code.
- `run` would create a new ephemeral container that does NOT inherit the override mounts (without `--use-aliases` and similar flags).
- The dev container has `dev` extras installed; `exec` reuses that environment, `run` would do `uv sync --no-dev` again.

## infra/postgres/init.sql (NEW)

This file is mounted at `/docker-entrypoint-initdb.d/init.sql` in the Postgres container. **It runs ONCE on first volume initialisation** (when `pg_data` is empty). On `docker compose down -v` + re-up, the volume is wiped and the script runs again.

### Contents

```sql
-- infra/postgres/init.sql
-- Phase 2 (D-14): create both `agentkit` (Phase 3 backend) and `agentkit_crm` (Phase 2 CRM)
-- databases on first Postgres initialisation.
--
-- POSTGRES_DB=agentkit (from .env) is created BY the postgres entrypoint BEFORE this script
-- runs, so we only create the second one here. We also create the test DB used by Phase 2
-- integration tests (D-15).
--
-- This script is mounted via docker-compose.yml volumes:
--   ./infra/postgres/init.sql:/docker-entrypoint-initdb.d/init.sql:ro
--
-- Postgres does NOT support `CREATE DATABASE IF NOT EXISTS`. We use a DO block + dynamic SQL
-- which is the canonical idiom for idempotent database creation in Postgres init scripts.
-- (Strictly speaking idempotency is unnecessary here — this script only runs on a fresh
-- volume — but the DO block makes intent explicit and survives ad-hoc re-runs.)

\set ON_ERROR_STOP on

-- agentkit_crm — owned by the same role created by the entrypoint (POSTGRES_USER)
SELECT 'CREATE DATABASE agentkit_crm OWNER agentkit'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'agentkit_crm')\gexec

-- agentkit_crm_test — for the Phase 2 integration test suite (D-15)
SELECT 'CREATE DATABASE agentkit_crm_test OWNER agentkit'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'agentkit_crm_test')\gexec

-- (No CREATE DATABASE for `agentkit` — the postgres image entrypoint already creates it
--  from the POSTGRES_DB env var.)
```

### docker-compose.yml mount (Phase 2 edit to existing file)

Edit the existing `postgres` service `volumes:` block:

```yaml
postgres:
  image: postgres:17-alpine
  environment:
    POSTGRES_USER: ${POSTGRES_USER}
    POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    POSTGRES_DB: ${POSTGRES_DB}
  volumes:
    - pg_data:/var/lib/postgresql/data
    - ./infra/postgres/init.sql:/docker-entrypoint-initdb.d/init.sql:ro    # Phase 2 (D-14)
  # ... rest unchanged ...
```

### `.env.example` activation (Phase 2 edit to existing file)

Phase 1 left `CRM_DATABASE_URL` as a comment hint. Phase 2 activates it by un-commenting (line 20):

```bash
# Phase 1 calcified line (currently commented out at .env.example:20):
#   CRM_DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}_crm

# Phase 2 active line:
CRM_DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}_crm

# AND for tests (D-15):
CRM_TEST_DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_HOST}:${POSTGRES_PORT}/${POSTGRES_DB}_crm_test
```

The `${POSTGRES_DB}_crm` interpolation works in Compose's `env_file` reading (Compose substitutes), but pydantic-settings reads the resolved string. Verify by `docker compose exec -T crm env | grep CRM_DATABASE`.

### Idempotency caveat

`init.sql` runs ONCE per volume lifetime. If a developer manually runs `DROP DATABASE agentkit_crm`, the script will NOT re-run on next compose-up (because `pg_data` already exists). The recovery is `make clean && make demo` (`docker compose down -v` wipes the volume; init.sql re-runs).

Document this in `services/crm/README.md`:

> If you accidentally drop `agentkit_crm`, recover with `make clean && make demo && make migrate-crm && make seed-crm`. The `init.sql` script only runs on a fresh Postgres volume.

## Test Strategy

### `services/crm/tests/conftest.py` — Phase 2 fixtures

```python
# services/crm/tests/conftest.py
"""Pytest fixtures for the CRM Phase 2+ test suite.

Strategy (D-15):
- One real Postgres test database (`agentkit_crm_test`) created by infra/postgres/init.sql.
- Per-test transactional rollback so tests are isolated without DB recreation cost.
- Async client for endpoint tests via httpx.AsyncClient(app=app).
- A `seeded_db_factory` fixture that wraps app.seed.run for the determinism test.
"""

import os
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (AsyncEngine, AsyncSession,
                                     async_sessionmaker, create_async_engine)

from app.main import app
from app.models.base import Base


@pytest_asyncio.fixture(scope="session")
async def engine() -> AsyncIterator[AsyncEngine]:
    url = os.environ.get("CRM_TEST_DATABASE_URL")
    assert url, "CRM_TEST_DATABASE_URL must be set for tests"
    engine = create_async_engine(url, pool_pre_ping=True)
    # Run migrations against the test DB (cheaper than alembic upgrade for unit-suite)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Per-test transactional session. Roll back at the end."""
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as s:
        # Wipe between tests (cheaper than savepoint dance for ~5 tables)
        await s.execute(text(
            "TRUNCATE TABLE returns, order_items, orders, customers, products RESTART IDENTITY CASCADE"
        ))
        await s.commit()
        yield s


@pytest_asyncio.fixture
async def client(engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    """In-process async HTTP client wired to the test engine."""
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    app.state.engine = engine
    app.state.sessionmaker = sessionmaker
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
```

### `tests/test_products.py` — endpoint smoke

```python
# services/crm/tests/test_products.py
import pytest
from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.product import Product


@pytest.mark.asyncio
async def test_list_products_empty(client):
    r = await client.get("/api/products")
    assert r.status_code == 200
    body = r.json()
    assert body == {"items": [], "total": 0, "limit": 20, "offset": 0}


@pytest.mark.asyncio
async def test_get_product_404(client):
    r = await client.get("/api/products/no-such-product")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_list_products_with_filters(client, session):
    session.add_all([
        Product(slug="apple", name="Яблуко", price_cents=1000, in_stock=True,
                org_id=SINGLE_TENANT_ORG_ID),
        Product(slug="orange-out", name="Апельсин", price_cents=2000, in_stock=False,
                org_id=SINGLE_TENANT_ORG_ID),
    ])
    await session.commit()

    r = await client.get("/api/products?in_stock=true")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 1
    assert items[0]["slug"] == "apple"

    r = await client.get("/api/products?max_price_cents=1500")
    assert {it["slug"] for it in r.json()["items"]} == {"apple"}

    r = await client.get("/api/products?q=Апельсин")
    assert {it["slug"] for it in r.json()["items"]} == {"orange-out"}
```

### `tests/test_orders.py` — happy path + cancel guards

```python
# services/crm/tests/test_orders.py — sketch
@pytest.mark.asyncio
async def test_place_order_happy_path(client, session): ...

@pytest.mark.asyncio
async def test_cancel_order_409_when_shipped(client, session):
    """D-08: cancel returns 409 when order is in {CANCELLED, SHIPPED}."""
    ...

@pytest.mark.asyncio
async def test_list_orders_by_customer_name_ilike(client, session):
    """D-02: case-insensitive ILIKE on denormalised Order.customer_name."""
    ...
```

### `tests/test_returns.py`

```python
# services/crm/tests/test_returns.py
@pytest.mark.asyncio
async def test_create_return_happy_path(client, session): ...

@pytest.mark.asyncio
async def test_create_return_409_when_one_exists(client, session):
    """D-09: only one Return per Order in v1."""
    ...
```

### `tests/test_seed.py` — determinism

```python
# services/crm/tests/test_seed.py
import hashlib
import json
import pytest
from sqlalchemy import select

from app.models.product import Product
from app.models.customer import Customer
from app.models.order import Order


async def _fingerprint(session) -> str:
    """Hash all rows in deterministic order. Two runs → same hash."""
    rows = []
    for cls, sortkey in [(Product, "slug"), (Customer, "email"), (Order, "id")]:
        objs = (await session.execute(
            select(cls).order_by(getattr(cls, sortkey))
        )).scalars().all()
        for obj in objs:
            d = {c.name: getattr(obj, c.name) for c in cls.__table__.columns}
            rows.append((cls.__name__, json.dumps(d, sort_keys=True, default=str)))
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


@pytest.mark.asyncio
async def test_seed_is_deterministic(session, run_seed):
    await run_seed(session)
    fp1 = await _fingerprint(session)

    await run_seed(session)
    fp2 = await _fingerprint(session)

    assert fp1 == fp2, "Seed is not deterministic"
```

### `tests/test_parser.py` — unit tests against captured response

```python
# services/crm/tests/test_parser.py
"""Unit tests for the adapted parser.

Strategy: capture a sample maslotom.com response in tests/fixtures/sample_product_response.json
and run the parser's transform functions against it offline. The Live HTTP path is NOT tested
here (tested manually via `make refresh-catalog`).
"""

import json
from pathlib import Path

import pytest
from scripts.parse_maslotom import (
    derive_slug, parse_price_cents, derive_in_stock,
)


def test_derive_slug():
    assert derive_slug("https://maslotom.com/product/foo-bar") == "foo-bar"
    assert derive_slug("https://maslotom.com/product/foo-bar/") == "foo-bar"


@pytest.mark.parametrize("input_str,expected", [
    ("80 грн", 8000),
    ("1234 грн", 123400),
    ("1234,56 грн", 123456),
    ("1234.56 грн", 123456),
    ("", None),
    (None, None),
    (False, None),
    ("грн", None),
])
def test_parse_price_cents(input_str, expected):
    assert parse_price_cents(input_str) == expected


@pytest.mark.parametrize("status,expected", [
    ("In Stock", True),
    ("2-3 Days", True),
    ("Pre-order", True),
    ("Out of Stock", False),
    ("Sold Out", False),
    ("", True),     # default optimistic
    (None, True),
])
def test_derive_in_stock(status, expected):
    assert derive_in_stock(status) is expected


def test_full_transform_against_sample():
    """Load a captured live response and verify the parser produces a CRM-shape row."""
    sample = json.loads((Path(__file__).parent / "fixtures" / "sample_product_response.json").read_text(encoding="utf-8"))
    # Pipe through the parser's extract_product_data + extract_final_fields equivalents
    # ... assert the resulting dict has keys: slug, name, kbju, volume, composition,
    #     price_cents, discount_cents, in_stock, image_filename
    ...
```

The fixture `tests/fixtures/sample_product_response.json` is captured ONCE during planning by running:

```bash
curl -s "https://maslotom.com/api/index.php?route=api/product&product_seo=plitochka-z-matcheju-ta-katayifi&lang=uk&limit=2000" \
  > services/crm/tests/fixtures/sample_product_response.json
```

This freezes a known-good payload so the parser test is offline + deterministic.

### `tests/test_no_backend_import.py` — architectural seam guard

```python
# services/crm/tests/test_no_backend_import.py
"""Pitfall #14 architectural seam: services/backend/ MUST NOT import services/crm/.

This is a static check (no need to start either app). Walks services/backend/ files
looking for any `from services.crm` or `import services.crm` or `from app.models`-style
imports that would only resolve if both services share a sys.path.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_SRC = REPO_ROOT / "services" / "backend"


def test_backend_does_not_import_crm_models():
    if not BACKEND_SRC.exists():
        # Phase 2 runs before Phase 3 backend exists — skip gracefully
        import pytest
        pytest.skip("services/backend/ does not exist yet (Phase 3)")

    forbidden_patterns = [
        re.compile(r"^\s*from\s+services\.crm\b", re.M),
        re.compile(r"^\s*import\s+services\.crm\b", re.M),
        # If backend ever reaches into ../crm/app/, that's a violation too
        re.compile(r"from\s+\.\.\s*crm", re.M),
    ]
    violations = []
    for py in BACKEND_SRC.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        for pat in forbidden_patterns:
            if pat.search(text):
                violations.append((py.relative_to(REPO_ROOT), pat.pattern))
    assert not violations, (
        f"Pitfall #14 violation: backend imports CRM models. Violations: {violations}"
    )
```

This test passes vacuously in Phase 2 (backend doesn't exist yet) but fires loudly in Phase 3 if BEND-* tasks accidentally reach across the seam.

### "Delete `services/crm/`" smoke test (SC5)

NOT a Python test — a Make target the planner adds:

```makefile
verify-seam: ## Verify deleting services/crm/ leaves the rest buildable (Pitfall #14 smoke test)
	@echo "Simulating fork: removing services/crm/ + crm Compose blocks ..."
	@rm -rf /tmp/agentkit_seam_test
	@cp -R . /tmp/agentkit_seam_test
	@cd /tmp/agentkit_seam_test && \
	  rm -rf services/crm && \
	  python3 -c "import yaml; \
	    d = yaml.safe_load(open('docker-compose.yml')); \
	    d['services'].pop('crm', None); \
	    yaml.safe_dump(d, open('docker-compose.yml','w'))" && \
	  python3 -c "import yaml; \
	    d = yaml.safe_load(open('docker-compose.override.yml')); \
	    d['services'].pop('crm', None); \
	    yaml.safe_dump(d, open('docker-compose.override.yml','w'))" && \
	  docker compose -f docker-compose.yml config --quiet
	@echo "PASS: docker-compose.yml is valid without services/crm/"
	@rm -rf /tmp/agentkit_seam_test
```

This is the SC5 verification: if removing `services/crm/` + the Compose blocks leaves the rest valid, the seam holds.

## Healthcheck & Readiness Upgrade

The Phase 1 stub returns `{"ok": True}` for both `/health` and `/ready`. Phase 2 keeps `/health` as-is (process liveness — no DB probe; per Phase 1 D-02 / WR-09 fix) and upgrades `/ready` to actually probe the CRM Postgres pool.

```python
# services/crm/app/routers/health.py
from fastapi import APIRouter, Request, Response, status
from sqlalchemy import text

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, bool]:
    """Liveness probe — process is up. NO dependency probe (Pitfall: DB outage
    should not cause Docker to flap the container)."""
    return {"ok": True}


@router.get("/ready")
async def ready(request: Request, response: Response) -> dict[str, bool]:
    """Readiness probe — Postgres is reachable via the async pool. Returns 503
    if not (so Compose's depends_on `condition: service_healthy` can gate on it).
    """
    sessionmaker = request.app.state.sessionmaker
    try:
        async with sessionmaker() as session:
            await session.execute(text("SELECT 1"))
        return {"ok": True}
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"ok": False}
```

### Dockerfile HEALTHCHECK — leave on `/health`

The Phase 1 Dockerfile HEALTHCHECK probes `/health`. **Do NOT switch it to `/ready`** in Phase 2.

**Reason:** Docker's HEALTHCHECK should answer "is this container alive?" not "are its dependencies alive?". If `/ready` is wired to HEALTHCHECK and Postgres flaps, Docker will mark the CRM unhealthy and (depending on Compose health-aware policies) try to restart it — turning a transient DB blip into a cascading restart loop. Keep liveness and readiness separated:

- `/health` → Docker HEALTHCHECK + load-balancer liveness probe.
- `/ready` → Backend tools (Phase 5) check before issuing requests; Compose `depends_on: condition: service_healthy` is satisfied by EITHER (Compose health is `/health`, but startup ordering already waits for postgres).

If a future phase wants finer-grained service-mesh-style readiness, that's a Phase 8 concern.

### docker-compose.yml — no changes needed

The `crm` service block already has `depends_on: postgres: condition: service_healthy`. The Postgres healthcheck is `pg_isready`. That's enough — once Postgres is healthy, the CRM container starts, the Phase 2 lifespan opens the engine, and `/ready` works.

## Pitfalls (additive to documented #9 / #14 / #17)

These are NOT in PITFALLS.md but the planner should write tasks that explicitly mitigate each.

### Additive Pitfall A — Faker has TWO seed mechanisms; `random.seed()` is separate

**What goes wrong:** A developer calls `Faker.seed(42)` AND uses `random.choices(...)` for status distribution. The Faker output is reproducible, but the `random` calls vary run to run because `Faker.seed_instance` does NOT seed Python's stdlib `random`. The determinism check fails.

**Mitigation:** In `app/seed/run.py`, seed BOTH:

```python
Faker.seed(SEED)            # global Faker (class-level)
fake.seed_instance(SEED)    # instance-level (this Faker instance)
random.seed(SEED)           # stdlib random (used by `random.choices`, `random.sample`)
```

[VERIFIED: faker docs — `Faker.seed()` is a classmethod that seeds the SHARED faker random; `seed_instance()` is per-instance; neither touches `random.seed`.]

**Verification:** `tests/test_seed.py::test_seed_is_deterministic` catches this.

### Additive Pitfall B — Postgres ENUMs are awkward to evolve

**What goes wrong:** Phase 2 ships `OrderStatus = {pending, confirmed, shipped, cancelled, delivered}`. A future phase wants to add `REFUNDED`. SQLAlchemy autogenerate won't emit `ALTER TYPE order_status ADD VALUE 'refunded'` correctly — it tries to drop and recreate the type, which fails because columns reference it. Manual migration required.

**Mitigation:** Document the locked enum sets in `services/crm/scripts/README.md` with a "to add a value, hand-write the migration" callout. Phase 2's enum sets are FROZEN per D-06 / D-09 — no need to evolve in v1.

**Alternative:** Use `String + CHECK constraint` instead of native ENUM. More flexible, but the SQLAlchemy `Mapped[OrderStatus]` ergonomics suffer. **Recommend native ENUM for v1; flag the trade-off in the README.**

### Additive Pitfall C — asyncpg URL vs Alembic sync URL confusion

**What goes wrong:** Some Alembic tutorials show `sqlalchemy.url = postgresql://...` (sync). With our `postgresql+asyncpg://` URL, Alembic's offline mode (`alembic upgrade head --sql`) generates incorrect SQL because asyncpg's dialect differs subtly from psycopg2 in autogenerate output (e.g. `JSONB` rendering).

**Mitigation:** The env.py above uses `async_engine_from_config` (NOT `engine_from_config`) and reads the SAME `postgresql+asyncpg://` URL the app uses. Online mode runs against the live DB — autogenerate output reflects what Postgres actually sees, not what asyncpg dialect generates. This is correct.

**Caveat:** Don't run `alembic upgrade head --sql` (offline mode) for this project — always run online (`alembic upgrade head` against a reachable DB). Document in `services/crm/README.md`.

### Additive Pitfall D — FastAPI lifespan + async engine disposal ordering

**What goes wrong:** A developer adds extra `try/except` around `engine = create_async_engine(...)` in lifespan startup. If startup fails mid-way (e.g. bad URL), the partial state in `app.state` is read by `/ready` and crashes with AttributeError on `app.state.sessionmaker`.

**Mitigation:** Keep lifespan startup atomic — no per-step try/except. If `create_async_engine` fails, FastAPI bubbles the exception and refuses to start (which is correct — `pydantic-settings` will have caught a bad URL even earlier). The `/ready` endpoint then never runs because the app didn't accept connections.

### Additive Pitfall E — Docker volume mount permissions for `/app/runtime_images/`

**What goes wrong:** The Phase 1 Dockerfile creates user `app` (UID by default ~1000). If the planner adds a Docker volume mount for runtime images (D-13 option b), the volume is owned by root, and the `app` user can't write to it during seed.

**Mitigation:** Use D-13 option (a) — no volume; seed copies into a directory baked into the image. The Dockerfile addition `RUN mkdir -p /app/runtime_images && chown app:app /app/runtime_images` ensures correct ownership. If a future phase wants persistence across `docker compose down`, they'll need a `chown -R app:app` init step on the volume.

### Additive Pitfall F — Russian/Ukrainian text encoding through the full pipeline

**What goes wrong:** Cyrillic text passes through 4 hops: maslotom.com (UTF-8 JSON) → parser (file write) → JSON fixture → Postgres → JSON response. Any hop that defaults to ASCII drops or mangles characters.

**Mitigation:** Verified safe paths:
- `requests` returns bytes; `r.json()` decodes per the response `charset=utf-8` header.
- `json.dump(..., ensure_ascii=False, indent=2, encoding="utf-8")` — DO NOT omit `ensure_ascii=False` (default writes `\uXXXX` escapes).
- Postgres `agentkit_crm` is created by Postgres 17 default which is UTF-8 (verify in `init.sql`: `\l` shows `Encoding | UTF8`).
- FastAPI returns `Content-Type: application/json; charset=utf-8` by default.
- `tests/test_products.py` should include an assertion that `r.json()["items"][0]["name"]` round-trips Cyrillic correctly.

**Verification test:**

```python
@pytest.mark.asyncio
async def test_cyrillic_round_trip(client, session):
    session.add(Product(slug="test", name="Плиточка з матчею", price_cents=8000,
                        in_stock=True, org_id=SINGLE_TENANT_ORG_ID))
    await session.commit()
    r = await client.get("/api/products/test")
    assert r.json()["name"] == "Плиточка з матчею"
```

### Additive Pitfall G — Pre-commit Ruff lockstep when adding deps (Phase 1 Pitfall F)

**What goes wrong:** Adding `sqlalchemy`, `asyncpg`, etc. to `services/crm/pyproject.toml` looks innocuous, but if any tool version moves (especially Ruff), the per-service `pyproject.toml` and root `.pre-commit-config.yaml` drift. Phase 1 Plan 11 had to fix exactly this.

**Mitigation:** Phase 2 does NOT bump Ruff. The `==0.15.12` exact pin in `services/crm/pyproject.toml` line 18 must match `.pre-commit-config.yaml` line 38 (`rev: v0.15.12`). The planner adds a Wave 0 verification step:

```bash
# Verify Ruff lockstep
grep -E '^\s*(ruff|rev: v)' .pre-commit-config.yaml services/crm/pyproject.toml
# Both lines should show 0.15.12
```

### Additive Pitfall H — `Faker(['uk_UA']).unique` exhaustion

**What goes wrong:** `fake.unique.email()` for too many customers exhausts the pool of unique emails generated by faker's locale. Faker raises `UniquenessException` when it can't satisfy the request.

**Mitigation:** With ~18 customers and `uk_UA` locale, exhaustion is extremely unlikely. But add a safety net:

```python
try:
    email = fake.unique.email()
except Exception:
    email = f"customer-{uuid.uuid4().hex[:8]}@demo.local"
```

Or seed at lower count (15) and document the limit in `app/seed/customers.py`.

### Additive Pitfall I — `pytest-asyncio` mode 'auto' requires async fixtures to use `@pytest_asyncio.fixture`

**What goes wrong:** With `asyncio_mode = "auto"`, plain `@pytest.fixture` decorators on `async def` fixture functions cause the fixture to be skipped silently. Tests then fail with `AttributeError` on the missing fixture value.

**Mitigation:** Always use `@pytest_asyncio.fixture` (NOT `@pytest.fixture`) on `async def` fixtures. Phase 1 stub already sets `asyncio_mode = "auto"` in `pyproject.toml`.

[CITED: pytest-asyncio 1.x docs — `pytest_asyncio.fixture` is the correct decorator under `mode='auto'` for fixtures with explicit setup/teardown.]

## Validation Architecture

> Generated per workflow.nyquist_validation = true. Provides Nyquist-style validation requirements the planner uses to populate VALIDATION.md.

### Test Framework

| Property | Value |
|----------|-------|
| Framework | `pytest 8.x` + `pytest-asyncio 1.3.0` (mode = `auto`) + `httpx 0.28.1` `AsyncClient` |
| Config file | `services/crm/pyproject.toml` `[tool.pytest.ini_options]` (already in Phase 1 stub) |
| Quick run command | `docker compose exec -T crm uv run pytest -x --tb=short` |
| Full suite command | `docker compose exec -T crm uv run pytest -v` (≈30s expected) |
| Lint command | `docker compose exec -T crm uv run ruff check . && docker compose exec -T crm uv run mypy app` |
| Format command | `docker compose exec -T crm uv run ruff format .` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| CRM-01 | CRM is a separate FastAPI service with own Postgres + Alembic | architectural | `docker compose exec -T crm uv run pytest tests/test_no_backend_import.py -v` | ❌ Wave 0 (test file is new) |
| CRM-01 | "Delete `services/crm/`" smoke (SC5) | architectural | `make verify-seam` | ❌ Wave 0 (Make target is new) |
| CRM-02 | Data model derived from parser shape (Product / Customer / Order / OrderItem / Return) | unit | `docker compose exec -T crm uv run pytest tests/test_parser.py -v` | ❌ Wave 0 (test file is new) |
| CRM-02 | Cyrillic round-trip through DB → JSON | integration | `docker compose exec -T crm uv run pytest tests/test_products.py::test_cyrillic_round_trip -v` | ❌ Wave 0 |
| CRM-03 | Catalog endpoints (list w/ filters + pagination, detail) | integration | `docker compose exec -T crm uv run pytest tests/test_products.py -v` | ❌ Wave 0 |
| CRM-04 | Order endpoints (place / get / list-by-customer / cancel) + 409 cancel guard | integration | `docker compose exec -T crm uv run pytest tests/test_orders.py -v` | ❌ Wave 0 |
| CRM-05 | Return endpoints (create + get; 409 on duplicate) | integration | `docker compose exec -T crm uv run pytest tests/test_returns.py -v` | ❌ Wave 0 |
| CRM-06 | ~~/faqs endpoint~~ — REMOVED by user direction | n/a | n/a (planner removes from REQUIREMENTS.md / ROADMAP / Phase 5 AI-03) | n/a |
| CRM-07 | `make seed-crm` produces 50+ products + customers + orders distributed across last 30 days, deterministic | integration | `docker compose exec -T crm uv run pytest tests/test_seed.py -v` (includes `test_seed_is_deterministic`) | ❌ Wave 0 |
| CRM-08 | CRM reachable on docker network, not external in demo profile | smoke | `make demo && docker compose exec backend curl -sf http://crm:8000/api/products && ! curl -sf -m 2 http://localhost:8001/api/products` (when demo profile is active) | partial — `make demo` exists from Phase 1 |

### Build / Lint / Format Gates (per task commit + per wave merge)

| Gate | Command | When |
|------|---------|------|
| Ruff lint | `make lint-crm` | Per-task commit (pre-commit hook fires) + per-wave merge |
| Ruff format | `make fmt-crm` | Per-task commit |
| mypy strict | `make lint-crm` (includes mypy) | Per-task commit + per-wave merge |
| Pre-commit (gitleaks, ban-runner-run-sync, trailing-whitespace, etc.) | `pre-commit run --files <changed>` (auto on `git commit`) | Per-task commit |
| Migration autogenerate produces non-empty `op.create_table` calls | `grep -c "op.create_table" services/crm/alembic/versions/*_initial_schema.py` | Wave 1 merge (after migration generated) |
| All 5 tables present in migration | `for t in products customers orders order_items returns; do grep -q "create_table.*['\"]${t}['\"]" services/crm/alembic/versions/*_initial_schema.py; done` | Wave 1 merge |
| Cyrillic round-trip through DB | `pytest tests/test_products.py::test_cyrillic_round_trip` | Wave 3 merge |
| Determinism check | `pytest tests/test_seed.py::test_seed_is_deterministic` | Wave 5 merge |
| `delete services/crm/` smoke | `make verify-seam` | Wave 6 merge (final SC5 gate) |
| `make demo` keeps booting all 6 containers healthy | `make demo && sleep 30 && docker compose ps --format json \| jq -r '.[] \| select(.Health != "healthy" and .Health != "") \| .Name'` should be empty | Per-wave merge + phase gate |

### Sampling Rate (per workflow.nyquist_validation)

- **Per task commit:** `make lint-crm` + `pytest tests/<file_touched>.py -x` (fast iteration; ≤10s per loop)
- **Per wave merge:** Full `make test-crm` + relevant smoke (e.g. `make migrate-crm` after Wave 1; `make seed-crm` after Wave 5)
- **Phase gate:** All of the above PLUS `make demo` cold-start verification PLUS `make verify-seam` PLUS the Cyrillic round-trip and determinism tests must be GREEN before `/gsd-verify-work` declares Phase 2 complete.

### Wave 0 Gaps (test infrastructure NOT yet present)

- [ ] `services/crm/tests/conftest.py` — replace Phase 1 placeholder with: `engine`, `session`, `client` fixtures (sketches above)
- [ ] `services/crm/tests/test_products.py` — endpoint smoke for `/api/products` list + filters + detail
- [ ] `services/crm/tests/test_orders.py` — endpoint smoke for `/api/orders` + cancel 409 guard
- [ ] `services/crm/tests/test_returns.py` — endpoint smoke for `/api/returns`
- [ ] `services/crm/tests/test_customers.py` — endpoint smoke for `/api/customers/{id}`
- [ ] `services/crm/tests/test_seed.py` — determinism check via row hashing
- [ ] `services/crm/tests/test_parser.py` — unit tests for `derive_slug`, `parse_price_cents`, `derive_in_stock`, full transform against captured fixture
- [ ] `services/crm/tests/test_no_backend_import.py` — architectural seam guard (passes vacuously in Phase 2; fires in Phase 3 if violated)
- [ ] `services/crm/tests/fixtures/sample_product_response.json` — captured live response (committed; offline-safe)
- [ ] `Makefile` `verify-seam` target — `delete services/crm/` smoke
- [ ] `make seed-crm` precondition check (crm container running; clear error if not)

**No framework install needed** — pytest + pytest-asyncio + httpx are already in the Phase 1 dev extras. The Phase 2 dep additions (sqlalchemy, faker, polyfactory) are runtime/test deps, not test framework.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker | All `docker compose` commands | yes | 28.2.2 | none — required |
| `pg_isready` | Postgres health probe (already wired) | yes | host has it; container has it via postgres image | — |
| Python 3.13 (host) | Optional host-side IDE / `uv sync` for Phase 2 dep additions | yes | 3.13.8 | dev override does `uv sync --extra dev` inside container — host install is convenience only |
| Internet access to `maslotom.com` | `make refresh-catalog` only | assumed available; verified live during research (HTTP 200, JSON returned with Cyrillic content) | — | If unreachable, use the committed `services/crm/seed/products.json` from a prior refresh; `make seed-crm` is offline-safe |
| Postgres 17 | `agentkit_crm` DB host | yes (via `make demo`) | 17 (alpine) | none — required for `make seed-crm`, tests, etc. |
| `uv` (in container) | All `uv run ...` invocations from Make targets | yes (Phase 1 CR-01 fix shipped `uv` in runtime image) | 0.9.x | none — required |

**No missing dependencies that block execution.** Phase 2 runs against `make demo` (DEF-01-01 unresolved keeps `make dev` blocked, but `make demo` is the working flow per Phase 1 deferred items).

## Security Domain

> Required when `security_enforcement: true` in config. Phase 2 has minimal attack surface — CRM is open by design, only reachable on the internal `data` network.

### Applicable ASVS Categories (Level 1)

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V1 Architecture | yes | Pitfall #14 architectural seam: separate DB, no shared `Base`, HTTP-only coupling enforced by `tests/test_no_backend_import.py` |
| V2 Authentication | no | D-11: CRM is open by design; reachable only on internal `data` Compose network. FORK_CHECKLIST §1 calls out adding auth on swap. |
| V3 Session Management | no | No sessions — every request is independent |
| V4 Access Control | no | Single-tenant, single org_id (FOUND-06 ADR). No per-resource auth in v1. |
| V5 Input Validation | yes | Pydantic v2 `extra='forbid'` on every write payload (Pitfall #5 anticipation); `Field(ge=, le=, max_length=)` on user-supplied params |
| V6 Cryptography | no | No crypto in CRM — no passwords, no tokens, no signing |
| V7 Error Handling | yes | FastAPI `HTTPException` with safe messages (no stack traces); Pydantic returns 422 with structured error body |
| V8 Data Protection | no | No PII beyond name + email of fictional faker customers; no payment data ever |
| V9 Communications | partial | All HTTP, no TLS termination at the CRM layer (D-11 — internal network only). FORK_CHECKLIST §1 covers production swap. |
| V11 Business Logic | yes | D-08 (cancel guard 409 on bad state), D-09 (one return per order 409 on duplicate) — server-side state machine enforcement |
| V12 Files / Resources | yes | StaticFiles built-in `os.commonpath` directory-traversal protection (verified above); image extension allowlist in parser |
| V13 API | yes | OpenAPI auto-generated by FastAPI; consistent error shapes; explicit `extra='forbid'` |
| V14 Configuration | yes | All config via `.env` + pydantic-settings; no hard-coded URLs / passwords; `init.sql` runs once on volume init (no privileged container access during runtime) |

### Known Threat Patterns for {FastAPI + asyncpg + Pydantic v2}

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| SQL injection via search query (`q` param ILIKE) | Tampering | SQLAlchemy parameterised queries (`.where(Product.name.ilike(like))` — `like` is a bind parameter); never f-string-build SQL |
| Path traversal on `/api/images/{slug}.{ext}` | Information Disclosure | Built-in `StaticFiles` `os.commonpath` guard (verified); slug coming from URL is never `os.path.join`-ed manually |
| Pydantic validation bypass via extra fields | Tampering | `extra='forbid'` on every write payload model |
| Unbounded request causing DB exhaustion | DoS | `Query(le=100)` on `limit`; `Query(max_length=200)` on `q`; `Query(min_length=1, max_length=20)` on order items list |
| Cross-DB write attempt from backend | Tampering | Pitfall #14 architectural seam — backend has no SQLAlchemy session pointing at `agentkit_crm`; only HTTP via Phase 5 client |
| Open CRM endpoints on the public internet | Information Disclosure / Tampering | D-11: only `app + data` Compose networks; demo profile does NOT expose host port 8001 (or, if it does for dev convenience, document `FORK_CHECKLIST` §1 swap) |
| Unicode normalisation drift | Tampering | Postgres UTF-8 + JSON `ensure_ascii=False` round-trip — verified by `test_cyrillic_round_trip` |
| Image filename collision via slug variant | Tampering | `slug` is unique by FK + by parser-derived natural key; same slug can't yield two image files |

**Production posture deviations** (documented for FORK_CHECKLIST §1):
- Add auth on every CRM endpoint (mutual TLS, API key, or proxy auth)
- Rate limiting per client
- Image CDN with cache headers
- Read-only replicas for the `agentkit_crm` DB

## Open Questions (RESOLVED)

After this research, only one minor open question remained for the planner:

1. **Should `seed/images/` be `.gitignore`d during early planning iteration?**
   - What we know: D-04 says both fixture JSON and downloaded images are committed so `make demo` works fully offline.
   - What's unclear: Until `make refresh-catalog` runs once, the directory is empty. Committing an empty `seed/images/.gitkeep` is fine; committing 50 PNG files (~2.5 MB) is the steady-state.
   - Recommendation: Plan a Wave-0 task that runs `make refresh-catalog` once during Phase 2 execution and commits the resulting fixture + images. The planner can structure this as: (a) implement the parser, (b) run it, (c) commit results, (d) seeder + tests can use the committed data. If the executor cannot reach `maslotom.com`, fall back to a hand-written 5-product `seed/products.json` for the test loop and flag the catalog refresh for human follow-up.

   **RESOLVED:** Plan 03 commits a `.gitkeep` to `services/crm/seed/images/` to keep the directory in git from Wave 0. Plan 08 then runs `make refresh-catalog` (or its equivalent direct invocation) and commits the resulting `services/crm/seed/products.json` plus the downloaded images, REPLACING the placeholders. The fixture JSON and images are tracked in the repo so `make demo` works fully offline after the first refresh. The hand-written 5-product fallback is documented in Plan 08 Task 3 as the operator escape hatch when `maslotom.com` is unreachable. **No `.gitignore` entry is needed for `seed/images/`.**

Everything else (D-13 image-storage shape, D-15 test posture, etc.) is RECOMMENDED above with clear rationale.

## Sources

### Primary (HIGH confidence)

- **Context7 `/websites/alembic_sqlalchemy`** — fetched async env.py cookbook + `set_main_option` `%`-escape pattern. The verbatim pattern in §"Alembic Async Migration Pattern" derives from the cookbook entry titled "Update env.py for Async Migrations" and the SQLAlchemy URL escape entry titled "Escape SQLAlchemy URL for ConfigParser".
- **Context7 `/websites/fastapi_tiangolo`** — fetched `tutorial/static-files`, `tutorial/lifespan`, `tutorial/dependencies/dependencies-with-yield`, `reference/staticfiles` (`lookup_path` source). All Pattern 3, 4, 6 above.
- **Context7 `/websites/sqlalchemy_en_20`** — fetched `async_sessionmaker` example, `Mapped[Status]` enum mapping, `engine.dispose()` shutdown pattern. Pattern 1, 2.
- **PyPI registry queries** (`pip index versions <pkg>`) on 2026-05-02 — verified: `alembic 1.18.4`, `sqlalchemy 2.0.49`, `asyncpg 0.31.0`, `pydantic-settings 2.14.0`, `requests 2.33.1`, `faker 40.15.0`, `polyfactory 3.3.0`, `pytest-asyncio 1.3.0`, `httpx 0.28.1`.
- **Live `curl https://maslotom.com/api/index.php?route=api/product&product_seo=plitochka-z-matcheju-ta-katayifi&lang=uk`** on 2026-05-02 — confirmed actual API response shape: `image` is an absolute URL (`.png` or `.jpg.png`), `price` is a string with " грн" suffix, `special` is `False` or a price string, `stock_status` is a descriptive string like `"2-3 Days"`. Three CONTEXT.md crib-table assumptions corrected based on this verification.
- **`.planning/research/PITFALLS.md` §9, §14, §17** — primary source for the three load-bearing pitfalls Phase 2 must mitigate.
- **`.planning/research/ARCHITECTURE.md` §6 "CRM ↔ Backend Contract"** — domain model + REST surface table consistent with D-01..D-09.
- **`docs/adr/0001-org-id-convention.md`** — column shape recipe applied verbatim in Pattern 1.
- **CONTEXT.md (Phase 2)** — 16 user decisions, code context, deferred items.

### Secondary (MEDIUM confidence)

- **Phase 1 `01-CONTEXT.md` decisions D-04, D-07, D-08, D-12** — Make naming and execution pattern carryforward.
- **Phase 1 `deferred-items.md` DEF-01-01** — `make dev` is broken; Phase 2 runs against `make demo`.
- **CONTEXT.md crib table** — corrected for `price` parsing and `stock_status` mapping based on live API verification (the crib's `parser.price * 100` and `"in_stock"` literal assumption are wrong).

### Tertiary (LOW confidence — flagged)

None — every pattern in this document has Context7 or live-verification backing.

## Project Constraints (from CLAUDE.md)

The following CLAUDE.md directives constrain Phase 2 implementation:

- **GSD Workflow Enforcement** — All file edits in Phase 2 must flow through `/gsd-execute-phase` (or for hotfixes, `/gsd-quick`). The planner's PLAN.md tasks ARE the entry point.
- **`.env` is the only config source.** Every service reads via `pydantic-settings`. Phase 2 ALL config (DB URL, image dirs) flows through `app/config.py` Settings.
- **`org_id` on every persistence model from day one** — applied to Product, Customer, Order, OrderItem, Return per ADR 0001.
- **Don't wrap ChatKit / Agents SDK primitives.** N/A in Phase 2 — no AI in CRM.
- **Tool input models use concrete typed fields with `model_config = ConfigDict(extra='forbid')`.** Even though Phase 5 builds the `function_tool`s, Phase 2 sets the precedent: every Pydantic write schema in `app/schemas/` uses `extra='forbid'`.
- **Single-worker uvicorn in v1.** N/A specifically for CRM (it's not orchestrating WS), but the convention holds — no horizontal scaling assumptions in v1.
- **REST default; WebSocket only for the admin live conversation-detail stream.** CRM is REST-only — no WS.
- **Dummy CRM lives in its own Postgres schema with its own `Base` and its own Alembic.** Coupling is HTTP-only via `function_tool`s in a deletable `crm_tools/` module. **This is the load-bearing constraint Phase 2 implements.**

## Metadata

**Confidence breakdown:**
- Standard stack — HIGH — every package version verified against PyPI on the research date.
- Alembic async pattern — HIGH — Context7 official docs verified; mitigations 1-4 are textbook PITFALLS.md #9 prescriptions.
- SQLAlchemy 2 model patterns — HIGH — Context7 docs.sqlalchemy.org/en/20 verified; ADR 0001 recipe applied.
- FastAPI structure — HIGH — Context7 fastapi.tiangolo.com verified; `StaticFiles` source-code-level confirmed.
- Adapted parser — HIGH — live API verification confirmed actual response shapes (corrected 3 CONTEXT.md crib assumptions).
- Faker seed strategy — HIGH for the locale (`uk_UA` exists in faker), MEDIUM for the exact business-hours-clustering algorithm (planner can tune; the shape is right).
- Make targets — HIGH — bodies derived directly from Phase 1 D-07/D-08 conventions.
- `infra/postgres/init.sql` — HIGH — `\gexec` pattern is the canonical Postgres idiom.
- Test posture — HIGH — pytest-asyncio + httpx ASGITransport is the FastAPI-recommended pattern.
- Healthcheck split — HIGH — Phase 1 D-02 / WR-09 explicitly establishes the `/health` (no DB) vs `/ready` (DB) split.
- Pitfalls (additive) — HIGH for A, B, C, D, F, G, I; MEDIUM for E (depends on D-13 option chosen) and H (faker uniqueness behaviour).

**Research date:** 2026-05-02
**Valid until:** 2026-06-02 (~30 days for stable backend stack; the Alembic / SQLAlchemy / FastAPI / asyncpg versions move slowly)

## RESEARCH COMPLETE
