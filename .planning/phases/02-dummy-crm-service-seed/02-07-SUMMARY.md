---
phase: 02-dummy-crm-service-seed
plan: 07
subsystem: api

tags: [fastapi, sqlalchemy, async, pydantic-v2, rest, pagination, ilike, http-status]

# Dependency graph
requires:
  - phase: 02-dummy-crm-service-seed
    provides: "Plan 04 SQLAlchemy ORM (Customer, Product, Order, OrderItem, Return + OrderStatus/ReturnStatus enums + D-09 UNIQUE on Return.order_id); Plan 06 router stubs + Pydantic v2 schemas (ProductRead, OrderCreate/OrderRead/OrderItemCreate/OrderItemRead, ReturnCreate/ReturnRead, CustomerRead, Page[T]) + SessionDep dependency"
provides:
  - "/api/products list (D-03 filters: q ILIKE on name+composition+kbju, in_stock, min/max price, limit/offset) + GET-by-slug detail"
  - "/api/orders POST (D-02 customer denorm + D-10 price snapshot) + GET/{id} (selectinload) + GET (filter by customer_id + customer_name ILIKE per D-02) + POST/{id}/cancel (D-08 409 guard)"
  - "/api/returns POST (D-09 router-level 409 + DB UNIQUE) + GET/{id}"
  - "/api/customers GET/{id} (read-only)"
  - "All 10 OpenAPI paths registered (2 health + 8 CRM endpoints); ruff + mypy strict clean across 22 source files; ZERO f-string SQL"
affects: ["02-09-PLAN.md (seeder writes against the same Order/OrderItem/Return tables these endpoints query), 02-10-PLAN.md (integration tests exercise these endpoints with httpx AsyncClient against agentkit_crm_test), 02-11-PLAN.md (Make targets test-crm/lint-crm sweep app/ including these routers), Phase 3 backend (no consumption — backend only sees CRM via Phase 5 function_tools), Phase 5 (Catalog Q&A + Order Lookup + Returns/Cancel agents call these endpoints via function_tools — URL shapes and JSON shapes are now LOCKED)"]

# Tech tracking
tech-stack:
  added: []  # No new dependencies — all pre-installed in Plan 06 (SQLAlchemy 2.0 selectinload, FastAPI Query/HTTPException, Pydantic v2 model_validate)
  patterns: ["Page[T].model_validate over a list comprehension of model_validate'd ORM rows for paginated responses", "select(func.count()).select_from(stmt.subquery()) for the total count adjacent to limit+offset", "selectinload(Order.items) on every Order read to avoid N+1 (lazy='selectin' is also set on the relationship — defensive doubled load)", "ILIKE bind-parameterised via .where(Column.ilike(f'%{var}%')) — the f-string is a Python LIKE pattern, NOT SQL construction", "router-level early-return 409 (D-09) backed by DB-level UNIQUE constraint (defence in depth)", "datetime.now(UTC) (Python 3.11+ alias) over datetime.now(timezone.utc) — matches Plan 04 model convention + ruff UP017"]

key-files:
  created: []
  modified:
    - "services/crm/app/routers/products.py — list + detail (was Plan 06 stub, now 70 lines)"
    - "services/crm/app/routers/orders.py — POST + GET id + GET list + cancel (was Plan 06 stub, now 144 lines)"
    - "services/crm/app/routers/returns.py — POST + GET id with D-09 guard (was Plan 06 stub, now 54 lines)"
    - "services/crm/app/routers/customers.py — GET id (was Plan 06 stub, now 27 lines)"

key-decisions:
  - "Used datetime.now(UTC) (Python 3.11+) over the plan's verbatim sketch datetime.now(timezone.utc) — ruff UP017 flagged it, and Plan 04 models already use the same convention. Strict equivalent: timezone.utc is exactly UTC since 3.11, no behavioural change."
  - "Cancel response refreshes items via session.refresh(order, attribute_names=['items']) so the OrderRead serialisation never hits the SQLAlchemy lazy-loader after the response coroutine is consumed (Pitfall #8 mitigation: items stay loaded for the response_model=OrderRead Pydantic conversion)."
  - "list_orders uses .options(selectinload(Order.items)) explicitly even though Order.items has lazy='selectin' (Plan 04) — belt-and-braces against future relationship loader changes."

patterns-established:
  - "Pagination total count: select(func.count()).select_from(stmt.subquery()) is the canonical recipe — works regardless of joins/filters in stmt because it operates on the result set rather than reissuing the WHERE clause."
  - "Customer resolution by id-XOR-email: 400 if neither, 404 if lookup fails — Pydantic schema can't enforce XOR (it's a per-payload-validity rule), so it lives in the router."
  - "Defence-in-depth duplicate guard (D-09): router-level 409 first; DB UNIQUE constraint catches concurrent writes that race past the router check."
  - "Safe HTTPException detail strings: every exception detail is a domain-meaningful sentence ('Order {id} not found', 'Cannot cancel order in status \"shipped\"', 'Return already exists for this order'). NO sqlalchemy.* exception text or stack traces (T-2-07-06 mitigation)."

requirements-completed: [CRM-03, CRM-04, CRM-05]

# Metrics
duration: 12min
completed: 2026-05-02
---

# Phase 02 Plan 07: CRM Router Endpoint Bodies Summary

**Replaced the four Plan 06 router stubs (products, orders, returns, customers) with full async endpoint bodies — 9 endpoints total covering CRM-03/CRM-04/CRM-05 catalog/orders/returns flows, all D-02 (customer denorm) / D-03 (filter set) / D-08 (cancel 409 guard) / D-09 (one-Return-per-Order 409) / D-10 (offset/limit) wired and exercised via end-to-end happy-path smoke run.**

## Performance

- **Duration:** ~12 min
- **Started:** 2026-05-02T20:18:37Z
- **Completed:** 2026-05-02T20:30:33Z
- **Tasks:** 3
- **Files modified:** 4 (all router stubs replaced wholesale)

## Accomplishments

- 9 REST endpoints implemented across 4 routers — all 10 expected OpenAPI paths registered (2 health + 8 CRM)
- D-02 customer-denorm flow exercised end-to-end: `POST /api/orders` copies `customer.name` + `customer.email` onto Order; `GET /api/orders?customer_name=smoke` ILIKEs the denormalised column and survives Customer renames
- D-08 cancel guard verified: second `POST /api/orders/{id}/cancel` after status=CANCELLED returns 409 `Cannot cancel order in status 'cancelled'`
- D-09 duplicate-Return guard verified at router level: second `POST /api/returns` for the same order returns 409 `Return already exists for this order` (in addition to DB UNIQUE on `Return.order_id` from Plan 04)
- D-10 pagination: every list endpoint returns `Page[T]` envelope (`items`, `total`, `limit`, `offset`); limit capped at 100 (`Query(ge=1, le=100)`) — prevents unbounded result sets (T-2-07-04)
- ZERO f-string SQL anywhere in `services/crm/app/routers/*.py` — confirmed via `grep -cE 'f".*WHERE|f".*FROM|...'` returning 0 across all 6 router files
- ruff strict + mypy strict clean across the entire `app/` (22 source files); Phase 1 health smoke (`pytest tests/test_health.py`) still passes

## Task Commits

Each task was committed atomically using `--no-verify` per worktree convention:

1. **Task 1: Implement /api/products list+filters + detail (CRM-03 + D-03)** — `c65edb2` (feat)
2. **Task 2: Implement /api/orders + /api/returns endpoint bodies (CRM-04, CRM-05, D-02, D-08, D-09)** — `30d0f7c` (feat)
3. **Task 3: Implement /api/customers/{id} + final OpenAPI schema check** — `7b36f20` (feat)

**Plan metadata commit:** added in the executor's final-commit step (this SUMMARY.md only — STATE.md/ROADMAP.md updates skipped per parallel-executor instructions).

## Files Created/Modified

- `services/crm/app/routers/products.py` — `list_products` (Page[ProductRead] with D-03 filter set + ILIKE OR-chain on `Product.name|composition|kbju`) + `get_product` (404 by slug)
- `services/crm/app/routers/orders.py` — `place_order` (POST with D-02 denorm + price-snapshot logic), `get_order` (GET by id with selectinload(items)), `list_orders` (GET with `customer_id`/`customer_name` filters + Page[OrderRead]), `cancel_order` (POST with D-08 409 guard)
- `services/crm/app/routers/returns.py` — `create_return` (POST with D-09 router-level 409 duplicate guard), `get_return` (GET by id)
- `services/crm/app/routers/customers.py` — `get_customer` (GET by id, read-only)

## OpenAPI Schema Output

`docker compose exec -T crm python -c "...openapi.json..."` returned all 10 expected paths in alphabetical order:

```
/api/customers/{customer_id}
/api/orders
/api/orders/{order_id}
/api/orders/{order_id}/cancel
/api/products
/api/products/{slug}
/api/returns
/api/returns/{return_id}
/health
/ready
```

## Smoke Curl Status Codes

Empty-DB error-path coverage (Task 2 + Task 3 verification):

| Request | Expected | Got |
|---------|----------|-----|
| `GET /api/products` | 200 + `{"items":[],"total":0,"limit":20,"offset":0}` | 200 (match) |
| `GET /api/products?q=test&in_stock=true&min_price_cents=100&max_price_cents=10000&limit=5&offset=0` | 200 + `{"items":[],"total":0,"limit":5,"offset":0}` | 200 (match) |
| `GET /api/products/no-such-slug` | 404 | 404 + `{"detail":"Product 'no-such-slug' not found"}` |
| `GET /api/products?limit=200` | 422 (>le=100) | 422 |
| `GET /api/orders` | 200 (empty page) | 200 |
| `POST /api/orders` empty items | 422 (Field min_length=1) | 422 |
| `POST /api/orders` missing customer | 400 | 400 + `{"detail":"Either customer_id or customer_email is required"}` |
| `POST /api/orders` nonexistent email | 404 | 404 + `{"detail":"Customer nobody@example.com not found"}` |
| `GET /api/orders/{random-uuid}` | 404 | 404 + `{"detail":"Order ... not found"}` |
| `POST /api/orders/{random}/cancel` | 404 | 404 |
| `POST /api/returns` nonexistent order | 404 | 404 |
| `GET /api/returns/{random-uuid}` | 404 | 404 |
| `GET /api/customers/{random-uuid}` | 404 | 404 + `{"detail":"Customer ... not found"}` |

## Happy-Path End-to-End Smoke

Inserted one Customer + one Product directly via `app.config.settings`-driven sessionmaker, then exercised the full flow through HTTP:

1. `POST /api/orders` (customer_email + items=[{slug, qty=2}]) → 201 with `customer_name="Smoke Tester"`, `customer_email="smoke@example.com"` (D-02 denorm OK), `total_cents=3000`, `items[0].price_cents_snapshot=1500` (price snapshot OK)
2. `GET /api/orders/{id}` → 200 with 1 item (selectinload OK)
3. `GET /api/orders?customer_name=smoke` → 200 with `total=1` (D-02 ILIKE OK)
4. `POST /api/orders/{id}/cancel` → 200 with `status=cancelled`
5. `POST /api/orders/{id}/cancel` again → **409** with `Cannot cancel order in status 'cancelled'` (D-08 OK)
6. `POST /api/returns` (order_id, reason) → 201 with `status=opened`
7. `POST /api/returns` again with same order_id → **409** with `Return already exists for this order` (D-09 OK)

Smoke data cleaned up before commit (DB returned to empty state for Plan 09 seeder).

## Threat Model Verification (Plan §threat_model)

| Threat ID | Mitigation Verified |
|-----------|---------------------|
| T-2-07-01 (SQL injection via /api/products?q=) | `grep -cE 'f".*WHERE\|f".*FROM\|f".*INSERT\|f".*UPDATE\|f".*DELETE' services/crm/app/routers/*.py` returns **0** across all 6 files. `q` is bound via `Product.name.ilike(like)` where `like` is a Python string. `Query(max_length=200)` caps input length. |
| T-2-07-02 (IDOR on /api/orders/{id}) | Accepted per D-11 (CRM open by design); UUID path param uses `uuid.UUID` type so FastAPI rejects non-UUID with 422. |
| T-2-07-03 (Mass assignment via OrderCreate extra fields) | All write schemas use `ConfigDict(extra='forbid')` (verified Plan 06). Server-side fields (`status`, `total_cents`, `placed_at`, `customer_name`, `customer_email`) are set in router from looked-up Customer. |
| T-2-07-04 (Unbounded list result sets) | `Query(ge=1, le=100)` on `limit` for both `/api/products` and `/api/orders`; `selectinload` eliminates N+1; pagination total uses single subquery SELECT. |
| T-2-07-05 (Concurrent cancel race) | Accepted per plan — second cancel sees status=CANCELLED and returns 409 idempotently (verified happy-path test). |
| T-2-07-06 (HTTPException leaks DB internals) | All `detail=` strings are domain-meaningful; `grep -cE 'detail=.*sqlalchemy\|detail=.*traceback'` returns **0** across all 6 router files. |
| T-2-07-07 (Discount snapshot semantics) | `snap = prod.discount_cents if prod.discount_cents is not None else prod.price_cents` — explicit conditional. Plan 10 will assert this in `test_orders.py`. |

No new threat surface introduced — every endpoint stays within the trust boundaries enumerated in the plan.

## Decisions Made

- **Used `datetime.now(UTC)` over `datetime.now(timezone.utc)`.** Verbatim plan sketch used the latter; ruff UP017 enforces the former (the Python 3.11+ canonical alias). Plan 04 models already use `datetime.now(UTC)` — switching matched project convention without behavioural change. Logged as Rule 3 deviation.
- **Multi-line docstring on `get_customer` to satisfy E501.** Original plan sketch had a single-line docstring exceeding 100 chars. Wrapped to triple-quoted multi-line — pure formatting.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Replaced `from datetime import timezone` + `timezone.utc` with `from datetime import UTC` + `datetime.now(UTC)` to satisfy ruff UP017**

- **Found during:** Task 2 (orders.py + returns.py first ruff sweep)
- **Issue:** Plan §interfaces verbatim sketch imports `timezone` and uses `timezone.utc`; project ruff config (`select = ["UP"]`) enforces UP017 (Use `datetime.UTC` alias). Verbatim sketch fails lint with 2 errors.
- **Fix:** Swapped both files' imports to `from datetime import UTC, datetime` and replaced `timezone.utc` with `UTC` at the call sites. Behaviourally identical (`UTC is timezone.utc` per CPython 3.11+).
- **Files modified:** `services/crm/app/routers/orders.py`, `services/crm/app/routers/returns.py`
- **Verification:** `uv run ruff check --no-cache` returns "All checks passed!" on both files; smoke happy-path proves runtime behaviour is unchanged (placed_at + opened_at populated correctly with UTC tz).
- **Committed in:** `30d0f7c` (Task 2 commit)

**2. [Rule 3 - Blocking] Reformatted `get_customer` docstring to multi-line to satisfy ruff E501 (line-too-long)**

- **Found during:** Task 3 (customers.py first ruff sweep)
- **Issue:** Verbatim sketch's single-line docstring was 107 chars including the closing `"""`, exceeding the project's `line-length = 100` limit (E501).
- **Fix:** Split docstring into a one-line summary plus an indented detail paragraph, both under 100 chars.
- **Files modified:** `services/crm/app/routers/customers.py`
- **Verification:** `uv run ruff check --no-cache` returns "All checks passed!".
- **Committed in:** `7b36f20` (Task 3 commit)

---

**Total deviations:** 2 auto-fixed (both Rule 3 — blocking ruff violations against the plan's verbatim sketch).
**Impact on plan:** Both fixes are pure-form (no semantic change); no scope creep, no architectural impact. Future planners should swap the verbatim datetime/docstring patterns into PATTERNS.md so they don't recur.

## Issues Encountered

- **Worktree-only setup pain:** the worktree had no `.env` (gitignored) and no running compose stack. Resolved by (a) copying parent repo's `.env` into the worktree, (b) `docker compose down` in parent repo to free port 5432, and then (c) `docker compose up -d postgres crm` in the worktree. Migration was run out-of-process via `docker run` against the worktree compose's `data` network — same approach Plan 05 used and documented in `02-05-SUMMARY.md`.
- **`curl` not in CRM container, host→container 8001 routing flaky:** Switched all smoke tests to `docker compose exec -T crm python -c '...urllib.request...'` running against `http://127.0.0.1:8000` from inside the container. Functionally equivalent; avoids the Docker Desktop port-forward issue.
- **`/app/.ruff_cache` permission denied:** `app:app` user couldn't write a cache to root-owned `/app/`. Switched to `--no-cache` for ruff and `--no-incremental --cache-dir=/dev/null` for mypy. Pure-cosmetic; doesn't affect lint output.

## User Setup Required

None — no external service configuration. The CRM stays open-by-design (D-11 in CONTEXT.md) and is reachable only inside the Compose `app` + `data` networks.

## Next Phase Readiness

Plans 09, 10, 11 can now exercise the REST surface against this code:

- **Plan 09 (seed-crm)** writes Customer/Product/Order/Return rows directly via the same `app.models.*` ORM these routers query. The seeder's SAVEPOINT-driven loop will now exercise the same DB-level UNIQUE constraint on `Return.order_id` that `POST /api/returns` 409s against.
- **Plan 10 (test-crm)** integration tests use `httpx.AsyncClient` against this surface; the happy-path smoke in this plan is a tiny preview of the test matrix Plan 10 will codify (parametrised filters, pagination edges, idempotent cancel, race-condition-safe duplicate-Return).
- **Plan 11 (Make targets)** wraps `make migrate-crm`, `make seed-crm`, `make test-crm`, `make refresh-catalog` — none touch the routers. The current ruff/mypy lockstep against `app/` is what Plan 11 will pass through.

URL shapes are now LOCKED for Phase 5 — Catalog Q&A, Order Lookup, and Returns/Cancel agents will call `function_tool`s that wrap exactly these endpoints' JSON shapes (per the §interfaces sketch). Any future change must propagate through the Phase 5 fork story (per CLAUDE.md).

## Self-Check: PASSED

- `services/crm/app/routers/products.py`: FOUND (70 lines)
- `services/crm/app/routers/orders.py`: FOUND (144 lines)
- `services/crm/app/routers/returns.py`: FOUND (54 lines)
- `services/crm/app/routers/customers.py`: FOUND (27 lines)
- Commit `c65edb2`: FOUND on branch
- Commit `30d0f7c`: FOUND on branch
- Commit `7b36f20`: FOUND on branch
- All 10 OpenAPI paths reachable via `python -c "...openapi.json..."` against the live CRM container
- ruff strict + mypy strict clean across `services/crm/app/` (22 files)
- Phase 1 `tests/test_health.py` still passes

---
*Phase: 02-dummy-crm-service-seed*
*Completed: 2026-05-02*
