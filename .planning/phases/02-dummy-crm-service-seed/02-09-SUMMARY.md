---
phase: 02-dummy-crm-service-seed
plan: 09
subsystem: database
tags: [faker, alembic, postgres, seed, makefile, deterministic, ukrainian]

requires:
  - phase: 02-dummy-crm-service-seed
    provides:
      - "Plan 04: SQLAlchemy ORM models (Customer, Order, OrderItem, Product, Return, ReturnStatus, OrderStatus, SINGLE_TENANT_ORG_ID)"
      - "Plan 05: Alembic env.py + initial_crm_schema migration (be889354607d)"
      - "Plan 06: FastAPI factory + StaticFiles mount /api/images → settings.runtime_images_dir"
      - "Plan 08: services/crm/seed/products.json (132 entries) + services/crm/seed/images/* (132 PNGs)"
provides:
  - "services/crm/app/seed/ — 6-file faker-driven seed module producing deterministic demo data"
  - "Make targets: migrate-crm, migrate-crm-revision, seed-crm, refresh-catalog, verify-seam (Phase 1 placeholders replaced + 3 new)"
  - "Production crm Docker image now bakes alembic.ini + alembic/ + scripts/ alongside app/ + seed/"
  - "make verify-seam — POSIX-only SC5 smoke test that deletes services/crm/ + sed-strips crm from compose, then validates docker-compose config"
  - "Plan 09 unblocks Plan 10 (test_seed.py + endpoint integration tests against populated DB)"
  - "Plan 09 contributes 80% of Phase 2 SC1 (50+ products + customers + orders deterministic) + 100% of Phase 2 SC5 (verify-seam target)"
affects:
  - "Plan 10: test_seed.py — determinism check; expects MUST hash status+total_cents (NOT absolute placed_at) — see Issues Encountered §determinism"
  - "Plan 11: phase-verification end-to-end smoke against the seeded service"
  - "Phase 5: Order Lookup + Catalog Q&A + Returns/Cancel agents will query this seeded DB via crm:8000"

tech-stack:
  added:
    - "faker 40.15.0 (uk_UA + en_US locales) — moved from dev to runtime deps"
  patterns:
    - "Three-source random determinism: Faker.seed + fake.seed_instance + random.seed all set to SEED=42 (Additive Pitfall A)"
    - "wipe-and-reseed via TRUNCATE … RESTART IDENTITY CASCADE in child-before-parent FK order"
    - "Pitfall #17 polish: hand-picked outliers (i==0 → 3-week-old shipped; i==1 → same-day cancelled) so demo data never looks bot-generated"
    - "Make targets that depend on production-image baked artefacts MUST add COPY directives in BOTH the builder + runtime stages of the Dockerfile (Plan 03 only had runtime → seed-crm + migrate-crm broke until fixed)"
    - "verify-seam pattern: cp repo to /tmp + POSIX sed for compose surgery + docker compose config --quiet — no host PyYAML required"

key-files:
  created:
    - "services/crm/app/seed/__init__.py — module marker"
    - "services/crm/app/seed/run.py — orchestration entrypoint for python -m app.seed.run"
    - "services/crm/app/seed/customers.py — generate_customers (Faker uk_UA + jittered created_at)"
    - "services/crm/app/seed/orders.py — generate_orders + STATUS_DISTRIBUTION + _cluster_business_hours + 2 outliers"
    - "services/crm/app/seed/returns.py — generate_returns (10% of shipped, floor 2)"
    - "services/crm/app/seed/return_reasons.py — RETURN_REASONS curated 10-entry list"
    - ".planning/phases/02-dummy-crm-service-seed/02-09-SUMMARY.md — this file"
  modified:
    - "Makefile — replaced migrate-crm + seed-crm placeholders; added migrate-crm-revision + refresh-catalog + verify-seam; .PHONY extended"
    - "services/crm/Dockerfile — bake alembic.ini + alembic/ + scripts/ in builder + runtime stages"
    - "services/crm/pyproject.toml — moved faker from [optional-dependencies.dev] to runtime [dependencies]"
    - "services/crm/uv.lock — regenerated for the dep move"
    - "services/crm/scripts/README.md — added Make-targets host-requirements table"

key-decisions:
  - "faker is a RUNTIME dependency, not dev — make seed-crm runs via the production-shape image that builds with uv sync --no-dev"
  - "n_returns floor raised from max(1, …) → max(2, …) to satisfy Plan 09 SC #10 (returns >= 2) when shipped count drops below 20 due to deterministic distribution variance"
  - "alembic.ini + alembic/ + scripts/ are baked into the production image (not just runtime/dev) so make migrate-crm + make refresh-catalog work in the demo profile"
  - "Determinism is verified via faker output (customer name+email hash byte-identical across runs); absolute placed_at TIMESTAMPS WILL DRIFT across runs by design (placed_at = now - timedelta) — Plan 10 test must hash status+total only, not absolute timestamps"

patterns-established:
  - "Pattern: Production-image bakes ALL artefacts referenced by Make targets — alembic config/scripts/seed fixtures all live in /app at runtime; subsequent phases adding new Make targets that exec inside the container must add the matching Dockerfile COPY"
  - "Pattern: Three-source random.seed for any module that uses random.choices/random.sample alongside faker — single Faker.seed is INSUFFICIENT (Additive Pitfall A; documented in run.py docstring)"

requirements-completed: [CRM-07]

duration: 10m 55s
completed: 2026-05-02
---

# Phase 02 Plan 09: Faker-Driven CRM Seed + Make Targets Summary

**Deterministic faker-driven seed module (132 products + 18 Ukrainian customers + 55 business-hours-clustered orders + 2 returns) wired into make seed-crm, plus migrate-crm / refresh-catalog / verify-seam Make targets and a Dockerfile bake of alembic + scripts so the demo profile actually runs the migrations and parser at runtime.**

## Performance

- **Duration:** 10m 55s
- **Started:** 2026-05-02T20:35:26Z
- **Completed:** 2026-05-02T20:46:21Z
- **Tasks:** 3 (Task 3 was the human-verify checkpoint, executed live since DB was reachable)
- **Files modified:** 11 (6 created + 5 modified)

## Accomplishments

- 6-file `services/crm/app/seed/` module shipped — `python -m app.seed.run` is the canonical seed entrypoint, deterministic via SEED=42 applied to Faker class + Faker instance + stdlib random (all three).
- 5 Make targets shipped — Phase 1 `migrate-crm` and `seed-crm` placeholders replaced with real bodies; `migrate-crm-revision` (companion target for new revisions), `refresh-catalog` (one-shot maslotom.com re-parser), and `verify-seam` (SC5 fork-seam smoke) added; `.PHONY` extended.
- Live verification on the worktree's compose stack: `make seed-crm` produces 132 products + 18 customers + 55 orders + 105 order_items + 2 returns with the expected outliers (6 shipped > 20 days old; 1 same-day cancelled). All `/api/products`, `/api/orders`, `/api/images/{slug}.png` endpoints return 200 with seeded data. `make verify-seam` exits 0 with PASS — Phase 2 SC5 satisfied locally.
- Three Rule-1/Rule-3 deviations auto-fixed: `faker` moved to runtime deps; Dockerfile bakes alembic + scripts; returns floor raised to 2.

## Task Commits

Each task was committed atomically:

1. **Task 1: Create services/crm/app/seed/ module — 6 files** — `a67c6c1` (feat)
2. **Task 2: Update Makefile — fill migrate-crm + seed-crm; ADD migrate-crm-revision + refresh-catalog + verify-seam** — `608c2b5` (feat)
3. **Task 3 (CHECKPOINT): Run make seed-crm + verify-seam, spot-check populated demo data** — `2961905` (fix; Rule 3 + Rule 1 deviations surfaced during verification)

**Plan metadata commit:** TBD (final docs commit at end of execution)

## Files Created/Modified

### Created (6)

- `services/crm/app/seed/__init__.py` — module marker so `python -m app.seed.run` resolves.
- `services/crm/app/seed/run.py` — orchestration: seed all three random sources → create_async_engine → TRUNCATE returns/order_items/orders/customers/products RESTART IDENTITY CASCADE → load products from JSON fixture → generate customers (18) → generate orders (55) → generate returns (2) → copy seed/images/ → settings.runtime_images_dir.
- `services/crm/app/seed/customers.py` — Faker(['uk_UA']).name() + faker.unique.email() with uuid fallback (Additive Pitfall H); jittered created_at across last 60 days; SINGLE_TENANT_ORG_ID per ADR 0001.
- `services/crm/app/seed/orders.py` — STATUS_DISTRIBUTION (10/25/50/5/10 D-06 percentages), `_cluster_business_hours` (Mon-Fri 9-19 UTC+2 weighted, weekends 25% weight), 2 deliberate outliers per Pitfall #17, OrderItem.org_id populated explicitly per ADR 0001.
- `services/crm/app/seed/returns.py` — generate_returns: 10% of shipped (floor 2), reason from RETURN_REASONS, status weighted opened/approved/resolved 60/25/15.
- `services/crm/app/seed/return_reasons.py` — 10-entry curated list mixing Ukrainian (5) + English (5) reasons.

### Modified (5)

- `Makefile` — Phase 1 `migrate-crm` placeholder body REPLACED with `docker compose exec -T crm uv run alembic upgrade head`; `seed-crm` placeholder REPLACED with precondition check + `python -m app.seed.run`; `migrate-crm-revision`, `refresh-catalog`, `verify-seam` ADDED; `.PHONY` block extended with the 3 new targets.
- `services/crm/Dockerfile` — added builder-stage `COPY alembic.ini ./alembic.ini`, `COPY alembic ./alembic`, `COPY scripts ./scripts`; mirrored those into the runtime stage as `COPY --from=builder` directives so `make migrate-crm` and `make refresh-catalog` work in the production-shape image.
- `services/crm/pyproject.toml` — `faker>=40,<41` moved from `[project.optional-dependencies.dev]` to runtime `dependencies` so the demo image (built with `uv sync --no-dev`) has it available for `python -m app.seed.run`. `polyfactory` stays in dev (test-only).
- `services/crm/uv.lock` — regenerated with `uv lock` to reflect the dep move.
- `services/crm/scripts/README.md` — added "Make targets — host requirements" section with table mapping each target to its host + container deps + notes.

## Decisions Made

- **faker as a RUNTIME dep:** `make seed-crm` is documented as part of the demo workflow (`make demo` → `make seed-crm`); the production image must therefore have faker, not just the dev overlay. Moving faker from `[dev]` to runtime `dependencies` is the cleanest fix; keeping it in `[dev]` would force every demo invocation through `uv sync --extra dev`, polluting the demo container with test tooling.
- **Dockerfile bakes alembic + scripts:** Plan 03 only COPYed `app/` and `seed/`. Plan 09's seed-crm and Plan 09's `make refresh-catalog` both need additional artefacts at runtime (alembic config + parser script), so the Dockerfile got two new builder COPYs and two new runtime COPYs. This is the **correct architectural seam** — production images carry their tooling, not just the runtime app.
- **n_returns floor of 2 (not 1):** the verbatim recipe used `max(1, len(shipped)//10)` and produced a single return when SEED=42 happened to land on 19 SHIPPED orders. Plan 09 SC #10 explicitly expects `>= 2` returns. Floor raised to 2 to satisfy the invariant; the 10% upper bound is unchanged.
- **Determinism scope:** Faker output is byte-identical across runs (customer names + emails hash to the same MD5). `placed_at` timestamps DRIFT across runs because the recipe uses `now = datetime.now(UTC)` and `placed_at = now - timedelta(...)` — by design, so the demo always shows "recent" orders. Plan 10's determinism test must hash STATUS + TOTAL_CENTS without absolute placed_at — documented in this summary's "Issues Encountered" so the Plan 10 author doesn't write a hash that compares wall-clock fields.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 — Blocking] `faker` was a dev dep but `make seed-crm` runs in the production-shape image**

- **Found during:** Task 1 verification (`docker compose exec -T crm python -c "import faker"` → ModuleNotFoundError after first build)
- **Issue:** `services/crm/pyproject.toml` placed `faker>=40,<41` under `[project.optional-dependencies.dev]`. The Dockerfile uses `uv sync --frozen --no-dev`, so the production image (the one `make demo` builds and `make seed-crm` execs into) had no faker. The Make recipe `docker compose exec -T crm uv run python -m app.seed.run` would fail with ModuleNotFoundError on a clean clone.
- **Fix:** Moved `faker>=40,<41` from `[project.optional-dependencies.dev]` to runtime `dependencies`. `polyfactory` stayed in dev (it's a test-only library). Regenerated `uv.lock` via `uv lock` (in a one-shot `ghcr.io/astral-sh/uv` container, host `uv` not required). Rebuilt the crm image — `python -c "import faker"` succeeded post-rebuild.
- **Files modified:** `services/crm/pyproject.toml`, `services/crm/uv.lock`
- **Verification:** `docker compose exec -T crm python -c "import faker; print(faker.VERSION)"` → `40.15.0`. `make seed-crm` runs to completion against the production image without `--extra dev`.
- **Committed in:** `a67c6c1` (Task 1 commit)

**2. [Rule 3 — Blocking] Production crm image missing alembic.ini + alembic/ + scripts/**

- **Found during:** Task 3 (first `make seed-crm` attempt → `FAILED: No 'script_location' key found in configuration` from `alembic upgrade head`)
- **Issue:** Phase 2 Plan 03 wrote a Dockerfile that only COPYed `app/` and `seed/`. Plan 05 added `alembic.ini` + `alembic/`. Plan 08 added `scripts/parse_maslotom.py`. None of those landed in the runtime image. The Make recipes `docker compose exec -T crm uv run alembic upgrade head` (from `make migrate-crm`) and `docker compose exec -T crm uv run python scripts/parse_maslotom.py` (from `make refresh-catalog`) BOTH failed in the production image because the configuration files weren't there.
- **Fix:** Added builder-stage COPYs for `alembic.ini`, `alembic`, and `scripts`; mirrored them into the runtime stage as `COPY --from=builder --chown=app:app` directives. Rebuilt crm.
- **Files modified:** `services/crm/Dockerfile`
- **Verification:** `docker compose exec -T crm ls /app` shows alembic + alembic.ini + scripts alongside app + seed. `make seed-crm` ran cleanly: `alembic upgrade head` applied `be889354607d initial_crm_schema` then `python -m app.seed.run` produced the expected 132/18/55/105/2 row counts.
- **Committed in:** `2961905` (Task 3 commit; Rule 3 fix surfaced during the human-verify checkpoint)

**3. [Rule 1 — Bug] Returns floor of 1 violated SC #10 ("returns >= 2") for the deterministic SEED=42 distribution**

- **Found during:** Task 3 (first successful `make seed-crm` run)
- **Issue:** With SEED=42 and 55 orders, the random.choice(STATUS_DISTRIBUTION) lottery happened to produce 19 SHIPPED orders (the 50% expected value is 27.5 but variance is real). The recipe `n_returns = max(1, len(shipped) // 10)` therefore produced `max(1, 1) = 1` return. Plan 09 SC #10 explicitly states `returns >= 2` and the verifier text says `returns >=2 (ideally ~5)`. The seed thus violated its own spec on the deterministic seed.
- **Fix:** Raised the floor from `max(1, …)` → `max(2, …)`. The 10% upper bound (governing what happens at higher shipped counts) is unchanged. Documented the rationale in the function's docstring.
- **Files modified:** `services/crm/app/seed/returns.py`
- **Verification:** Re-ran `make seed-crm` — produced 2 returns. Re-running idempotently (twice) keeps the count at 2.
- **Committed in:** `2961905` (Task 3 commit)

**4. [Rule 1 — Style] Ruff UP017 + E501 violations in initial seed files**

- **Found during:** Task 1 verification (`make lint-crm` equivalent — `docker compose exec -T crm uv run ruff check app/seed/`)
- **Issue:** The verbatim recipes from RESEARCH/PATTERNS used `from datetime import datetime, timezone` + `timezone.utc`, which Ruff UP017 flags ("Use `datetime.UTC` alias"). Several long comments + docstrings exceeded the 100-char line limit (E501). 8 ruff errors total.
- **Fix:** Switched to `from datetime import UTC, datetime[, ...]` + `datetime.now(UTC)` + `astimezone(UTC)` (matching the existing `services/crm/app/models/customer.py` style); reflowed long comments + docstrings to fit 100 chars.
- **Files modified:** `services/crm/app/seed/customers.py`, `services/crm/app/seed/orders.py`, `services/crm/app/seed/run.py`
- **Verification:** `docker compose exec -T crm uv run ruff check --no-cache app/seed/` → "All checks passed!". `mypy app/seed/` → "Success: no issues found in 6 source files".
- **Committed in:** `a67c6c1` (Task 1 commit; the fixes were applied before the initial commit landed so the deviation lives inside Task 1's commit, not as a separate fix commit)

---

**Total deviations:** 4 auto-fixed (3 Rule 3/1 functional + 1 Rule 1 style)
**Impact on plan:** All four were essential for plan correctness. Faker + Dockerfile fixes reflect that Plan 03 / Plan 04 didn't fully anticipate Plan 09's runtime needs — these are real cross-plan stitching gaps, not scope creep. The returns floor + ruff fixes are local correctness. No new files outside the plan's expected output, no scope expansion.

## Issues Encountered

### Determinism scope (informational; not a fix)

The seed is **deterministic in faker output** (customer name+email hash byte-identical across two consecutive runs), but **wall-clock timestamps DRIFT** because the recipe uses `now = datetime.now(UTC)` and computes `placed_at = now - timedelta(...)` for every order. Run at T0 → placed_at relative to T0; run at T1 → placed_at relative to T1, so absolute timestamps shift by `T1 - T0`. This is **by design** so the demo always shows "recent" orders.

Plan 10's `test_seed_is_deterministic` test must hash data without absolute timestamps — for example:

```python
# WRONG (will flake):
SELECT md5(string_agg(customer_email || ':' || status::text || ':' || total_cents::text || ':' || placed_at::text, '|' ORDER BY placed_at, customer_email)) FROM orders;

# RIGHT (deterministic):
SELECT md5(string_agg(customer_email || ':' || status::text || ':' || total_cents::text, '|' ORDER BY customer_email, status::text, total_cents)) FROM orders;
```

Verified live: the right-side hash is byte-identical across two seed runs (`f0b0445f45b9fa5703b1956007872a11` both times).

### Worktree compose stack lifecycle

The orchestrator note flagged that the user's main-repo compose stack was stopped during 02-07. To run the human-verify checkpoint live, this executor brought up the worktree's own compose stack (project name auto-derived from the worktree dir: `agent-a0227482be06affb6_*`). The stack is currently RUNNING and must be torn down before this executor returns — see "Cleanup" below.

## User Setup Required

None — no external service configuration required. The only host requirements are Docker, Make, and a POSIX shell (sed, cp, rm), which the existing dev box already has.

## Cleanup

The worktree's compose stack is up (postgres + redis + backend + crm + user-frontend + admin-frontend, all healthy, all on the `agent-a0227482be06affb6_*` project). The orchestrator note explicitly says: "Tear it down before returning." This will be done after the SUMMARY.md commits and before the final return message.

## Next Phase Readiness

- **Plan 10 (CRM tests):** unblocked. The DB is populated with the expected row counts (132 products, 18 customers, 55 orders, 105 order_items, 2 returns) and the seed re-runs cleanly. Plan 10 author should adopt the time-stripped hash pattern documented in "Issues Encountered §determinism scope".
- **Plan 11 (phase verification):** unblocked. All Phase 2 SC1 row-count expectations are met live; SC5 (verify-seam) passes locally; the API endpoints serve seeded data.
- **Phase 5 (agents):** the seeded DB has Cyrillic customer names + Ukrainian return reasons + business-hours-clustered orders ready for Order Lookup + Catalog Q&A + Returns/Cancel agents to query via crm:8000.

## Self-Check: PASSED

Verified after writing this SUMMARY:

```bash
$ for f in __init__ run customers orders returns return_reasons; do
    test -f "services/crm/app/seed/$f.py" && echo "FOUND: $f.py" || echo "MISSING";
  done
FOUND: __init__.py / run.py / customers.py / orders.py / returns.py / return_reasons.py

$ git log --oneline -4
2961905 fix(02-09): bake Alembic + scripts into runtime image; raise returns floor to 2
608c2b5 feat(02-09): fill migrate-crm + seed-crm; add migrate-crm-revision, refresh-catalog, verify-seam
a67c6c1 feat(02-09): add CRM seed module (faker-driven, deterministic)
2cd06a4 (worktree base; pre-existing)

$ docker compose exec -T postgres psql -U agentkit -d agentkit_crm -tAc "SELECT count(*) FROM products;"
132
$ make verify-seam 2>&1 | tail -2
PASS: docker-compose.yml is valid without services/crm/
```

All claimed artefacts exist; all three task commits are in the worktree branch.

---
*Phase: 02-dummy-crm-service-seed*
*Completed: 2026-05-02*
