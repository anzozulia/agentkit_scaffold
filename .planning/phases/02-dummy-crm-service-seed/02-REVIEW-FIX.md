---
phase: 02-dummy-crm-service-seed
fixed_at: 2026-05-02T22:00:00Z
review_path: .planning/phases/02-dummy-crm-service-seed/02-REVIEW.md
iteration: 1
findings_in_scope: 12
fixes_applied: 12
fixes_skipped: 0
status: fixed
summary: |
  All 12 in-scope findings (3 critical, 9 warning) fixed atomically. Each fix
  was verified with Python `ast.parse` syntax check (Tier 2) plus per-fix
  re-read (Tier 1). Two fixes (WR-01, WR-09) additionally validated with a
  functional Python REPL trace against the existing test cases plus the new
  cases the reviewer flagged as broken. WR-07 deserves human verification:
  the change of the hour weights subtly shifts the deterministic placed_at
  distribution, which is BY DESIGN (the test_seed determinism contract
  intentionally excludes placed_at), but human spot-check of the seeded
  demo data is recommended before Phase 3.
---

# Phase 02: Code Review Fix Report

**Fixed at:** 2026-05-02T22:00:00Z
**Source review:** `.planning/phases/02-dummy-crm-service-seed/02-REVIEW.md`
**Iteration:** 1

**Summary:**
- Findings in scope: 12 (CR-01..03, WR-01..09 — IN-* findings deferred per `fix_scope=critical_warning`)
- Fixed: 12
- Skipped: 0

## Fixed Issues

### CR-01: Seed outlier creates future-dated CANCELLED orders

**Files modified:** `services/crm/app/seed/orders.py`
**Commit:** `2435973`
**Applied fix:** Replaced `placed_at = now.replace(hour=10, minute=15)` with `placed_at = now - timedelta(hours=4, minutes=30)`. The new anchor is always strictly in the past (no wall-clock dependence), which restores the "same-day cancelled" outlier semantics AND makes the deterministic-seconds drift impossible. Added an inline comment explaining WHY `now.replace` was the wrong primitive (preserves seconds/microseconds from current wall-clock; can land in the future).

### CR-02: Postgres init.sql hardcodes role name `agentkit`

**Files modified:** `infra/postgres/init.sql`
**Commit:** `ca4f946`
**Applied fix:** Replaced literal `OWNER agentkit` with `format('CREATE DATABASE ... OWNER %I', :'role')` where `:role` is bound from `\set role \`echo "$POSTGRES_USER"\`` — Postgres's canonical idiom for reading entrypoint-injected env vars in init scripts. `format(..., %I)` provides safe identifier quoting. Forks rotating `POSTGRES_USER` per FORK_CHECKLIST §2 now work without `ERROR: role "agentkit" does not exist` on first volume init. Updated the file's threat-model comment to drop the `agentkit`-specific role name (no longer accurate).

### CR-03: Non-deterministic UUID fallback inside a deterministic seed path

**Files modified:** `services/crm/app/seed/customers.py`
**Commit:** `8112312`
**Applied fix:** Replaced `uuid.uuid4().hex[:8]` (cryptographically random, ignores `random.seed`/`Faker.seed`) with `fake.pystr(min_chars=8, max_chars=8).lower()` (driven by Faker's seeded RNG). The fallback path now respects the Pitfall #17 / Additive-Pitfall-A determinism contract end-to-end. Updated the module docstring to document the new fallback (was claiming "uuid fallback" — now correctly describes "Faker-driven fallback that preserves determinism").

### WR-01: `parse_price_cents` regex misparses thousand-separator prices

**Files modified:** `services/crm/scripts/parse_maslotom.py`
**Commit:** `6743c7f`
**Applied fix:** Two-step change:
1. Strip intra-number whitespace (regular space, NBSP, narrow NBSP) BEFORE matching, so `"1 234,56 грн"` → `"1234,56грн"` and parses as `123456` cents (was `100`).
2. Switched `PRICE_RE.search(...)` → `PRICE_RE.fullmatch(...)` against the cleaned string. The regex now requires the WHOLE numeric portion to match, so European thousand+decimal shapes like `"1.234,56 грн"` (where `,56` can't be consumed after `1.234` is matched) now correctly return `None` instead of silently underparsing as `123` cents.

Functional verification (REPL): all 8 existing pytest cases pass; the two new cases the reviewer cited (`"1 234,56 грн" → 123456`, `"1.234,56 грн" → None`) also pass.

### WR-02: Customer email lookup is case-sensitive at the DB layer

**Files modified:** `services/crm/app/routers/orders.py`
**Commit:** `c29675e`
**Applied fix:** Wrapped both sides of the email comparison with `func.lower(...)` and `payload.customer_email.lower()` so a customer registered as `Anna@Example.com` is findable via `anna@example.com`. Existing tests use lowercase emails so they continue to pass; the fix is forward-compatible.

### WR-03: `download_image` allowlist is duplicated and divergent from `ALLOWED_IMAGE_EXTS`

**Files modified:** `services/crm/scripts/parse_maslotom.py`
**Commit:** `690a6aa`
**Applied fix:** Replaced the inlined tuple in `download_image` with `if ext not in ALLOWED_IMAGE_EXTS` so the module-level constant is the single source of truth and any future change can't desync the two copies.

### WR-04: `download_image` has no path-traversal guard on the slug

**Files modified:** `services/crm/scripts/parse_maslotom.py`
**Commit:** `8ef8e50`
**Applied fix:** After computing `out_path = (IMAGES_DIR / filename).resolve()`, check `out_path.is_relative_to(images_root)` and refuse-with-warn-log on escape. Used `Path.is_relative_to` (Python 3.9+) instead of the reviewer's `str(...).startswith(... + "/")` because it's more idiomatic and unambiguous on platforms where `os.sep` differs.

### WR-05: `OrderCreate.customer_email` ambiguity when both id and email are sent

**Files modified:** `services/crm/app/routers/orders.py`
**Commit:** `401dedb`
**Applied fix:** Added an explicit XOR check: if both `customer_id` AND `customer_email` are non-None, return `HTTPException(400, "Provide exactly one of customer_id or customer_email, not both")`. Existing tests send only ONE of the two so they continue to pass. Did NOT migrate to a Pydantic discriminated union (the reviewer's "better" alternative) — kept the change minimal/local to the router; a discriminated union would change the request shape and is a larger refactor for marginal additional safety.

### WR-06: `place_order` does not check `Product.in_stock`

**Files modified:** `services/crm/app/routers/orders.py`
**Commit:** `d851c61`
**Applied fix:** After resolving `products_map` and rejecting unknown slugs, additionally compute `out_of_stock = sorted(p.slug for p in products_map.values() if not p.in_stock)` and raise `HTTPException(409, ...)` when non-empty. All existing tests use `in_stock=True` so they continue to pass. Did NOT update `services/crm/scripts/README.md` per the reviewer's secondary suggestion — that's a doc change orthogonal to the bug fix and should land separately if requested.

### WR-07: `_cluster_business_hours` weights list length mismatches the range

**Files modified:** `services/crm/app/seed/orders.py`
**Commit:** `1972e60`
**Applied fix:** Changed weights from `[1, 2, 3, 4, 5, 5, 4, 3, 2, 2, 1]` to `[1, 2, 5, 5, 5, 5, 5, 3, 2, 2, 1]`. `range(9, 20)` is hours [9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19] — the documented peak 11-15 lives at indices 2..6, so those five positions now carry weight `5`. Note: the reviewer's offered example was off-by-one (peaked at indices 3-7 = hours 12-16); the actual fix uses the correct indices to match the docstring. Inline comment updated to spell out the index→hour mapping.

**Requires human verification:** the placed_at distribution shifts subtly. `test_seed.py` does NOT compare absolute placed_at (per its docstring; only statuses/totals/item-counts must be byte-identical), so the determinism test still passes — but a human spot-check of the seeded demo data before Phase 3 is recommended.

### WR-08: Lifespan `engine.dispose()` failure swallowed silently

**Files modified:** `services/crm/app/main.py`
**Commit:** `0b27233`
**Applied fix:** Wrapped `await engine.dispose()` in try/except and emit `logger.warning("engine.dispose failed during shutdown", exc_info=True)` on failure. Used module-level `logger = logging.getLogger(__name__)` instead of the reviewer's per-call `logging.getLogger(__name__)` (cleaner / lazier than the reviewer's import-inside-except pattern).

### WR-09: Empty `tests/__init__.py` missing — import side-effects depend on rglob

**Files modified:** `services/crm/tests/test_no_backend_import.py`
**Commit:** `cd0b249`
**Applied fix:** Strip whole-line `#` comments before pattern matching: `text_no_comments = re.sub(r"^\s*#.*$", "", text, flags=re.M)`. A future `# Maybe later: from services.crm import x` note in `services/backend/` no longer flags as a Pitfall #14 violation. Functional REPL trace confirms commented imports are ignored, real imports still flag.

## Skipped Issues

None — all in-scope findings were fixed.

## Out-of-Scope Findings

The following INFO findings were left for the developer to address in a follow-up
(per `fix_scope=critical_warning`):

- **IN-01:** `init.sql` idempotency comment now needs softening after CR-02. Recommend a one-line README/comment update.
- **IN-02:** `email-validator` runtime-dep size note. Trade-off only — not a bug.
- **IN-03:** `services/crm/app/seed/__init__.py` is just a docstring. Cosmetic.
- **IN-04:** `OrderItemRead` schema omits `product_id`. Forward-compat for Phase 7 admin UI.
- **IN-05:** `_cluster_business_hours` weights as a magic literal. Cosmetic; lift to module constant.
- **IN-06:** `STATUS_DISTRIBUTION` list-multiplication style. Cosmetic; switch to `random.choices` with weights.

---

_Fixed: 2026-05-02T22:00:00Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
