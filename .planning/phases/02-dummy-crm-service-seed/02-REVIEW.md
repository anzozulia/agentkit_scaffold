---
phase: 02-dummy-crm-service-seed
reviewed: 2026-05-02T21:21:49Z
depth: standard
files_reviewed: 50
files_reviewed_list:
  - .env.example
  - Makefile
  - docker-compose.yml
  - infra/README.md
  - infra/postgres/init.sql
  - services/crm/Dockerfile
  - services/crm/alembic.ini
  - services/crm/alembic/env.py
  - services/crm/alembic/script.py.mako
  - services/crm/alembic/versions/.gitkeep
  - services/crm/alembic/versions/be889354607d_initial_crm_schema.py
  - services/crm/app/config.py
  - services/crm/app/db.py
  - services/crm/app/main.py
  - services/crm/app/models/__init__.py
  - services/crm/app/models/base.py
  - services/crm/app/models/customer.py
  - services/crm/app/models/order.py
  - services/crm/app/models/product.py
  - services/crm/app/models/return_.py
  - services/crm/app/routers/__init__.py
  - services/crm/app/routers/customers.py
  - services/crm/app/routers/health.py
  - services/crm/app/routers/orders.py
  - services/crm/app/routers/products.py
  - services/crm/app/routers/returns.py
  - services/crm/app/schemas/__init__.py
  - services/crm/app/schemas/customers.py
  - services/crm/app/schemas/orders.py
  - services/crm/app/schemas/pagination.py
  - services/crm/app/schemas/products.py
  - services/crm/app/schemas/returns.py
  - services/crm/app/seed/__init__.py
  - services/crm/app/seed/customers.py
  - services/crm/app/seed/orders.py
  - services/crm/app/seed/return_reasons.py
  - services/crm/app/seed/returns.py
  - services/crm/app/seed/run.py
  - services/crm/pyproject.toml
  - services/crm/scripts/README.md
  - services/crm/scripts/__init__.py
  - services/crm/scripts/parse_maslotom.py
  - services/crm/tests/conftest.py
  - services/crm/tests/fixtures/sample_product_response.json
  - services/crm/tests/test_customers.py
  - services/crm/tests/test_images.py
  - services/crm/tests/test_no_backend_import.py
  - services/crm/tests/test_orders.py
  - services/crm/tests/test_parser.py
  - services/crm/tests/test_products.py
  - services/crm/tests/test_returns.py
  - services/crm/tests/test_seed.py
findings:
  critical: 3
  warning: 9
  info: 6
  total: 18
status: issues_found
---

# Phase 02: Code Review Report

**Reviewed:** 2026-05-02T21:21:49Z
**Depth:** standard
**Files Reviewed:** 50
**Status:** issues_found

## Summary

The CRM service is well-structured: the architectural seam to `services/backend/` is preserved (no forbidden imports detected); every persistence model carries `org_id` per ADR 0001; money is stored as `int` cents throughout (Pitfall S6); routers use parameterised SQLAlchemy queries (no f-string SQL); Pitfall #9 mitigations are present in `alembic/env.py`; tool/payload schemas use `model_config = ConfigDict(extra="forbid")` with concrete typed fields (no `Dict[str, Any]`).

That said, the adversarial pass surfaced three **BLOCKER** defects:

1. The "same-day cancelled" outlier in the seeder produces *future-dated* CANCELLED orders whenever the seeder runs before 10:15 UTC — a logical contradiction that will mislead the demo and will silently re-emerge on every cold start.
2. `infra/postgres/init.sql` hardcodes the role name `agentkit` as the OWNER of the two databases it creates, despite the script being driven by a configurable `POSTGRES_USER` env var. Forks that change `POSTGRES_USER` will hit a SQL error on first volume init.
3. The customer-email seed fallback uses `uuid.uuid4()` (non-deterministic) inside a loop that is supposed to be byte-for-byte deterministic per Pitfall #17 mitigation. With small `count` values and uk_UA locale this is unlikely to fire today, but the latent determinism trap is exactly the kind of fork-day surprise this codebase is supposed to prevent.

Eight WARNINGs and six INFOs round out the report — none of those are show-stoppers, but several are user-facing footguns worth fixing before Phase 3.

## Critical Issues

### CR-01: Seed outlier creates future-dated CANCELLED orders

**File:** `services/crm/app/seed/orders.py:95`
**Issue:** The "same-day cancelled" outlier is set with `placed_at = now.replace(hour=10, minute=15)`. `datetime.replace` only overrides the named fields, so when the seeder runs *before* 10:15 UTC (e.g., during CI at 03:00 UTC) the resulting `placed_at` is in the FUTURE. A CANCELLED order with a future `placed_at` is logically impossible (the order would be cancelled before it was placed), corrupts the demo narrative the seed was designed to tell (Pitfall #17), and breaks any admin chart that bins by `placed_at` (the outlier lands in tomorrow's bucket).

The same `replace()` call also keeps the current run's `seconds`/`microseconds`, so the second outlier additionally drifts non-deterministically across re-runs (a hidden contradiction with the SUMMARY's "key-decisions §determinism" claim that placed_at deltas are stable).
**Fix:**
```python
elif i == 1:
    status = OrderStatus.CANCELLED
    # Always in the past, never in the future. Anchor to a fixed offset from `now`
    # so the outlier is the same shape regardless of seed-run wall-clock.
    placed_at = now - timedelta(hours=4, minutes=30)  # ~today, several hours ago
```

### CR-02: Postgres init.sql hardcodes role name `agentkit`

**File:** `infra/postgres/init.sql:31,35`
**Issue:** The DDL says `OWNER agentkit` literally, but `.env.example` sets `POSTGRES_USER=agentkit` as a *variable* and the rest of the stack reads `${POSTGRES_USER}` via interpolation. Any fork that changes `POSTGRES_USER` (FORK_CHECKLIST §2 explicitly contemplates rotating credentials) will hit `ERROR: role "agentkit" does not exist` when Postgres runs the init script — a fresh-volume failure with a confusing root cause (the role *was* created by the entrypoint but under a different name).

Postgres init scripts run as a single SQL session against the bootstrap DB; environment variable interpolation does *not* happen automatically. The canonical fix is to `\set` from the env-injected `POSTGRES_USER` and reference the variable.
**Fix:**
```sql
\set ON_ERROR_STOP on

-- Read the role name from the entrypoint-injected env var
\set role `echo "$POSTGRES_USER"`

SELECT format('CREATE DATABASE agentkit_crm OWNER %I', :'role')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'agentkit_crm')\gexec

SELECT format('CREATE DATABASE agentkit_crm_test OWNER %I', :'role')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'agentkit_crm_test')\gexec
```
(The `format('... %I', :'role')` form quote-identifies the role safely; the original double-`gexec` shape is preserved.)

### CR-03: Non-deterministic UUID fallback inside a deterministic seed path

**File:** `services/crm/app/seed/customers.py:26-30`
**Issue:** The Pitfall #17 mitigation guarantees that two `make seed-crm` runs produce byte-identical customer rows. But the safety net for `faker.unique.email()` exhaustion writes `customer-{uuid.uuid4().hex[:8]}@demo.local` — `uuid.uuid4` is *cryptographically random* and is NOT controlled by `random.seed(SEED)` or `Faker.seed(SEED)`. If the unique pool is ever exhausted (locale change, larger `count`, future dependency upgrade), the second run produces *different* emails than the first while passing all current tests, and the determinism contract breaks silently.

This is the exact "fork-day surprise" the project's `Faker.seed` + `seed_instance` + `random.seed` triple-seed (Additive Pitfall A) was designed to prevent.
**Fix:**
```python
try:
    email = fake.unique.email()
except Exception:
    # Use the seeded random module so the fallback is ALSO deterministic.
    # `fake.pystr` is driven by Faker's seeded RNG and round-trips through Pitfall A.
    email = f"customer-{fake.pystr(min_chars=8, max_chars=8).lower()}@demo.local"
```

## Warnings

### WR-01: `parse_price_cents` regex misparses thousand-separator prices

**File:** `services/crm/scripts/parse_maslotom.py:82,128-134`
**Issue:** `PRICE_RE = re.compile(r"(\d+(?:[.,]\d+)?)")` greedily matches the *first* numeric run, so:
- `"1 234,56 грн"` (space-thousand separator) → matches `"1"` → returns `100` cents (should be `123456`)
- `"1,234 грн"` (English thousand separator) → matches `"1.234"` (after the `,→.` swap) → returns `123` cents (should be `123400`)
- `"1.234,56 грн"` (European thousand+decimal) → matches `"1.234"` → returns `123` cents

Today's maslotom.com fixture happens to use simple `"80 грн"`-style prices so tests pass, but this is a silent data-corruption hazard the moment upstream changes its formatting (D-16 already documents that the catalog refresh is best-effort — the parser must fail loud, not silently underprice).
**Fix:** Validate that the matched substring spans the full numeric portion and reject ambiguous formats:
```python
# Strip thin spaces / NBSP / regular spaces inside the number BEFORE matching.
cleaned = re.sub(r"[\s\u00a0\u202f]", "", price_str)
m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(?:грн)?", cleaned)
if not m:
    return None
val_str = m.group(1).replace(",", ".")
return int(round(float(val_str) * 100))
```

### WR-02: Customer email lookup is case-sensitive at the DB layer

**File:** `services/crm/app/routers/orders.py:50-54`
**Issue:** `select(Customer).where(Customer.email == payload.customer_email)` does a byte-exact comparison. Pydantic's `EmailStr` validates format but does NOT lowercase. Real customer email addresses are case-insensitive per RFC 5321 §2.4, so a customer registered as `Anna@Example.com` cannot place an order via `anna@example.com`. Today's seed always inserts lowercase via `faker`, masking the bug; the moment a real customer (or a live admin) types a mixed-case email, the lookup returns 404 with no explanation.
**Fix:** Either normalise emails to lowercase at insert time in `customer.py`, or use `func.lower()` on both sides in the router:
```python
from sqlalchemy import func
customer = (await session.execute(
    select(Customer).where(func.lower(Customer.email) == payload.customer_email.lower()),
)).scalar_one_or_none()
```
Add a CHECK constraint or a normalising `validates` hook on `Customer.email` to keep the column lowercase by construction.

### WR-03: `download_image` allowlist is duplicated and divergent from `ALLOWED_IMAGE_EXTS`

**File:** `services/crm/scripts/parse_maslotom.py:90,178`
**Issue:** Module-level `ALLOWED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif")` is defined at line 90 but `download_image` inlines the same tuple at line 178 with `if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):`. The constant is dead — any future change to one site will desync the other, and the lint rule won't catch it because both forms are syntactically valid.
**Fix:**
```python
if ext not in ALLOWED_IMAGE_EXTS:
    return None
```
Either remove `ALLOWED_IMAGE_EXTS` or make it the single source of truth.

### WR-04: `download_image` has no path-traversal guard on the slug

**File:** `services/crm/scripts/parse_maslotom.py:180-181`
**Issue:** `out_path = IMAGES_DIR / filename` where `filename = f"{slug}{ext}"` and `slug = derive_slug(image_url)` (the last URL path segment). `derive_slug` already strips leading/trailing slashes, but it does NOT reject embedded `..`, control chars, or NUL bytes. A malicious upstream API response with `href="../../../../etc/cron.daily/evil"` would attempt to write outside `IMAGES_DIR`. The script runs against a trusted upstream today, but the seam is fragile and the fork-checklist explicitly contemplates running the parser against arbitrary catalog APIs in commercial swaps.
**Fix:** Validate the resolved path is under `IMAGES_DIR`:
```python
out_path = (IMAGES_DIR / filename).resolve()
if not str(out_path).startswith(str(IMAGES_DIR.resolve()) + "/"):
    print(f"[parse_maslotom] WARN refusing path-escape for slug={slug!r}")
    return None
```

### WR-05: `OrderCreate.customer_email` ambiguity when both id and email are sent

**File:** `services/crm/app/routers/orders.py:41-54`
**Issue:** `OrderCreate` allows BOTH `customer_id` and `customer_email` to be set. The router only checks `if payload.customer_id is None and payload.customer_email is None`; if both are provided, it silently uses `customer_id` and ignores `customer_email`. A client that sends an inconsistent pair (id of customer A + email of customer B) will get a successful order placement against customer A, which is a contract trap — the request was, semantically, invalid.
**Fix:** Reject ambiguous payloads explicitly:
```python
if payload.customer_id is None and payload.customer_email is None:
    raise HTTPException(400, "Either customer_id or customer_email is required")
if payload.customer_id is not None and payload.customer_email is not None:
    raise HTTPException(400, "Provide exactly one of customer_id or customer_email, not both")
```
Or, better, model this with a discriminated union in the schema so Pydantic enforces XOR at validation time.

### WR-06: `place_order` does not check `Product.in_stock`

**File:** `services/crm/app/routers/orders.py:57-89`
**Issue:** The router resolves products by slug but never inspects `prod.in_stock`. An order can therefore be placed against an `in_stock=False` product, snapshotting its price into `OrderItem.price_cents_snapshot` and reporting `total_cents` as if the item were available. Returns/cancellation flows downstream cannot distinguish "ordered out-of-stock" from "ordered in-stock and later went out". The CRM's most-load-bearing business rule is silently absent.
**Fix:**
```python
out_of_stock = [p.slug for p in products_map.values() if not p.in_stock]
if out_of_stock:
    raise HTTPException(409, f"Out of stock: {sorted(out_of_stock)}")
```
Decide explicitly whether out-of-stock blocks ordering (D-04 / D-09 don't say); document the choice in `services/crm/scripts/README.md`.

### WR-07: `_cluster_business_hours` weights list length mismatches the range

**File:** `services/crm/app/seed/orders.py:44-48`
**Issue:** `random.choices(range(9, 20), weights=[1,2,3,4,5,5,4,3,2,2,1])`. `range(9, 20)` has 11 elements (9..19 inclusive); the weights tuple also has 11 entries. That part is correct. **However**, the code immediately above documents "business cluster 9-19 (peak 11-15)" but the weights are heaviest at indices 4 and 5, which correspond to hours **13 and 14** — *not* the documented peak 11-15. The mismatch isn't a crash, but the resulting timestamp distribution doesn't match the inline doc that reviewers will trust when they touch this code next.
**Fix:** Either fix the weights to match the documented peak (11-15), or fix the comment to match the actual distribution. Pick one:
```python
# Comment says peak 11-15; align weights with the comment:
hour = random.choices(
    range(9, 20),
    weights=[1, 2, 3, 5, 5, 5, 5, 5, 3, 2, 1],  # peaks at 12,13,14,15 indices
)[0]
```

### WR-08: Lifespan `engine.dispose()` failure swallowed silently

**File:** `services/crm/app/main.py:26-40`
**Issue:** The `@asynccontextmanager lifespan` builds the engine, yields, and then `await engine.dispose()` runs unconditionally on shutdown. There is no `try/except` around the dispose call. If Postgres dies while the app is shutting down (common during `make clean`), `engine.dispose()` raises and that exception propagates out of the lifespan, which FastAPI turns into a noisy traceback in stdout. Tests that flap because of this have historically been blamed on async issues; the actual root cause is the un-guarded dispose.
**Fix:**
```python
yield
try:
    await engine.dispose()
except Exception:
    # Best-effort: the process is exiting; surfaces as a warning, not a 500.
    import logging
    logging.getLogger(__name__).warning("engine.dispose failed during shutdown", exc_info=True)
```

### WR-09: Empty `tests/__init__.py` missing — import side-effects depend on rglob

**File:** `services/crm/tests/test_no_backend_import.py:65`
**Issue:** `for py in backend_src.rglob("*.py")` walks every Python file under `services/backend/`. The forbidden-pattern check uses substring regexes like `^\s*from\s+services\.crm\b` against the file's text. There's no exclusion for `__pycache__/*.pyc.py` (rare but possible) or vendored deps. More critically: the test treats a file containing a *commented-out* `from services.crm import ...` line as a violation, because the regex doesn't anchor on non-comment context. A `# Maybe later: from services.crm import x` comment in `services/backend/` would fail the test.
**Fix:** Strip line comments before matching, or limit the regex to lines that don't start with `#`:
```python
import tokenize
# ... or, simpler:
text_no_comments = re.sub(r"^\s*#.*$", "", text, flags=re.M)
for pat in forbidden_patterns:
    if pat.search(text_no_comments):
        violations.append(...)
```

## Info

### IN-01: `infra/postgres/init.sql` comment claims idempotency but only the gate is idempotent

**File:** `infra/postgres/init.sql:21-22`
**Issue:** The header comment says "Strictly speaking idempotency is unnecessary here — this script only runs on a fresh volume — but the gate makes intent explicit and survives ad-hoc re-runs." But the script ALSO uses `\set ON_ERROR_STOP on` and does NOT guard against the `agentkit` role's absence (see CR-02). A re-run after manual role rename would hit a hard error before the `WHERE NOT EXISTS` gate had a chance to short-circuit.
**Fix:** After fixing CR-02, soften the comment to clarify that idempotency is *conditional* on the role still existing.

### IN-02: `email-validator` listed as runtime dep solely for `EmailStr`

**File:** `services/crm/pyproject.toml:14`
**Issue:** `email-validator>=2.0,<3` is added because Pydantic's `EmailStr` requires it. That's fine, but it ships ~150 KB of compiled regexes for runtime email validation that's only ever exercised by exactly two fields (`OrderCreate.customer_email`, `CustomerRead.email`). Worth noting in the SUMMARY trade-offs; consider switching to a plain `str` with a Pydantic `@field_validator` for the strict format you actually need (no internationalised TLD, no DNS check) if image size becomes a concern later.

### IN-03: `services/crm/app/seed/__init__.py` is just a docstring (1 line)

**File:** `services/crm/app/seed/__init__.py:1-2`
**Issue:** The file contains only a docstring. That's harmless, but `app/seed` is also imported as a package by the seeder. If a future `from app.seed import Foo` lands, the empty `__init__.py` won't re-export anything. Consider adding `__all__` or moving the entry-point docstring into `seed/run.py` to make ownership explicit.

### IN-04: `OrderItemRead` schema omits `order_id` and `product_id`

**File:** `services/crm/app/schemas/orders.py:28-32`
**Issue:** `OrderItemRead` exposes only `product_slug`, `quantity`, `price_cents_snapshot`. Admin UIs (Phase 7) typically want the actual `product_id` (uuid) to link to the product page. The slug is the natural key, but slugs change; ids don't. Consider adding `product_id: uuid.UUID` to `OrderItemRead` so admin reads don't need a second slug→id resolution hop.

### IN-05: `_cluster_business_hours` weight list constant is a magic literal

**File:** `services/crm/app/seed/orders.py:47`
**Issue:** The weights tuple `[1, 2, 3, 4, 5, 5, 4, 3, 2, 2, 1]` is a magic literal embedded inside a function. Lifting it to a module-level constant with a name like `_BUSINESS_HOUR_WEIGHTS` makes the distribution shape easier to spot during review and adjust during fork-time tuning.

### IN-06: `STATUS_DISTRIBUTION` is built by list-multiplication (works, but allocates 100 entries)

**File:** `services/crm/app/seed/orders.py:22-28`
**Issue:** Using `[OrderStatus.PENDING] * 10 + [OrderStatus.CONFIRMED] * 25 + ...` builds a 100-element list to drive `random.choice(STATUS_DISTRIBUTION)`. `random.choices(list_of_statuses, weights=[10, 25, 50, 5, 10])` is the more idiomatic shape and avoids the 100-element allocation. Functionally equivalent.

---

_Reviewed: 2026-05-02T21:21:49Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
