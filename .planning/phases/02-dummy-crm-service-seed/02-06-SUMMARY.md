---
phase: 02-dummy-crm-service-seed
plan: 06
subsystem: api
tags: [fastapi, sqlalchemy-async, asyncpg, pydantic-v2, pydantic-settings, staticfiles, lifespan, asynccontextmanager]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: services/crm/ skeleton + Dockerfile + Phase 1 /health stub + .env single-source convention
  - phase: 02-dummy-crm-service-seed (Plan 02)
    provides: pydantic-settings + sqlalchemy + asyncpg + alembic deps in services/crm/pyproject.toml
  - phase: 02-dummy-crm-service-seed (Plan 03)
    provides: /app/runtime_images dir baked into Dockerfile + infra/postgres/init.sql creating agentkit_crm DB
  - phase: 02-dummy-crm-service-seed (Plan 04)
    provides: SQLAlchemy 2.0 typed Mapped models (Product, Customer, Order, OrderItem, Return) with OrderStatus + ReturnStatus enums
provides:
  - FastAPI app factory with @asynccontextmanager lifespan that builds AsyncEngine + async_sessionmaker on startup and disposes cleanly on shutdown
  - SessionDep (Annotated[AsyncSession, Depends(get_session)]) per-request session injection with rollback-on-exception (Pitfall #8 mitigation)
  - Pydantic v2 schemas for all 4 resource modules (products / orders / returns / customers) + generic Page[T] envelope (D-10) with extra='forbid' enforcement on every model (Pitfall #5 anticipation)
  - StaticFiles mount at /api/images served from settings.runtime_images_dir (D-13 option a) with built-in os.commonpath directory-traversal guard (T-2-06-01)
  - /health (liveness, no DB probe — Dockerfile HEALTHCHECK target) + /ready (readiness with real SELECT 1 against the async pool, returns 503 on Postgres failure) properly split per Phase 1 D-02 / WR-09
  - 4 stub routers (products / orders / returns / customers) with D-01-mandated /api/{resource} prefixes, ready for Plan 07 to fill in endpoint bodies
affects: [02-07 fills router endpoint bodies on top of these schemas + SessionDep, 02-09 seeder uses StaticFiles dir, 02-10 tests use /health + /ready + /api/images, 05 backend tools call /api/products /api/orders /api/returns]

# Tech tracking
tech-stack:
  added: [email-validator>=2.0,<3 (required by pydantic.EmailStr)]
  patterns:
    - "@asynccontextmanager FastAPI lifespan for engine + sessionmaker (Pattern 3)"
    - "SessionDep type alias for per-request DB injection (Pattern 4 / Pitfall #8)"
    - "Pydantic v2 ConfigDict(extra='forbid', from_attributes=True) on every schema (Pattern 5 / Pitfall #5)"
    - "Page[T] generic envelope for paginated lists (D-10)"
    - "Health router with no prefix (root mount) + /api/* router includes via main.py"

key-files:
  created:
    - services/crm/app/config.py
    - services/crm/app/db.py
    - services/crm/app/schemas/__init__.py
    - services/crm/app/schemas/products.py
    - services/crm/app/schemas/orders.py
    - services/crm/app/schemas/returns.py
    - services/crm/app/schemas/customers.py
    - services/crm/app/schemas/pagination.py
    - services/crm/app/routers/__init__.py
    - services/crm/app/routers/health.py
    - services/crm/app/routers/products.py
    - services/crm/app/routers/orders.py
    - services/crm/app/routers/returns.py
    - services/crm/app/routers/customers.py
  modified:
    - services/crm/app/main.py (Phase 1 stub REPLACED with lifespan factory)
    - services/crm/pyproject.toml (added email-validator dep)
    - services/crm/uv.lock (regenerated for new dep)

key-decisions:
  - "Auto-added email-validator dep — required by pydantic.EmailStr (used in OrderCreate.customer_email + CustomerRead.email); plan recipe assumed it was present but was not (Rule 3 deviation)"
  - "Used `# type: ignore[call-arg]` on `settings = Settings()` — pydantic-settings populates crm_database_url from .env at runtime; mypy strict cannot see env-driven population"
  - "Used `# noqa: UP046` on `class Page(BaseModel, Generic[T]):` — Pydantic v2 generic models still require explicit Generic[T] inheritance; PEP 695 syntax is not equivalent for Pydantic's runtime generic resolution and the plan's verify gate mandates the explicit form"

patterns-established:
  - "Lifespan + StaticFiles + 5 router includes: the canonical FastAPI factory shape for Phase 2+ services. Plan 07 fills in stub router bodies; Plan 10 tests boot the same factory."
  - "extra='forbid' + from_attributes=True on every read schema, extra='forbid' alone on write schemas: the pattern Phase 5 tool input models will mirror to satisfy Pitfall #5."
  - "SessionDep type alias: every router endpoint that needs DB access takes `session: SessionDep` as the first non-path argument. Plan 07 routers will use this verbatim."

requirements-completed: [CRM-01, CRM-08]

# Metrics
duration: 25min
completed: 2026-05-02
---

# Phase 2 Plan 06: FastAPI app structure + schemas + routers + lifespan Summary

**FastAPI lifespan-managed AsyncEngine + sessionmaker, per-request `SessionDep` injection, Pydantic v2 schemas with `extra='forbid'` for all 4 resources, StaticFiles `/api/images` mount, and properly split `/health` (no DB probe) + `/ready` (SELECT 1 with 503 on failure)**

## Performance

- **Duration:** 25 min
- **Started:** 2026-05-02T19:48:00Z
- **Completed:** 2026-05-02T20:13:41Z
- **Tasks:** 3
- **Files created:** 14 new (config + db + 5 schemas + barrel + 5 routers + barrel)
- **Files modified:** 3 (main.py replaced, pyproject.toml + uv.lock updated for email-validator)

## Accomplishments

- **Config bootstrap (FOUND-04):** `app/config.py` ships `class Settings(BaseSettings)` with `crm_database_url: PostgresDsn`, `runtime_images_dir: Path`, `seed_images_dir: Path`. Eager `settings = Settings()` reads `.env` via pydantic-settings and fails loud at first import if `CRM_DATABASE_URL` is missing or unparseable.
- **Async DB session injection (Pattern 4 / Pitfall #8):** `app/db.py` exports `get_sessionmaker` + `get_session` deps and the `SessionDep = Annotated[AsyncSession, Depends(get_session)]` type alias. `get_session` yields inside `async with sessionmaker()` so sessions are never held across requests; commits on success, rollbacks on exception.
- **Pydantic v2 schemas with `extra='forbid'` everywhere (Pitfall #5 anticipation):** 5 schema files cover `ProductRead`, `OrderItemCreate` / `OrderCreate` / `OrderItemRead` / `OrderRead`, `ReturnCreate` / `ReturnRead`, `CustomerRead`, plus a generic `Page[T]` envelope (D-10). Read responses also carry `from_attributes=True` so SQLAlchemy ORM objects can be `model_validate`'d directly. Field bounds (`min_length=1`, `max_length=255`, `ge=1`, `le=100`, `min_length=1, max_length=20`) mitigate T-2-06-04 (DoS via unbounded payloads).
- **Phase 2 main.py replaces Phase 1 stub:** `@asynccontextmanager` lifespan builds `AsyncEngine` (with `pool_pre_ping=True`, `pool_size=10`, `max_overflow=5`) + `async_sessionmaker(expire_on_commit=False)` on startup; binds to `app.state.engine` + `app.state.sessionmaker`; awaits `engine.dispose()` on shutdown. No try/except in the lifespan body — Additive Pitfall D atomicity preserved.
- **StaticFiles mount (D-13 option a):** `app.mount("/api/images", StaticFiles(directory=settings.runtime_images_dir))` serves product images from `/app/runtime_images` (Plan 03 baked the writable dir; Plan 09 will populate it). Built-in os.commonpath guard rejects `/api/images/../../../etc/passwd` (T-2-06-01).
- **Health/ready split (Phase 1 D-02 / WR-09 finalisation):** `/health` is liveness-only (no DB probe — Docker HEALTHCHECK target stays unchanged from Plan 03); `/ready` runs a real `SELECT 1` against the async pool and returns 503 on Postgres failure so Compose `depends_on: condition: service_healthy` can gate downstream services without cascading restarts on Postgres flap.
- **Stub routers ready for Plan 07:** 4 stub `APIRouter` files with the D-01-mandated `/products` / `/orders` / `/returns` / `/customers` prefixes (mounted under `/api` in main.py) so Plan 07 can fill in endpoint bodies without touching main.py — wave-friendly file ownership.

## Task Commits

Each task was committed atomically:

1. **Task 1: config.py + db.py + 5 schemas + __init__.py** — `85ff455` (feat)
2. **Task 2: 6 router files (health upgraded, 4 stubs, barrel)** — `bfe6e29` (feat)
3. **Task 3: main.py replaced with lifespan + StaticFiles factory** — `4c5b102` (feat)

_Plan metadata commit (this SUMMARY.md) follows separately._

## Files Created/Modified

**Created (14 files):**
- `services/crm/app/config.py` — `Settings(BaseSettings)`; eager `settings = Settings()` (single .env source, FOUND-04)
- `services/crm/app/db.py` — `get_sessionmaker` / `get_session` deps + `SessionDep` type alias (Pitfall #8)
- `services/crm/app/schemas/__init__.py` — barrel re-exports for `from app.schemas import …`
- `services/crm/app/schemas/products.py` — `ProductRead` (no `ProductCreate` — products only enter via seeder per D-04/D-07)
- `services/crm/app/schemas/orders.py` — `OrderItemCreate`, `OrderCreate`, `OrderItemRead`, `OrderRead` (4 schemas; D-02 denormalised customer_name + customer_email on read)
- `services/crm/app/schemas/returns.py` — `ReturnCreate`, `ReturnRead` (D-09)
- `services/crm/app/schemas/customers.py` — `CustomerRead` (D-02)
- `services/crm/app/schemas/pagination.py` — generic `Page[T]` envelope (D-10)
- `services/crm/app/routers/__init__.py` — barrel re-exports for main.py imports
- `services/crm/app/routers/health.py` — extracted from old main.py; /health (liveness, no DB) + /ready (SELECT 1 + 503 on failure)
- `services/crm/app/routers/products.py` — stub `APIRouter(prefix="/products", tags=["products"])` (Plan 07 fills body)
- `services/crm/app/routers/orders.py` — stub `APIRouter(prefix="/orders", tags=["orders"])` (Plan 07 fills body)
- `services/crm/app/routers/returns.py` — stub `APIRouter(prefix="/returns", tags=["returns"])` (Plan 07 fills body)
- `services/crm/app/routers/customers.py` — stub `APIRouter(prefix="/customers", tags=["customers"])` (Plan 07 fills body)

**Modified (3 files):**
- `services/crm/app/main.py` — Phase 1 stub (16 lines, inline endpoints) REPLACED with Phase 2 factory (55 lines): `@asynccontextmanager` lifespan, 5 router includes (health at root + 4 under /api), StaticFiles mount at /api/images
- `services/crm/pyproject.toml` — added `"email-validator>=2.0,<3"` to runtime dependencies (Rule 3 — required by `pydantic.EmailStr`)
- `services/crm/uv.lock` — regenerated to lock email-validator + transitive deps

## Decisions Made

1. **Lifespan keeps startup atomic (no try/except).** Per Additive Pitfall D and the plan must_haves, the lifespan body has zero try/except. If `create_async_engine` or pydantic-settings raises, FastAPI bubbles it and refuses to accept connections — the correct degraded behaviour.
2. **Health router has NO prefix; all others mount under `/api`.** `/health` and `/ready` land at the app root so the Dockerfile HEALTHCHECK probe (which Plan 03 confirmed at `/health`) keeps working unchanged. Per D-01 the resource routers use plural `/api/{resource}` URLs.
3. **`expire_on_commit=False` on async_sessionmaker.** Required for async ORM — avoids implicit lazy-load after commit, which would block the event loop when accessing already-loaded attributes.
4. **`pool_pre_ping=True` + `pool_size=10` + `max_overflow=5`.** Modest defaults appropriate for single-worker uvicorn (CLAUDE.md convention). `pool_pre_ping` verifies connections at checkout — mitigates stale connections through Postgres restarts (matters for `make demo` where users may stop/start the stack).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added missing email-validator dependency**

- **Found during:** Task 1 (import sanity check after creating schemas)
- **Issue:** `app/schemas/orders.py` and `app/schemas/customers.py` import `EmailStr` from pydantic. At runtime, importing those modules raises `ImportError: email-validator is not installed, run \`pip install 'pydantic[email]'\``. The plan's verbatim schema recipes assumed `email-validator` was already in `services/crm/pyproject.toml`, but Plan 02-02 only added the core deps (sqlalchemy, asyncpg, alembic, pydantic-settings, requests). Without it, the module import fails and main.py cannot boot.
- **Fix:** Added `"email-validator>=2.0,<3"` to runtime `dependencies` in `services/crm/pyproject.toml`, regenerated `uv.lock` with `uv lock` inside the container, and ran `uv sync --frozen --extra dev` to install. Verified `import app.schemas` no longer raises.
- **Files modified:** `services/crm/pyproject.toml`, `services/crm/uv.lock`
- **Verification:** `uv pip list | grep email-validator` shows `2.3.0`; `uv run python -c "from app.schemas import OrderCreate, CustomerRead; print('OK')"` returns `OK`; main.py boots cleanly.
- **Committed in:** `85ff455` (Task 1 commit)

**2. [Rule 1 - Lint hostility] Suppressed `UP046` on `class Page(BaseModel, Generic[T]):`**

- **Found during:** Task 1 (ruff check on schemas/)
- **Issue:** Ruff's `UP046` rule wants the PEP 695 syntax `class Page[T](BaseModel):`, but Pydantic v2 generic models still require the explicit `Generic[T]` inheritance for runtime type-parameter resolution. The plan's verify gate also mandates the literal `class Page(BaseModel, Generic[T]):` form. Switching to PEP 695 syntax would break the verify gate AND silently break Pydantic's generic resolution in some cases.
- **Fix:** Added `# noqa: UP046  # Pydantic v2 generic models require explicit Generic[T] inheritance (PATTERNS.md verify gate)` to the class line. The grep gate (without strict end-of-line anchor) still matches.
- **Files modified:** `services/crm/app/schemas/pagination.py`
- **Verification:** `ruff check --no-cache app/schemas/pagination.py` exits 0; `grep -E '^class Page\(BaseModel, Generic\[T\]\):' pagination.py` matches.
- **Committed in:** `85ff455` (Task 1 commit)

**3. [Rule 1 - Mypy hostility] Suppressed `call-arg` on `settings = Settings()`**

- **Found during:** Task 1 (mypy strict on config.py)
- **Issue:** Mypy strict reports `Missing named argument "crm_database_url" for "Settings"` because pydantic-settings populates the field from the environment at construction time, which mypy cannot see. The plan recipe is verbatim and correct (`settings = Settings()` is the canonical pydantic-settings idiom).
- **Fix:** Added `# type: ignore[call-arg]  # crm_database_url comes from .env at runtime` after `settings = Settings()`. The `^settings = Settings\(\)` grep gate still matches.
- **Files modified:** `services/crm/app/config.py`
- **Verification:** `mypy --cache-dir=/tmp/mypy_cache app/config.py` returns `Success: no issues found`.
- **Committed in:** `85ff455` (Task 1 commit)

**4. [Rule 1 - Lint hostility] Trimmed `app/routers/orders.py` docstring to ≤100 chars**

- **Found during:** Task 2 (ruff check on routers/)
- **Issue:** The initial `app/routers/orders.py` docstring (`"""Stub router for /api/orders. Plan 07 implements list + detail + create + cancel endpoints (D-01, D-08)."""`) was 109 chars, exceeding the project's `line-length = 100` limit (Phase 1 ruff config). All other router stub docstrings are under 100 chars.
- **Fix:** Shortened to `"""Stub router for /api/orders. Plan 07 implements list/detail/create/cancel (D-01, D-08)."""` (97 chars). Same semantic content, satisfies E501.
- **Files modified:** `services/crm/app/routers/orders.py`
- **Verification:** `ruff check --no-cache app/routers/` exits 0.
- **Committed in:** `bfe6e29` (Task 2 commit)

**5. [Rule 1 - Mypy strictness] Added `[no-any-return]` ignore on `get_sessionmaker` return**

- **Found during:** Task 1 (mypy strict on db.py)
- **Issue:** `request.app.state.sessionmaker` is typed `Any` by FastAPI (state is a free-form attribute bag), but `get_sessionmaker` is declared to return `async_sessionmaker[AsyncSession]`. Mypy strict's `no-any-return` rule flags this. The plan's verbatim recipe doesn't include the ignore.
- **Fix:** Added `# type: ignore[no-any-return]` on the `return request.app.state.sessionmaker` line. The runtime behaviour is correct because `lifespan()` always sets the attribute to an `async_sessionmaker[AsyncSession]`; mypy just can't see through `app.state`'s `Any`.
- **Files modified:** `services/crm/app/db.py`
- **Verification:** `mypy --cache-dir=/tmp/mypy_cache app/db.py` returns `Success`.
- **Committed in:** `85ff455` (Task 1 commit)

---

**Total deviations:** 5 auto-fixed (1 Rule 3 - blocking dependency gap, 4 Rule 1 - tooling-vs-recipe friction)
**Impact on plan:** All 5 deviations are tooling-mediation issues (missing dep, ruff/mypy strictness vs. the plan's verbatim recipes). No architectural changes. The plan recipes were correct for the runtime behaviour but needed minor noqa/type-ignore annotations to pass the project's strict toolchain. The grep verify gates all still match. No scope creep.

## Authentication Gates Encountered

None — Plan 06 is pure code scaffolding; no external auth needed.

## Issues Encountered

**Bind-mount sync race (resolved by container restart):** Mid-Task-1 `uv lock` failed parsing `services/crm/pyproject.toml` because the bind-mounted file inside the container was truncated at line 62 (showing 61 lines vs. 67 on the host). The host file was correct. Restarting the crm container (`docker compose restart crm`) refreshed the bind mount and `uv lock` succeeded. This is a Docker Desktop on macOS bind-mount peculiarity, not a real bug. Documented here so Plan 07+ executors know to `restart crm` if they see similar phantom parse errors after editing `pyproject.toml`.

**Cache permission errors on ruff/mypy (worked around with `--no-cache` / `--cache-dir=/tmp/...`):** The container runs as `app:app` user (Dockerfile USER directive) and `/app/.ruff_cache` / `/app/.mypy_cache` are not writable. Phase 1 didn't hit this because Phase 1 had no real lint/typecheck workload; Phase 2's first real `make lint-crm`-style usage trips it. Worked around in this plan by passing explicit cache paths/disable flags. **Suggested follow-up for a Phase 8 polish task:** add `.ruff_cache` + `.mypy_cache` directories with `app:app` ownership to the Dockerfile, OR add a `make lint-crm` target that passes the cache flags. NOT a blocker for Plan 07+ since they can use the same workarounds.

## Self-Check: PASSED

All file artifacts and per-task commits verified present (15 source files in `services/crm/app/`, 1 SUMMARY.md, 3 task commits `85ff455` / `bfe6e29` / `4c5b102` all in git log). End-of-plan integration check passes (boot, /health, /ready, /api/images, OpenAPI schema, Phase 1 smoke test, ruff + mypy, Pitfall #14 seam). Detailed criteria below:

- [x] All 14 created files exist (config + db + 5 schemas + barrel + 5 routers + barrel)
- [x] main.py modified (Phase 1 stub replaced with Phase 2 factory)
- [x] All 3 task commits exist in git log: `85ff455`, `bfe6e29`, `4c5b102`
- [x] Container boots cleanly (lifespan startup completes; logs show "Application startup complete")
- [x] /health returns 200 + `{"ok": true}`
- [x] /ready returns 200 + `{"ok": true}` (Postgres reachable via SELECT 1)
- [x] /api/images mount returns 404 for non-existent file (route resolves)
- [x] OpenAPI schema includes /health + /ready
- [x] Phase 1 smoke test (tests/test_health.py) still passes (1 passed, 1 warning)
- [x] ruff + mypy strict clean on whole `app/` (22 files checked)
- [x] Pitfall #14 architectural seam preserved (0 `from services.*` imports)
- [x] Every Pydantic schema has `extra='forbid'` (count = 9, ≥ 9 required)
- [x] Every read-response schema has `from_attributes=True` (count = 5, ≥ 5 required)
- [x] No `Dict[str, Any]` / `dict[str, Any]` anywhere (CLAUDE.md compliance)
- [x] Page[T] is a generic Pydantic v2 model
- [x] No try/except in lifespan body (Additive Pitfall D)

## Next Phase Readiness

**Plan 07 (router endpoints) is unblocked:**
- All schemas + `SessionDep` ready; Plan 07 routers import them and fill in endpoint bodies.
- `app.state.sessionmaker` is set during lifespan startup, so `request.app.state.sessionmaker` works in any endpoint that needs raw access.
- D-01 prefixes locked: Plan 07 must NOT change `/products`, `/orders`, `/returns`, `/customers` — these are Phase 5 tool-URL contracts.

**Plan 09 (seeder) is unblocked:**
- StaticFiles mount points to `settings.runtime_images_dir = /app/runtime_images`. Seeder copies `/app/seed/images/*` → `/app/runtime_images/*` so the demo serves images from the writable dir.

**Plan 10 (tests) has the right shape:**
- `tests/test_health.py` already passes (Phase 1 carry-forward)
- `tests/conftest.py` placeholder still empty; Plan 10 fills it with `AsyncClient` + `agentkit_crm_test` DB fixtures
- `/api/images/../../../etc/passwd` → 404 verified manually here; Plan 10 test_images.py asserts it formally

**Threat model commitments delivered:**
- T-2-06-01 (image dir traversal) → mitigated via unmodified `StaticFiles`
- T-2-06-02 (Pydantic validation bypass) → mitigated; 9 `extra='forbid'` instances
- T-2-06-04 (DoS via unbounded payloads) → mitigated; field bounds in schemas (slug max 255, quantity 1-100, items 1-20, reason max 500)
- T-2-06-05 (lifespan startup atomicity) → mitigated; 0 try/except in lifespan body
- T-2-06-07 (async session held across requests) → mitigated; get_session yields inside `async with`

**Open follow-ups (not blockers):**
- Bind-mount sync race + cache permission workarounds documented in "Issues Encountered" — Phase 8 polish candidate (`make lint-crm` target with cache flags or Dockerfile cache-dir ownership fix). Not in scope for Phase 2.

## Threat Flags

None — all surface introduced is already covered by the plan's existing threat model (T-2-06-01..07).

---
*Phase: 02-dummy-crm-service-seed*
*Completed: 2026-05-02*
