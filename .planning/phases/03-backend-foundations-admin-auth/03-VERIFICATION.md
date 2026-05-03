---
phase: 03-backend-foundations-admin-auth
verified: 2026-05-03T14:00:00Z
status: verified
score: 5/5 must-haves verified
overrides_applied: 0
re_verification:
  previous_status: gaps_found
  previous_score: 4/5
  previous_verified: 2026-05-03T09:45:00Z
  closed_by_commits:
    - "6fd30be — fix(03-11): close CR-01 + CR-02 — JWT decode 401 path leaked 500"
    - "8c15e77 — test(03-11): add CR-01 + CR-02 regression tests"
    - "0a34308 — docs(03-11): complete gap-closure plan — JWT 401 path hardened"
  gaps_closed:
    - "POST /api/admin/auth/login with valid credentials returns a JWT; every /api/admin/* route returns 401 without a valid Authorization: Bearer header (SC4)"
  gaps_remaining: []
  regressions: []
gaps: []
---

# Phase 3: Backend Foundations + Admin Auth — Verification Report (Re-verification)

**Phase Goal:** The backend FastAPI app starts cleanly, persists every domain model with an `org_id` column, exposes structured logs and a `/metrics` endpoint, and accepts admin login via JWT against a database-stored admin user that was seeded from env on first start. This is the spine that every later phase mounts onto.

**Verified:** 2026-05-03T14:00:00Z (re-verification after gap closure)
**Status:** verified
**Re-verification:** Yes — after gap closure plan 03-11 (commits `6fd30be`, `8c15e77`, `0a34308`)

---

## Re-verification Summary

The prior verification (03-VERIFICATION.md, status `gaps_found`, score 4/5) flagged a single BLOCKER on **SC4 / AUTH-04**: two correctness defects in the JWT decode path (CR-01 missing-claim KeyError; CR-02 non-UUID-sub ValueError) caused forged-but-validly-signed tokens to leak HTTP 500 instead of 401. Gap-closure plan 03-11 shipped 3 commits closing both bugs:

- **CR-01 fix:** `services/backend/app/auth/jwt.py:52-57` now passes `options={"require": ["sub", "email", "iat", "exp"]}` to `jwt.decode()` — PyJWT raises `MissingRequiredClaimError` (subclass of `InvalidTokenError`) BEFORE the dict access on the next line. Caught by the existing `except jwt.InvalidTokenError` envelope; returns 401.
- **CR-02 fix:** `services/backend/app/auth/dependencies.py:37-44` now hoists `admin_uuid = uuid.UUID(payload.sub)` INSIDE the try block; the except clause is broadened to `except (jwt.InvalidTokenError, ValueError):`. A non-UUID `sub` claim now produces 401 instead of 500.
- **WR-04 incidental fix:** the unused `as e` binding + `noqa: F841` silencer is dropped in the same edit (no future-leak priming for `logger.debug(f"...{e}")` regressions).

Re-verification confirms:
- Both BLOCKER attack paths return HTTP 401 against the live container (not 500). Verified via curl reproduction with both forged tokens.
- 2 new regression tests pass: `test_decode_rejects_token_missing_iat_claim` (sync, test_jwt.py), `test_me_returns_401_with_non_uuid_sub_in_token` (async, test_auth_me.py).
- Full backend pytest still green: **43 passed, 1 skipped** — no test regressions.
- The other 4 truths (SC1, SC2, SC3, SC5) are unaffected by the gap-closure patch and re-verify cleanly via spot-checks.

**Score moved 4/5 → 5/5. Status moved gaps_found → verified.**

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | `make backend-up` starts backend; `GET /health` returns 200; `GET /metrics` exposes Prometheus collectors covering HTTP, DB session pool, and AI-turn / tool-call / conversation-count placeholders | VERIFIED (unchanged) | Re-confirmed: container is up & healthy. `curl http://localhost:8000/health` → `{"ok":true}`. `curl http://localhost:8000/metrics` exposes `db_pool_in_use`, `conversations_total`, `turns_total`, `tool_calls_total`, `ai_turn_duration_seconds`, `ai_tool_call_duration_seconds`, plus the Instrumentator-emitted `http_requests_total{handler=...}` series for /health, /ready, /api/admin/auth/me (4xx + 2xx), /api/admin/auth/login. |
| 2 | Every persisted model has `org_id` with single-tenant default; `alembic upgrade head` from empty DB creates schema cleanly | VERIFIED (unchanged) | Re-confirmed via live DB query: 7 tables with `org_id` (admin_users, agent_configs, chatkit_items, chatkit_threads, conversations, tool_calls, turns). 7 model files in `services/backend/app/persistence/models/` all reference `org_id`. Migration `b7630a67cf01_initial_backend_schema.py` and the 4 Pitfall #9 mitigations in `alembic/env.py` are unchanged by gap closure. |
| 3 | On first startup backend seeds single admin user from env (idempotent; no duplicates); password hashed with argon2; verified on login | VERIFIED (unchanged, with documented deviation) | Seed entry point is `make seed-admin` per CONTEXT.md D-01 (intentional deviation from "on first startup" wording). `upsert_admin` lowercases email (T-03-09-07), uses `hash_password` (argon2-cffi), is idempotent (re-run row count stays 1). The login path consumes the same hash via `verify_password`. Unaffected by gap closure. |
| 4 | `POST /api/admin/auth/login` with valid credentials returns a JWT; every `/api/admin/*` route returns 401 without a valid `Authorization: Bearer` header | **VERIFIED (was FAILED)** | **Gap closed.** Live curl reproduction confirms both BLOCKER attack paths now return 401: (a) forged token missing `iat` claim → HTTP 401 (was 500); (b) forged token with `sub="not-a-uuid"` → HTTP 401 (was 500). Existing 401 paths (no-bearer, garbage-bearer, expired) and 200 happy path (login → bearer → /me) all unchanged. Source-grep confirms `options={"require": [...]}` landed in jwt.py line 56 and `except (jwt.InvalidTokenError, ValueError)` landed in dependencies.py line 40. |
| 5 | Backend refuses to start when `ENVIRONMENT=production` and any dev secret equals its dev default | VERIFIED (unchanged) | Re-confirmed: `_refuse_dev_defaults_in_production` model validator still present at settings.py line 71. The 3 dev-default match strings (`dev-secret-change-me`, `admin-change-me`, `sk-REPLACE-ME`) still wired. Test suite `test_settings.py` passes (covered by full suite re-run). Unaffected by gap closure. |

**Score:** 5/5 truths verified — phase goal achieved.

---

### Deferred Items

None.

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `services/backend/app/main.py` | FastAPI app factory, lifespan, /health, /ready, /metrics, admin router | VERIFIED (unchanged) | Module-level app, lifespan manages engine + sessionmaker + db_pool tick task. /health liveness (no DB), /ready readiness (SELECT 1), /metrics via Instrumentator. |
| `services/backend/app/settings.py` | pydantic-settings with prod-secret gate | VERIFIED (unchanged) | All required fields + `_refuse_dev_defaults_in_production` model validator with exact-string match (D-07). |
| `services/backend/app/auth/jwt.py` | PyJWT HS256 encode/decode with algorithms=["HS256"] list AND required-claims enforcement | **VERIFIED (was STUB)** | `decode_token` now passes `options={"require": ["sub", "email", "iat", "exp"]}` (line 56) — PyJWT raises `MissingRequiredClaimError` (subclass of `InvalidTokenError`) before any dict access. `algorithms=["HS256"]` list-form algorithm-confusion defense unchanged. encode_token unchanged (drive-by docstring rewrap to fit 100-char ruff cap). |
| `services/backend/app/auth/dependencies.py` | Bearer auth dependency resolving AdminUser or 401, including for forged-but-validly-signed tokens | **VERIFIED (was STUB)** | `get_current_admin` now hoists `admin_uuid = uuid.UUID(payload.sub)` into the try block (line 39) and broadens the except to `except (jwt.InvalidTokenError, ValueError):` (line 40). The select query uses the pre-validated `admin_uuid` local (line 44). WR-04 closed: `as e` binding + `noqa: F841` are gone. |
| `services/backend/app/auth/passwords.py` | argon2-cffi hash + verify | VERIFIED (unchanged) | `hash_password()` and `verify_password()` implemented with `argon2.PasswordHasher()`. Catches only `VerifyMismatchError`. |
| `services/backend/app/api/admin/auth.py` | Login + logout + /me endpoints | VERIFIED (unchanged) | public_router (/login), protected_router (/logout, /me with AdminDep). 401 on bad creds (no enumeration). |
| `services/backend/app/api/admin/__init__.py` | Router assembly with D-10 bearer guard | VERIFIED (unchanged) | authenticated_router has `dependencies=[Depends(get_current_admin)]` at router level. All /api/admin/* except /auth/login require bearer. |
| `services/backend/app/persistence/models/` | 7 models with org_id | VERIFIED (unchanged) | 7 model files (admin_user, agent_config, chatkit_item, chatkit_thread, conversation, tool_call, turn) all with `org_id` column + composite (org_id, id) index. |
| `services/backend/alembic/versions/b7630a67cf01_initial_backend_schema.py` | Migration creating all 7 tables | VERIFIED (unchanged) | All 7 tables, org_id NOT NULL, composite indexes, downgrade in correct FK order. |
| `services/backend/alembic/env.py` | Pitfall #9 mitigations | VERIFIED (unchanged) | Explicit imports, `len(target_metadata.tables) > 0` assert, NullPool, URL from env. |
| `services/backend/app/obs/metrics.py` | 6 Prometheus collectors registered at module level | VERIFIED (unchanged) | All 6 custom collectors + Instrumentator HTTP collectors verified live. |
| `services/backend/app/obs/logging.py` | structlog with 3 contextvar slots + ASGI middleware | VERIFIED (unchanged) | request_id_var, conversation_id_var, turn_id_var pre-staged. configure_structlog() switches json/console on LOG_FORMAT. |
| `services/backend/app/seed/admin.py` | upsert_admin with email lowercasing (T-03-09-07) | VERIFIED (unchanged) | Lowercases email before SELECT/INSERT. UPDATE path only touches password_hash. No password/hash logging. |
| `services/backend/app/seed/run.py` | CLI dispatcher, own engine scope | VERIFIED (unchanged) | Own create_async_engine, subcommand dispatch, best-effort dispose. |
| `services/backend/app/db.py` | Session dep with commit/rollback lifecycle (Pitfall #8) | VERIFIED (unchanged) | `async with sessionmaker() as session: try: yield; commit; except: rollback; raise`. |
| `services/backend/Dockerfile` | --workers 1 (BEND-07) + HEALTHCHECK | VERIFIED with INFO (unchanged) | CMD pins `--workers 1` with documented in-process pubsub comment. HEALTHCHECK probes `/ready` — see Anti-Patterns table. |
| `Makefile` | backend-up, seed-admin, migrate-backend targets | VERIFIED (unchanged) | All 3 targets present and correctly wired. |
| `services/backend/tests/test_jwt.py` | JWT round-trip + reject-attack tests | **VERIFIED (extended)** | 7 sync tests (was 6). New: `test_decode_rejects_token_missing_iat_claim` forges a missing-iat token with the live secret and asserts `pyjwt.InvalidTokenError`. Pre-existing tests unchanged. |
| `services/backend/tests/test_auth_me.py` | /me endpoint contract tests | **VERIFIED (extended)** | 7 async tests (was 6, all `@pytest.mark.asyncio`). New: `test_me_returns_401_with_non_uuid_sub_in_token` forges a non-UUID-sub token with the live secret, hits /api/admin/auth/me, asserts status 401. Pre-existing tests unchanged. |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `app/auth/dependencies.py` | `app/auth/jwt.py` | `decode_token(creds.credentials)` | **WIRED (CR-01/CR-02 closed)** | Import + call confirmed. The CR-01/CR-02 bugs in the wiring are CLOSED: missing-claim raises `MissingRequiredClaimError` (caught) and non-UUID sub raises `ValueError` (now caught by tuple catch). |
| `app/auth/dependencies.py` | `app/persistence/models/admin_user.py` | `select(AdminUser).where(AdminUser.id == admin_uuid)` | WIRED | The select now uses the pre-validated `admin_uuid` local (hoisted into try block) — proves the CR-02 fix landed at the actual select callsite. |
| `app/api/admin/auth.py` | `app/auth/dependencies.py` | `AdminDep` type alias | WIRED (unchanged) | Protected endpoints use AdminDep wrapping get_current_admin. |
| `app/api/admin/auth.py` | `app/auth/passwords.py` | `verify_password(body.password, admin.password_hash)` | WIRED (unchanged) | Login handler. |
| `app/api/admin/auth.py` | `app/auth/jwt.py` | `encode_token(admin.id, admin.email)` | WIRED (unchanged) | Login handler. |
| `app/seed/admin.py` | `app/auth/passwords.py` | `hash_password(plain_password)` | WIRED (unchanged) | Seed path. |
| `app/seed/admin.py` | `app/persistence/models/admin_user.py` | `AdminUser(email=..., password_hash=...)` | WIRED (unchanged) | Seed path. |
| `app/main.py` | `app/api/admin/__init__.py` | `app.include_router(admin_router, prefix='/api')` | WIRED (unchanged) | Module-level. |
| `app/main.py` | `app/obs/metrics.py` | `register_metrics(app)` | WIRED (unchanged) | Module-level. |
| `app/main.py` | `app/obs/logging.py` | `configure_structlog(settings)` | WIRED (unchanged) | Lifespan. |

---

### Data-Flow Trace (Level 4)

Not applicable for Phase 3 — no components render dynamic data from an API/DB query chain. The phase delivers infrastructure (DB layer, auth, observability) rather than data-rendering components. Unchanged by re-verification.

---

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| GET /health returns 200 | `curl -s http://localhost:8000/health` | `{"ok":true}` | PASS |
| GET /metrics exposes required collectors | `curl -s http://localhost:8000/metrics \| grep -E "db_pool_in_use\|conversations_total\|http_requests_total\|turns_total\|tool_calls_total"` | All collectors present (db_pool_in_use, conversations_total, turns_total, tool_calls_total, http_requests_total{handler=...}) | PASS |
| Backend container up & healthy | `docker compose ps backend` | `Up About an hour (healthy)` | PASS |
| **CR-01: forged token missing iat claim → 401** | Forge token via `pyjwt.encode({"sub": uuid, "email": "x", "exp": now+3600}, JWT_SECRET, "HS256")`, GET /api/admin/auth/me with Bearer; observe HTTP code | HTTP **401** | **PASS (was FAIL)** |
| **CR-02: forged token with sub="not-a-uuid" → 401** | Forge token via `pyjwt.encode({"sub": "not-a-uuid", "email": "x", "iat": now, "exp": now+3600}, JWT_SECRET, "HS256")`, GET /api/admin/auth/me with Bearer; observe HTTP code | HTTP **401** | **PASS (was FAIL)** |
| Regression: no-bearer → 401 | `curl /api/admin/auth/me` (no Authorization) | HTTP 401 | PASS (unchanged) |
| Regression: garbage-bearer → 401 | `curl /api/admin/auth/me -H "Authorization: Bearer not.a.valid.jwt"` | HTTP 401 | PASS (unchanged) |
| Regression: happy-path login → /me → 200 | login (admin@example.com / admin-change-me) → JWT → GET /me with Bearer | HTTP 200 + AdminMeResponse body | PASS (unchanged) |
| Regression test 1: `test_decode_rejects_token_missing_iat_claim` | `docker compose exec backend uv run pytest tests/test_jwt.py::test_decode_rejects_token_missing_iat_claim -q` | exit 0 | PASS |
| Regression test 2: `test_me_returns_401_with_non_uuid_sub_in_token` | `docker compose exec backend uv run pytest tests/test_auth_me.py::test_me_returns_401_with_non_uuid_sub_in_token -q` | exit 0 | PASS |
| Full backend test suite | `docker compose exec backend uv run pytest -q` | **43 passed, 1 skipped** (1 pre-existing skip; was 41 passed before plan 11 added the 2 regression tests) | PASS |
| make seed-admin idempotency | (unchanged from prior verification) Run seed twice; check row count | Count stays 1, hash changes | PASS (unchanged) |
| Production secret gate | (unchanged from prior verification) Settings(environment="production", jwt_secret="dev-secret-change-me") | ValidationError raised | PASS (unchanged) |

All BLOCKER spot-checks now PASS. No regression in the previously-passing checks.

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| BEND-01 | 03-01, 03-08 | Backend is Python 3.13 + FastAPI with app factory + lifespan | SATISFIED | `pyproject.toml` requires Python 3.13 + fastapi>=0.136. Module-level `app = FastAPI(lifespan=lifespan)`. |
| BEND-02 | 03-03, 03-04 | SQLAlchemy 2.0 async + asyncpg + Alembic + PostgreSQL | SATISFIED | pyproject.toml pins required versions. Alembic env.py configured for async. |
| BEND-03 | 03-03 | Models include Conversation, Turn, ToolCall, AgentConfig, AdminUser, chatkit_threads, chatkit_items | SATISFIED | All 7 models present and confirmed by migration + DB query. |
| BEND-04 | 03-07 | Structured JSON logs with per-conversation/turn correlation IDs | SATISFIED | structlog with request_id_var, conversation_id_var, turn_id_var pre-staged. |
| BEND-05 | 03-07, 03-08 | /metrics endpoint with Prometheus collectors covering HTTP, DB session, AI turn duration, tool-call duration, conversation count | SATISFIED | All 6 custom collectors registered + Instrumentator HTTP collectors. |
| BEND-06 | 03-08 | Health-check endpoint for docker-compose health probing | SATISFIED | /health (liveness) and /ready (readiness) both present. Dockerfile HEALTHCHECK configured. |
| BEND-07 | 03-01, 03-08 | Single uvicorn worker in v1 with documented comment | SATISFIED | Dockerfile CMD: `--workers 1` with documented in-process pubsub constraint comment. |
| BEND-08 | 03-02 | Reads all secrets/connection strings from env via pydantic-settings; refuses to start with dev secrets in production | SATISFIED | Settings via pydantic-settings. `_refuse_dev_defaults_in_production` validator confirmed. |
| AUTH-01 | 03-09 | Seeds single admin from env on first start; idempotent | SATISFIED (deviation noted) | `make seed-admin` (D-01 design decision). Idempotency verified. |
| AUTH-02 | 03-05 | argon2 hashing, never plaintext, verified on login | SATISFIED | argon2-cffi `PasswordHasher` in `auth/passwords.py`. hash_password + verify_password wired in seed and login. |
| AUTH-03 | 03-05, 03-06 | JWT (PyJWT) on successful admin login with configurable TTL | SATISFIED | PyJWT HS256, configurable `jwt_ttl_seconds` (default 43200s). |
| AUTH-04 | 03-06, **03-11 (gap closure)** | Every /api/admin/* REST route protected with JWT auth; unauthenticated gets 401 | **SATISFIED (was BLOCKED)** | All four normal 401 cases (no header, wrong scheme, expired token, bad signature) PASS. CR-01 (missing-claim → 401) and CR-02 (non-UUID-sub → 401) both PASS post-fix — verified live and via regression tests. |

All 12 phase requirement IDs (BEND-01..BEND-08 + AUTH-01..AUTH-04) accounted for and SATISFIED. Plan 03-11 reclaims AUTH-04 in its frontmatter `requirements: [AUTH-04]`.

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `services/backend/Dockerfile` | 53-54 | HEALTHCHECK probes `/ready` (has DB dependency) | WARNING (out of scope; carried forward) | DB outage flaps container healthy/unhealthy; should probe `/health` for liveness (was WR-01 in 03-REVIEW.md). Explicitly out of scope for plan 03-11. |
| `services/backend/app/settings.py` | 71-94 | JWT_SECRET only checked for exact dev-default string; no minimum length floor | WARNING (out of scope; carried forward) | `JWT_SECRET=foo` passes gate in production (was WR-03 in 03-REVIEW.md). Explicitly out of scope for plan 03-11. |
| `services/backend/app/api/admin/schemas.py` | 14-16 | `password: str` and `email: EmailStr` without max_length | INFO (out of scope; carried forward) | Uncapped inputs are a DoS amplifier for argon2 (was IN-04 in 03-REVIEW.md). Explicitly out of scope for plan 03-11. |
| `services/backend/tests/test_health.py` | 19 | `TestClient(app)` without `with` block; lifespan does not run | INFO (out of scope; carried forward) | Test passes by accident; fragile if /health ever accesses app.state (was IN-06 in 03-REVIEW.md). Explicitly out of scope for plan 03-11. |
| `services/backend/app/auth/jwt.py` | 52-57 | (NEW) PyJWT auto-validates `iat ≤ now` when `iat` is required; no `leeway=` configured | INFO (forward signal; from latest 03-REVIEW.md IN-01) | Side effect of the CR-01 fix: cross-host clock skew on `iat` near-future tokens now 401s symmetric with `exp`. In v1 single-host topology this is fine. When WR-02 (leeway) is addressed in future polish, both surfaces should be covered by the same `leeway=60` argument. |
| `services/backend/app/auth/jwt.py` | 28-33, 58 | (NEW) `JwtPayload.email`/`iat`/`exp` annotations not enforced at runtime; no consumer reads them in production code | INFO (forward signal; from latest 03-REVIEW.md IN-02) | `@dataclass(frozen=True)` does not validate types; if Phase 6 ever consumes `payload.email` (e.g. log line), a malicious-but-validly-signed token with structured-injection payload could leak through. Pre-existing shape, slightly tightened by CR-01 (presence enforced). |

**Removed (closed by plan 03-11):**
- ~~CR-01: jwt.py [] dict access without `require` option~~ — closed by `options={"require": [...]}` (commit 6fd30be).
- ~~CR-02: dependencies.py uuid.UUID outside try envelope~~ — closed by hoisting + tuple catch (commit 6fd30be).
- ~~WR-04: dependencies.py unused `as e` + noqa: F841~~ — closed in same edit as CR-02 (commit 6fd30be).

The 4 carried-forward items (Dockerfile HEALTHCHECK, JWT_SECRET length, schemas max_length, TestClient with-block) are explicitly out-of-scope per the gap-closure plan's `<gap-closure-specifics>` block. The 2 new INFO items are forward signals from the latest 03-REVIEW.md — they are *latent* concerns surfaced by deeper analysis of the patched contract, NOT regressions introduced by the patch.

---

### Human Verification Required

None — all required checks were completed programmatically. Both BLOCKER attack paths (CR-01, CR-02) verified live via curl reproduction with status code assertions; both regression tests pass; full pytest suite green.

---

## Gaps Summary

**No gaps. Phase goal achieved.**

The single BLOCKER from the prior verification (SC4 / AUTH-04 — JWT decode path leaked HTTP 500 for forged-but-validly-signed tokens via CR-01 missing-claim KeyError and CR-02 non-UUID-sub ValueError) is **CLOSED**. The fix is a coordinated two-line source change plus two regression tests:

1. `app/auth/jwt.py` — `decode_token` now passes `options={"require": ["sub", "email", "iat", "exp"]}` to `jwt.decode()`. PyJWT raises `MissingRequiredClaimError` (subclass of `InvalidTokenError`) BEFORE the dict access. Caught by the existing dependency envelope; returns 401.
2. `app/auth/dependencies.py` — `get_current_admin` now hoists `admin_uuid = uuid.UUID(payload.sub)` INSIDE the try block; the except clause is broadened to `except (jwt.InvalidTokenError, ValueError):`. The select query uses the pre-validated local. WR-04 (`as e` binding + `noqa: F841`) is dropped in the same edit.
3. Two regression tests pin the fix in place: one sync test in `test_jwt.py` asserts `decode_token(missing-iat-token)` raises `pyjwt.InvalidTokenError`; one async test in `test_auth_me.py` asserts `GET /api/admin/auth/me` with a non-UUID-sub token returns 401.

Live curl reproduction against the running container confirms both attack paths now return 401 (was 500 before the fix). The 3 regression-sweep cases (no-bearer, garbage-bearer, happy-path /me) and the full pytest suite (43 passed, 1 skipped) are unaffected. The 4 SC1 / SC2 / SC3 / SC5 truths and their underlying artifacts are unchanged by gap closure and re-verify cleanly.

**Out-of-scope review findings remain open** for future targeted plans (WARNING / INFO severity, not BLOCKERs):
- WR-01: Dockerfile HEALTHCHECK probes `/ready` (DB-dependent) instead of `/health` (liveness-only)
- WR-02: no `leeway=` kwarg on `jwt.decode` for cross-host clock skew (now slightly more impactful given `iat` enforcement)
- WR-03: no minimum-length floor on `JWT_SECRET`
- IN-04: `LoginRequest.password` / `email` lack `max_length` (argon2 DoS amplifier)
- IN-06: `test_health.py` uses bare `TestClient(app)` without lifespan `with` block
- IN-01 (new, latent): PyJWT auto-validation of `iat ≤ now` interacts with the missing leeway gap above
- IN-02 (new, latent): `JwtPayload` dataclass type annotations not enforced at runtime (pre-existing; primes future Phase 6 log/SQL injection regression if `payload.email` ever consumed)

These should be addressed individually in future polish plans. They do not block Phase 3 closure or Phase 4 hand-off.

---

_Verified: 2026-05-03T14:00:00Z_
_Verifier: Claude (gsd-verifier)_
_Re-verification scope: SC4 / AUTH-04 gap closure (commits 6fd30be, 8c15e77, 0a34308) + regression sanity check on SC1, SC2, SC3, SC5_

## VERIFICATION PASSED
