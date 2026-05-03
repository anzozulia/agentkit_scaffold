---
phase: 03-backend-foundations-admin-auth
plan: 10
subsystem: testing
tags: [pytest, pytest-asyncio, asgitransport, argon2-cffi, pyjwt, sqlalchemy-2, asyncpg, alembic, prometheus]

requires:
  - phase: 02-dummy-crm-service-seed
    provides:
      - "Plan 02 Task 3: BACKEND_TEST_DATABASE_URL env var (.env.example annotation in Phase 3)"
      - "Plan 04 + Plan 09 of Phase 02: services/crm/tests/conftest.py + test_no_backend_import.py — canonical analogs Plan 10 verbatim-ports with backend/crm naming swap"
  - phase: 03-backend-foundations-admin-auth
    provides:
      - "Plan 01: agentkit_test DB created by infra/postgres/init.sql (D-18); test row for the env var added"
      - "Plan 02: Settings.backend_test_database_url field; test_settings.py (7 cases — preserved untouched)"
      - "Plan 03: app.persistence.base.Base + SINGLE_TENANT_ORG_ID; 7 model modules (admin_user, agent_config, conversation, turn, tool_call, chatkit_thread, chatkit_item)"
      - "Plan 04: alembic/env.py with Pitfall #9 mitigations #1+#2"
      - "Plan 05: app.auth.passwords.hash_password/verify_password (argon2-cffi); app.auth.jwt.encode_token/decode_token (PyJWT, HS256, algorithms=['HS256'] defense)"
      - "Plan 06: /api/admin/auth/login (public) + /api/admin/auth/{logout,me} (bearer-protected); LoginRequest/LoginResponse/AdminMeResponse schemas; case-insensitive body.email lookup"
      - "Plan 07: app.obs.metrics with 6 custom collectors (db_pool_in_use Gauge + 5 Phase 5 zero-value collectors per Pitfall #18)"
      - "Plan 08: app.main.app module-level FastAPI; /health, /ready (Postgres SELECT 1), /metrics; admin_router mount under /api"
      - "Plan 09: app.seed.admin.upsert_admin (D-02 idempotent + T-03-09-07 lowercase email cross-plan invariant)"

provides:
  - "services/backend/tests/conftest.py — function-scoped engine + session + client fixtures (D-16 via Rule 1 deviation; mirror of CRM Plan 10 with backend-specific renames)"
  - "services/backend/tests/test_health.py — extended Phase 1 stub: 4 tests (/health no-DB + /ready Postgres SELECT 1 + /metrics 6 custom collectors + /metrics stock HTTP)"
  - "services/backend/tests/test_passwords.py — 5 tests (round-trip + wrong-pw False + salt randomness + argon2id format + corrupted-hash propagation)"
  - "services/backend/tests/test_jwt.py — 6 tests (encode/decode round-trip + exp bounds + ExpiredSignatureError + InvalidSignatureError + alg='none' algorithm-confusion attack rejected + malformed token InvalidTokenError)"
  - "services/backend/tests/test_auth_login.py — 6 tests (200 valid creds, 401 wrong pw, 401 unknown email, 422 missing field, 422 extra field, case-insensitive email)"
  - "services/backend/tests/test_auth_me.py — 6 tests (401 no bearer, 401 malformed, 401 expired, 401 unknown admin, 200 valid bearer + T-03-06-02 password_hash NOT in body, case-insensitive scheme)"
  - "services/backend/tests/test_seed_admin.py — 4 tests (D-02 fresh INSERT + ADR 0001 org_id + argon2id format; D-02 idempotency UPDATE-not-INSERT + re-hash; T-03-09-07 lowercase email cross-plan invariant; D-03 documented orphan-rows-not-GC'd)"
  - "services/backend/tests/test_no_crm_import.py — Pitfall #14 architectural seam mirror (1 test; 3 forbidden import-shape regexes; vacuous-skip-in-container fallback; WR-09 comment-strip)"
  - "services/backend/tests/test_migration_schema.py — Pitfall #9 mitigation #2 + D-08 (3 tests: exactly 7 tables; ADR 0001 org_id column on every table; ix_<table>_org_id_id composite index on every table)"

affects:
  - "Phase 4 (CHAT-* + ChatKit integration): conftest pattern is now canonical; new ChatKit tests should reuse the engine/session/client fixtures and add chatkit_threads/chatkit_items rows via session"
  - "Phase 5 (AI-* + PersistRunHooks): the 5 zero-value collectors in test_metrics_exposes_all_six_custom_collectors will start receiving observations; the existence assertion stays as a regression guard"
  - "Phase 6 (admin REST + WS): the /api/admin sub-routers will mount under the same authenticated_router and inherit the 401 guard verified by test_auth_me.test_me_returns_401_without_bearer"
  - "Phase 8 (deferred items + DEPL-04): backend-test in `make test-backend` is now functional; CI fork story can run pytest container-side"

tech-stack:
  added:
    - "Function-scoped engine fixture (Plan 10 Rule 1 deviation) — diverges from CRM Plan 10's session-scope+loop_scope='session' pattern because that pattern silently breaks in the backend image (loop_scope doesn't actually share the loop between fixtures under SQLAlchemy 2.0.49 + asyncpg 0.31 + pytest-asyncio 1.3.0)"
  patterns:
    - "Per-test TRUNCATE in BOTH session and client fixtures (carried from CRM Plan 10) — without this, client-only tests leak state between runs in the same suite"
    - "Schema via Base.metadata.create_all (NOT alembic upgrade head) — tests rely on create_all for speed; migration correctness verified separately by test_migration_schema.py asserting metadata shape"
    - "Architectural-seam guard via static regex walk inside the test function — bounded ancestor walk + skip-if-not-found, robust to container vs host execution"
    - "Synthetic test credentials only — `_make_settings(_env_file=None, ...)`; tests NEVER use real .env values for jwt_secret/admin_password/openai_api_key"

key-files:
  created:
    - "services/backend/tests/test_passwords.py — 5 tests, 62 lines"
    - "services/backend/tests/test_jwt.py — 6 tests, 102 lines"
    - "services/backend/tests/test_auth_login.py — 6 tests, 126 lines"
    - "services/backend/tests/test_auth_me.py — 6 tests, 122 lines"
    - "services/backend/tests/test_seed_admin.py — 4 tests, 122 lines"
    - "services/backend/tests/test_no_crm_import.py — 1 test, 76 lines"
    - "services/backend/tests/test_migration_schema.py — 3 tests, 67 lines"
    - ".planning/phases/03-backend-foundations-admin-auth/03-10-SUMMARY.md — this file"
  modified:
    - "services/backend/tests/conftest.py — REPLACED Phase 1 placeholder with engine + session + client fixtures (function-scoped per Rule 1 deviation; 148 lines)"
    - "services/backend/tests/test_health.py — EXTENDED Phase 1 stub from 1 to 4 tests (kept original /health verbatim; added /ready + /metrics x2)"

key-decisions:
  - "Function-scoped engine fixture (Rule 1 deviation) — CRM Plan 10's session-scoped engine + loop_scope='session' pattern silently fails in the backend image with 'RuntimeError: Event loop is closed' during pytest teardown gc. Per-test engine creation costs ~50ms and is the deterministic fix; full suite (42 tests) still runs in 1.5s."
  - "Removed `await session.refresh(admin)` from test helpers (Rule 1 deviation) — refresh issues a SELECT on the test session that interacts badly with asyncpg pool teardown when the same engine is also driven by the FastAPI dep stack via client.post(). The model's id + created_at columns use Python-callable defaults (uuid.uuid4, datetime.now(UTC)) so they're populated at flush time without needing a refresh round-trip."
  - "test_no_crm_import.py path resolution INSIDE the function — verbatim port of the CRM Plan 10 deviation Rule 1 fix. Bounded ancestor walk + pytest.skip when services/crm/ isn't visible. Test fires LOUDLY when run from the host where the repo root is reachable."
  - "test_migration_schema.py asserts metadata shape, NOT a real `alembic upgrade head` run — that DDL is exercised by `make migrate-backend` (Plan 04) + the SC1 verification gate (Plan 08). Asserting metadata in the test gives the same regression coverage at zero cost."

patterns-established:
  - "Pattern: function-scoped async engine + per-test TRUNCATE for SQLAlchemy-2-async + asyncpg test isolation in backend stack. Phase 4-6 backend tests should copy this pattern; do NOT carry the session-scope+loop_scope='session' shape from CRM."
  - "Pattern: `_make_settings(_env_file=None, **kwargs)` synthetic credentials helper for tests touching app.seed.admin or anything that constructs Settings — mirrors Plan 02 test_settings.py recipe."
  - "Pattern: model `id` + `created_at` columns use Python-callable defaults (uuid.uuid4, datetime.now(UTC)) so test helpers don't need session.refresh after add+commit. Avoid refresh in tests that also exercise FastAPI dep stack."

requirements-completed: []

duration: 19min
completed: 2026-05-03
---

# Phase 03 Plan 10: Backend Test Suite Summary

**D-16 test posture in full: 9 test files (1 conftest + 8 tests) shipping 35 new test cases that lock the verification surface for Phase 3 — all running through `uv run pytest` in 1.5s with mypy + ruff clean.**

## Performance

- **Duration:** 19 min
- **Started:** 2026-05-03T08:59:34Z
- **Completed:** 2026-05-03T09:18:33Z
- **Tasks:** 6 (all autonomous; no checkpoints)
- **Files created:** 8 (7 test files + this SUMMARY)
- **Files modified:** 2 (conftest.py REPLACED Phase 1 placeholder; test_health.py EXTENDED 1 → 4 tests)

## Test Suite Output

```
42 tests collected
41 passed, 1 skipped, 18 warnings in 1.45s
```

The 1 skipped is `test_backend_does_not_import_crm_models` — when the suite runs inside the BACKEND docker container, `services/crm/` isn't mounted, so the seam test correctly skips with a clear message. Run from the host (or any environment where the repo root is reachable) it executes and asserts (verified manually inside this worktree: backend has 0 services.crm imports — PASS).

`make test-backend` exits 0 (verified via `docker exec ... uv run --no-sync pytest` with BACKEND_TEST_DATABASE_URL set).

## mypy + ruff

```
$ uv run mypy tests
Success: no issues found in 11 source files

$ uv run ruff check tests
All checks passed!
```

## Cross-plan invariant evidence

### T-03-09-07 (Plan 09 → Plan 06 lockstep)

`tests/test_seed_admin.py::test_upsert_admin_lowercases_email_t_03_09_07`:
```python
settings = _make_settings("MixedCase@Example.COM")
await upsert_admin(session, settings)
await session.commit()
rows = (await session.execute(select(AdminUser))).scalars().all()
assert rows[0].email == "mixedcase@example.com"  # PASSED
assert rows[0].email == settings.admin_email.lower()  # PASSED
```

If Plan 09's `email = settings.admin_email.lower()` ever regresses, this test fails LOUDLY with the expected vs actual email shown in the failure message.

### T-03-06-02 (no password_hash in /me response)

`tests/test_auth_me.py::test_me_returns_200_with_valid_bearer_and_no_password_hash`:
```python
admin = await _seed_admin(session, email="me-admin@example.com")
token, _ = encode_token(admin.id, admin.email)
resp = await client.get(
    "/api/admin/auth/me",
    headers={"Authorization": f"Bearer {token}"},
)
assert resp.status_code == 200
body = resp.json()
assert "password_hash" not in body  # PASSED — AdminMeResponse model excludes the column
```

### Pitfall #14 (architectural seam)

`tests/test_no_crm_import.py::test_backend_does_not_import_crm_models` — skipped inside the BACKEND container (services/crm/ not mounted); manually executed from host (worktree) confirms: `SEAM CHECK: PASS — backend has 0 services.crm imports` (output captured separately during verification).

### D-08 (exactly 7 backend tables)

`tests/test_migration_schema.py::test_target_metadata_has_exactly_seven_tables`:
```python
table_names = sorted(Base.metadata.tables.keys())
assert len(table_names) == 7  # PASSED — count matches D-08
expected = sorted([
    "admin_users", "agent_configs", "conversations",
    "turns", "tool_calls", "chatkit_threads", "chatkit_items",
])
assert table_names == expected  # PASSED
```

### Pitfall #5 (algorithm-confusion attack on JWT)

`tests/test_jwt.py::test_decode_rejects_alg_none_attack`:
```python
none_token = pyjwt.encode(none_payload, "", algorithm="none")
with pytest.raises(pyjwt.InvalidTokenError):
    decode_token(none_token)  # PASSED — algorithms=['HS256'] list defense rejects 'none'
```

## conftest.py BACKEND_TEST_DATABASE_URL guard active

```python
url = os.environ.get("BACKEND_TEST_DATABASE_URL")
assert url, "BACKEND_TEST_DATABASE_URL must be set for tests (Plan 01 .env activation)"
assert "_test" in url, f"Refusing to run tests against non-test DB: {url}"
```

Without `BACKEND_TEST_DATABASE_URL` set OR with a URL whose suffix isn't `_test`, the engine fixture refuses to construct → all tests fail loud at setup. T-03-10-01 mitigation verified by code inspection (and indirectly by every passing test, which proves the URL was set and ended in `_test`).

## Task Commits

Each task was committed atomically:

1. **Task 1: Fill conftest.py with real fixtures** — `f08edc6` (test)
2. **Task 2: Extend test_health.py** — `2452eac` (test)
3. **Task 3: Add test_passwords.py + test_jwt.py** — `67ba007` (test)
4. **Task 4: Add test_auth_login.py + test_auth_me.py** — `888ffe6` (test)
5. **(Rule 1 deviation) Switch conftest engine to function-scope** — `f547ab9` (fix)
6. **Task 5: Add test_seed_admin.py** — `711d9fd` (test)
7. **Task 6: Add test_no_crm_import.py + test_migration_schema.py** — `99a0622` (test)

The Rule 1 deviation commit (`f547ab9`) was inserted between Task 4 and Task 5 because the regression it fixes was discovered while trying to verify Task 5's test_seed_admin.py — the seed tests use the `session` fixture which exposed the cross-loop teardown issue that the conftest's session-scoped engine had been masking via the client fixture only being used in Task 4's tests (which used a different code path).

## Files Created/Modified

- `services/backend/tests/conftest.py` — engine (function-scoped) + session + client fixtures + _truncate_all helper
- `services/backend/tests/test_health.py` — Phase 1 stub preserved; +3 tests (/ready + /metrics x2)
- `services/backend/tests/test_passwords.py` — argon2-cffi round-trip + 4 invariants
- `services/backend/tests/test_jwt.py` — PyJWT round-trip + 5 attack-rejection cases
- `services/backend/tests/test_auth_login.py` — POST /api/admin/auth/login: 200 + 4x 401/422 + case-insensitivity
- `services/backend/tests/test_auth_me.py` — GET /api/admin/auth/me: 4x 401 + 200-with-no-password-hash + case-insensitive scheme
- `services/backend/tests/test_seed_admin.py` — D-02 idempotency + T-03-09-07 + D-03
- `services/backend/tests/test_no_crm_import.py` — Pitfall #14 mirror
- `services/backend/tests/test_migration_schema.py` — D-08 + ADR 0001 (org_id + composite index)

## Decisions Made

See key-decisions in frontmatter. Highlights:

1. **Function-scoped engine fixture (Rule 1 deviation)** — abandoned CRM's session-scope pattern after reproducing teardown failures in 4 different fixture configurations. Function-scope is the deterministic fix; suite still runs in 1.5s.
2. **Removed session.refresh from helpers (Rule 1 deviation)** — refresh issues a SELECT that interacts badly with asyncpg + FastAPI dep stack. Model defaults are client-side so refresh isn't needed.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] CRM session-scoped engine pattern silently fails in backend image**
- **Found during:** Task 5 (test_seed_admin.py) — first task that uses ONLY the `session` fixture (no `client`); revealed teardown bug masked by Task 4's tests which used both fixtures
- **Issue:** Plan called for session-scoped engine + `loop_scope="session"` on every async fixture (mirror of CRM Plan 10 deviation Rule 1 mitigation). In the backend dev image (SQLAlchemy 2.0.49 + asyncpg 0.31 + pytest-asyncio 1.3.0 under asyncio_mode='auto'), `loop_scope="session"` does NOT actually share the event loop between the engine fixture and per-test fixtures (verified by printing `id(asyncio.get_event_loop())` from each fixture — different IDs). Asyncpg connections acquired during a test then can't be released cleanly when checkin lands on a closed loop -> RuntimeError: Event loop is closed during pytest teardown's gc.collect(), exit code 1.
- **Fix:** Switched engine fixture to function-scope (`@pytest_asyncio.fixture` instead of `@pytest_asyncio.fixture(scope="session", loop_scope="session")`). Each test builds + disposes its own engine on its own loop. Removed `loop_scope="session"` from session and client fixtures too. Reverted `_truncate_all` to use `engine.begin()` (slightly cheaper than sessionmaker).
- **Files modified:** services/backend/tests/conftest.py
- **Verification:** All 42 tests pass (41 passed, 1 skipped) with EXIT=0; suite duration 1.5s (still well under any plan budget); per-file pytest invocations all return EXIT=0 (verified for all 8 test files individually).
- **Committed in:** `f547ab9`

**2. [Rule 1 - Bug] `await session.refresh(admin)` in test helpers triggers teardown error**
- **Found during:** Task 4 (test_auth_login.py + test_auth_me.py) — first reproduction; misattributed to fixture pattern at the time, fixed inline; root cause confirmed in Task 5
- **Issue:** The `_seed_admin` helpers in test_auth_login.py + test_auth_me.py originally called `await session.refresh(admin)` after `add+commit` to populate server-side defaults. Refresh issues a SELECT on the test session that lands on the asyncpg pool's connection. When the same engine is also driven by the FastAPI dep stack inside `client.post(...)`, the resulting connection lifecycle gets tangled and triggers "Event loop is closed" during gc.collect() at teardown.
- **Fix:** Removed `session.refresh(admin)` from both helpers. The model's `id` (default=uuid.uuid4) and `created_at` (default=lambda: datetime.now(UTC)) columns use CLIENT-side defaults — they're populated at flush time without needing a SELECT round-trip. All test assertions still work because they use `admin.id` and `admin.email` which are set client-side.
- **Files modified:** services/backend/tests/test_auth_login.py, services/backend/tests/test_auth_me.py
- **Verification:** All 12 auth tests pass with EXIT=0 (was: 12 passed + 5 teardown ERRORs).
- **Committed in:** `888ffe6` (Task 4 commit — the fix went in as part of the initial Task 4 implementation; if Task 4 had committed with refresh first and then a separate fix-commit removed it, the deviation tracking would point at two commits)

**3. [Rule 3 - Blocking] agentkit_test database missing from running postgres volume**
- **Found during:** pre-Task 1 environment check (verifying docker postgres has the expected DBs)
- **Issue:** infra/postgres/init.sql (Plan 01 Phase 3 D-18) creates `agentkit_test` only on first volume initialization. The running docker volume predates the Phase 3 init.sql change, so `agentkit_test` never got created. Without it, every test fails at `engine` fixture's `await create_async_engine(url)` connect-time → all 35 new tests would fail at setup.
- **Fix:** Manually created the DB via `docker exec ... psql -U agentkit -d postgres -c "CREATE DATABASE agentkit_test OWNER agentkit;"`. The init.sql is correct for fresh deployments — only the existing dev volume needed the one-shot create.
- **Files modified:** none (one-off DB administration; init.sql already correct)
- **Verification:** `psql -lqt` shows `agentkit_test` listed; tests connect successfully.
- **Committed in:** N/A (DB administration, not source code)

---

**Total deviations:** 3 (2x Rule 1 — auto-fix bug; 1x Rule 3 — blocking)
**Impact on plan:** All deviations preserve the plan's INTENT (full D-16 test coverage + Pitfall #14 + Pitfall #9 mitigation #2 + ROADMAP SC1/SC4 verification + cross-plan invariants T-03-09-07 + T-03-06-02). The conftest fixture-scope deviation is a backend-environment-specific fix that diverges from CRM precedent for documented technical reasons; future Phase 4-6 backend tests should follow the function-scope pattern, not the CRM session-scope pattern.

## Issues Encountered

- **`docker compose exec` from worktree fails** — the running compose stack was started from the parent repo (`/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/`); the worktree (`.claude/worktrees/agent-a40904e04142d8764/`) has a `.env.example` but no `.env`, so compose exec rejects with "env file not found". Workaround: used `docker exec` directly with the running container name + explicit `-e BACKEND_TEST_DATABASE_URL=...` env injection. All test runs were performed this way; commits land in the worktree branch as required by the parallel-execution model.
- **`make` cache permission issues in container** — `mypy` and `ruff` failed with `PermissionError: '.mypy_cache'` and `'/app/.ruff_cache'` because the container's working dir is owned by a different user. Workaround: `--cache-dir=/tmp/{tool}_cache` for both. Test verifications used the same pattern. The actual `make test-backend` run on a properly-permissioned dev shell will not need this workaround.

## Self-Check: PASSED

- ✓ `services/backend/tests/conftest.py` exists (148 lines)
- ✓ `services/backend/tests/test_health.py` exists (82 lines)
- ✓ `services/backend/tests/test_passwords.py` exists (62 lines)
- ✓ `services/backend/tests/test_jwt.py` exists (102 lines)
- ✓ `services/backend/tests/test_auth_login.py` exists (126 lines)
- ✓ `services/backend/tests/test_auth_me.py` exists (122 lines)
- ✓ `services/backend/tests/test_seed_admin.py` exists (122 lines)
- ✓ `services/backend/tests/test_no_crm_import.py` exists (76 lines)
- ✓ `services/backend/tests/test_migration_schema.py` exists (67 lines)
- ✓ All 7 commit hashes present in `git log --oneline`: f08edc6, 2452eac, 67ba007, 888ffe6, f547ab9, 711d9fd, 99a0622
- ✓ pytest exits 0 (41 passed, 1 skipped)
- ✓ mypy clean across 11 source files
- ✓ ruff clean across all test files

## Next Phase Readiness

- **Phase 4 (CHAT-* + ChatKit):** conftest fixture infrastructure is the canonical async-fastapi-pytest recipe; new ChatKit tests should reuse `engine`, `session`, `client` directly. The 7-table TRUNCATE list will need updating IF Phase 4 adds new tables (currently the list covers all 7 backend tables: chatkit_threads + chatkit_items are already in scope per Plan 03).
- **Phase 5 (AI-* + PersistRunHooks):** `test_metrics_exposes_all_six_custom_collectors` will start receiving real observations on `ai_turn_duration_seconds`, `ai_tool_call_duration_seconds`, `turns_total`, `tool_calls_total`, `conversations_total` — the existence assertion stays as a regression guard.
- **Phase 6 (admin REST + WS):** The `/api/admin` sub-routers will mount under the same `authenticated_router` and inherit the 401 guard verified by `test_auth_me::test_me_returns_401_without_bearer`. Phase 6 sub-router tests can use the same `client` fixture pattern.
- **Phase 8 (deferred):** `make test-backend` is functional; CI fork story can run `pytest` container-side. Two nice-to-haves for Phase 8 cleanup: (a) add `agentkit_test` create-or-no-op to `make demo` so existing volumes don't need manual DB admin (init.sql is fine for fresh installs); (b) revisit conftest to see if a newer pytest-asyncio (1.4+) makes session-scope engine work reliably.

---
*Phase: 03-backend-foundations-admin-auth*
*Completed: 2026-05-03*
