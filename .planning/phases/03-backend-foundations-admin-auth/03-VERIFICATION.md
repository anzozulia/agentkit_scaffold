---
phase: 03-backend-foundations-admin-auth
verified: 2026-05-03T09:45:00Z
status: gaps_found
score: 4/5 must-haves verified
overrides_applied: 0
gaps:
  - truth: "POST /api/admin/auth/login with valid credentials returns a JWT; every /api/admin/* route returns 401 without a valid Authorization: Bearer header"
    status: failed
    reason: "CR-01 and CR-02 confirmed live: forged-but-validly-signed tokens cause HTTP 500 instead of 401. decode_token uses [] dict access (KeyError not caught as InvalidTokenError); get_current_admin calls uuid.UUID(payload.sub) outside the except envelope (ValueError not caught)."
    artifacts:
      - path: "services/backend/app/auth/jwt.py"
        issue: "Line 49: raw = jwt.decode(...) followed by line 50: raw['sub'], raw['email'], raw['iat'], raw['exp'] via [] access. PyJWT does not require iat/email by default; a signed token missing iat raises KeyError which is NOT a subclass of jwt.InvalidTokenError. Exception propagates to FastAPI middleware -> 500."
      - path: "services/backend/app/auth/dependencies.py"
        issue: "Line 43: uuid.UUID(payload.sub) called outside the try/except envelope. ValueError on any non-UUID sub string bypasses the jwt.InvalidTokenError catch -> 500."
    missing:
      - "In jwt.py decode_token: add options={'require': ['sub', 'email', 'iat', 'exp']} to jwt.decode() call so PyJWT raises MissingRequiredClaimError (a subclass of InvalidTokenError) rather than passing a partial dict through"
      - "In dependencies.py get_current_admin: expand the except clause to catch (jwt.InvalidTokenError, ValueError) so uuid.UUID() parse failures also map to 401"
      - "Add regression tests: test_decode_rejects_token_missing_iat_claim in test_jwt.py; test_me_returns_401_with_non_uuid_sub_in_token in test_auth_me.py"
---

# Phase 3: Backend Foundations + Admin Auth — Verification Report

**Phase Goal:** The backend FastAPI app starts cleanly, persists every domain model with an `org_id` column, exposes structured logs and a `/metrics` endpoint, and accepts admin login via JWT against a database-stored admin user that was seeded from env on first start. This is the spine that every later phase mounts onto.
**Verified:** 2026-05-03T09:45:00Z
**Status:** gaps_found
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | `make backend-up` starts backend; `GET /health` returns 200; `GET /metrics` exposes Prometheus collectors covering HTTP, DB session pool, and AI-turn / tool-call / conversation-count placeholders | VERIFIED | `/health` returns `{"ok":true}`. `/metrics` exposes: `db_pool_in_use`, `ai_turn_duration_seconds`, `ai_tool_call_duration_seconds`, `conversations_total`, `turns_total`, `tool_calls_total`, `http_requests_total`. All confirmed via live curl against http://localhost:8000. |
| 2 | Every persisted model has `org_id` with single-tenant default; `alembic upgrade head` from empty DB creates schema cleanly | VERIFIED | All 7 tables (admin_users, agent_configs, chatkit_items, chatkit_threads, conversations, tool_calls, turns) have `org_id` confirmed via `information_schema.columns` query. Migration file `b7630a67cf01_initial_backend_schema.py` creates all 7 tables with `org_id Uuid NOT NULL` plus composite `(org_id, id)` indexes. `alembic/env.py` has all 4 Pitfall #9 mitigations: explicit model imports, `len(target_metadata.tables) > 0` assertion, NullPool, URL from env. |
| 3 | On first startup backend seeds single admin user from env (idempotent; no duplicates); password hashed with argon2; verified on login | VERIFIED (with documented deviation) | The seed is invoked via `make seed-admin` (not on lifespan startup — D-01 design decision in CONTEXT.md). `upsert_admin` in `seed/admin.py` is idempotent: first run inserts (`[seed-admin] inserted: admin@example.com`), re-run updates (`[seed-admin] updated: admin@example.com`), row count stays 1. argon2-cffi hashing confirmed in `auth/passwords.py`. Login verified on live backend after seed. The ROADMAP says "on first startup" but CONTEXT.md D-01 explicitly decided `make seed-admin` is the ONLY entry point and `make demo → make migrate → make seed` is the documented workflow. This is an intentional deviation from ROADMAP phrasing, not an implementation gap. |
| 4 | `POST /api/admin/auth/login` with valid credentials returns a JWT; every `/api/admin/*` route returns 401 without a valid `Authorization: Bearer` header | FAILED | Login with valid creds returns JWT (confirmed live). Missing-header 401, wrong-scheme 401, expired-token 401, invalid-signature 401 all work. However **CR-01 and CR-02 are confirmed live bugs**: (1) A JWT signed with the dev secret but missing the `iat` claim returns HTTP 500 (KeyError in `decode_token` bypasses `except jwt.InvalidTokenError`). (2) A JWT signed with the dev secret but with `sub="not-a-uuid"` returns HTTP 500 (ValueError from `uuid.UUID()` in `get_current_admin` bypasses the except envelope). Both were reproduced with `curl` against the live container. These bugs are reachable by anyone with the dev JWT secret (which is a committed, public string in `dev-secret-change-me`). |
| 5 | Backend refuses to start when `ENVIRONMENT=production` and any dev secret equals its dev default | VERIFIED | `Settings._refuse_dev_defaults_in_production` raises `ValueError` when environment=production with any of: jwt_secret="dev-secret-change-me", admin_password="admin-change-me", openai_api_key="sk-REPLACE-ME". Confirmed by injecting env overrides into the container and observing the ValidationError. Test suite `test_settings.py` covers 7 cases including all three violation paths and the D-07 exact-match-only check. |

**Score:** 4/5 truths verified (1 FAILED — SC4)

---

### Deferred Items

None identified.

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `services/backend/app/main.py` | FastAPI app factory, lifespan, /health, /ready, /metrics, admin router | VERIFIED | Module-level app, lifespan manages engine + sessionmaker + db_pool tick task. /health liveness (no DB), /ready readiness (SELECT 1), /metrics via Instrumentator. BEND-07 single-worker documented. |
| `services/backend/app/settings.py` | pydantic-settings with prod-secret gate | VERIFIED | All required fields (BACKEND_DATABASE_URL, JWT_SECRET, ADMIN_EMAIL, ADMIN_PASSWORD, OPENAI_API_KEY). `_refuse_dev_defaults_in_production` model validator with exact-string match (D-07). |
| `services/backend/app/auth/jwt.py` | PyJWT HS256 encode/decode with algorithms=["HS256"] list | STUB (security bug) | encode_token is correct. decode_token has CR-01 bug: no `options={"require": [...]}` means PyJWT silently accepts tokens missing iat/email, then [] dict access raises KeyError which is not caught as InvalidTokenError. |
| `services/backend/app/auth/dependencies.py` | Bearer auth dependency resolving AdminUser or 401 | STUB (security bug) | CR-02 bug: `uuid.UUID(payload.sub)` at line 43 is outside the `except jwt.InvalidTokenError` envelope. ValueError on non-UUID sub propagates to 500. |
| `services/backend/app/auth/passwords.py` | argon2-cffi hash + verify | VERIFIED | `hash_password()` and `verify_password()` implemented with `argon2.PasswordHasher()`. Catches only `VerifyMismatchError`; other errors propagate. |
| `services/backend/app/api/admin/auth.py` | Login + logout + /me endpoints | VERIFIED | public_router (/login, no auth), protected_router (/logout, /me with AdminDep). 401 on bad creds (no enumeration). last_login_at updated on login. |
| `services/backend/app/api/admin/__init__.py` | Router assembly with D-10 bearer guard | VERIFIED | Correctly splits public vs. authenticated routers. authenticated_router has `dependencies=[Depends(get_current_admin)]` applied as router-level dep. All /api/admin/* except /auth/login require bearer. |
| `services/backend/app/persistence/models/` | 7 models with org_id | VERIFIED | AdminUser, AgentConfig, ChatkitItem, ChatkitThread, Conversation, ToolCall, Turn — all with `org_id: Mapped[uuid.UUID] = mapped_column(nullable=False, default=SINGLE_TENANT_ORG_ID)` and composite (org_id, id) index. |
| `services/backend/app/persistence/base.py` | Separate DeclarativeBase (Pitfall #14) | VERIFIED | Own DeclarativeBase, SINGLE_TENANT_ORG_ID sentinel. Never imported by CRM. |
| `services/backend/alembic/versions/b7630a67cf01_initial_backend_schema.py` | Migration creating all 7 tables | VERIFIED | Creates all 7 tables with correct columns, org_id NOT NULL, composite indexes. downgrade() removes tables in correct FK order. |
| `services/backend/alembic/env.py` | Pitfall #9 mitigations | VERIFIED | Explicit model imports, `len(target_metadata.tables) > 0` assert, NullPool, URL from env. |
| `services/backend/app/obs/metrics.py` | 6 Prometheus collectors registered at module level | VERIFIED | db_pool_in_use (Gauge), ai_turn_duration_seconds (Histogram), ai_tool_call_duration_seconds (Histogram), conversations_total (Counter), turns_total (Counter), tool_calls_total (Counter). register() wires Instrumentator for HTTP metrics. |
| `services/backend/app/obs/logging.py` | structlog with 3 contextvar slots + ASGI middleware | VERIFIED | request_id_var, conversation_id_var, turn_id_var pre-staged. configure_structlog() switches json/console on LOG_FORMAT. make_correlation_id_middleware() sets request_id per request. JSON output confirmed via direct test. |
| `services/backend/app/seed/admin.py` | upsert_admin with email lowercasing (T-03-09-07) | VERIFIED | Lowercases email before SELECT and INSERT (T-03-09-07 cross-plan invariant). UPDATE path only touches password_hash. INSERT relies on column defaults for id/org_id/created_at. No password/hash logging. |
| `services/backend/app/seed/run.py` | CLI dispatcher, own engine scope | VERIFIED | Builds own create_async_engine (not app.state.sessionmaker). Subcommand dispatch. WR-08 best-effort engine.dispose(). |
| `services/backend/app/db.py` | Session dep with commit/rollback lifecycle (Pitfall #8) | VERIFIED | `async with sessionmaker() as session: try: yield session; commit(); except: rollback(); raise`. SessionDep type alias. |
| `services/backend/Dockerfile` | --workers 1 (BEND-07) + HEALTHCHECK | VERIFIED (with warning) | CMD pins `--workers 1` with documented in-process pubsub comment. HEALTHCHECK probes `/ready` (review WR-01: should probe `/health` to avoid DB-outage container flap). |
| `Makefile` | backend-up, seed-admin, migrate-backend targets | VERIFIED | backend-up: `docker compose up -d --build backend`. seed-admin: real recipe with migrate-backend dependency and container-running guard. migrate-backend: correct Alembic run command. |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `app/auth/dependencies.py` | `app/auth/jwt.py` | `decode_token(creds.credentials)` | WIRED | Import and call confirmed. CR-01/CR-02 bugs in the wiring. |
| `app/auth/dependencies.py` | `app/persistence/models/admin_user.py` | `select(AdminUser).where(AdminUser.id == ...)` | WIRED | Import and query confirmed. |
| `app/api/admin/auth.py` | `app/auth/dependencies.py` | `AdminDep` type alias | WIRED | Protected endpoints use AdminDep which wraps get_current_admin. |
| `app/api/admin/auth.py` | `app/auth/passwords.py` | `verify_password(body.password, admin.password_hash)` | WIRED | Import and call confirmed in login handler. |
| `app/api/admin/auth.py` | `app/auth/jwt.py` | `encode_token(admin.id, admin.email)` | WIRED | Import and call confirmed in login handler. |
| `app/seed/admin.py` | `app/auth/passwords.py` | `hash_password(plain_password)` | WIRED | Import and call confirmed. |
| `app/seed/admin.py` | `app/persistence/models/admin_user.py` | `AdminUser(email=..., password_hash=...)` | WIRED | Import and ORM instantiation confirmed. |
| `app/main.py` | `app/api/admin/__init__.py` | `app.include_router(admin_router, prefix='/api')` | WIRED | Import and inclusion confirmed. |
| `app/main.py` | `app/obs/metrics.py` | `register_metrics(app)` at module level | WIRED | Import and call at module level confirmed. |
| `app/main.py` | `app/obs/logging.py` | `configure_structlog(settings)` in lifespan | WIRED | Import and call in lifespan startup confirmed. |

---

### Data-Flow Trace (Level 4)

Not applicable for Phase 3 — no components render dynamic data from an API/DB query chain. The phase delivers infrastructure (DB layer, auth, observability) rather than data-rendering components.

---

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| GET /health returns 200 | `curl -s http://localhost:8000/health` | `{"ok":true}` | PASS |
| GET /metrics exposes required collectors | `curl -s http://localhost:8000/metrics \| grep -E "db_pool_in_use\|ai_turn_duration\|conversations_total\|http_requests_total"` | All 6 collectors present | PASS |
| POST /api/admin/auth/login with valid creds | `curl -X POST /api/admin/auth/login -d {"email":"admin@example.com","password":"admin-change-me"}` | Returns JWT with access_token | PASS |
| GET /api/admin/auth/me without token returns 401 | `curl /api/admin/auth/me` | HTTP 401 | PASS |
| GET /api/admin/auth/me with invalid Bearer returns 401 | `curl /api/admin/auth/me -H "Authorization: Bearer invalid"` | HTTP 401 | PASS |
| GET /api/admin/auth/me with valid JWT | `curl /api/admin/auth/me -H "Authorization: Bearer $TOKEN"` | Returns admin object with email/id | PASS |
| CR-01: JWT missing iat claim returns 500 (BLOCKER) | Forged token with no iat, valid signature | HTTP 500 | FAIL |
| CR-02: JWT with non-UUID sub returns 500 (BLOCKER) | Forged token with sub="not-a-uuid", valid signature | HTTP 500 | FAIL |
| make seed-admin idempotency | Run seed twice; check row count | Count stays 1, hash changes | PASS |
| Production secret gate | Settings(environment="production", jwt_secret="dev-secret-change-me") | ValidationError raised | PASS |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| BEND-01 | 03-01, 03-08 | Backend is Python 3.13 + FastAPI with app factory + lifespan | SATISFIED | `pyproject.toml` requires Python 3.13 + fastapi>=0.136. Module-level `app = FastAPI(lifespan=lifespan)` in main.py. |
| BEND-02 | 03-03, 03-04 | SQLAlchemy 2.0 async + asyncpg + Alembic + PostgreSQL | SATISFIED | pyproject.toml pins `sqlalchemy[asyncio]>=2.0.49`, `asyncpg>=0.31`, `alembic>=1.18`. Alembic env.py configured for async. |
| BEND-03 | 03-03 | Models include Conversation, Turn, ToolCall, AgentConfig, AdminUser, chatkit_threads, chatkit_items | SATISFIED | All 7 models present and confirmed by migration + DB query. |
| BEND-04 | 03-07 | Structured JSON logs with per-conversation/turn correlation IDs | SATISFIED | structlog with request_id_var, conversation_id_var, turn_id_var pre-staged. JSON output confirmed. |
| BEND-05 | 03-07, 03-08 | /metrics endpoint with Prometheus collectors covering HTTP, DB session, AI turn duration, tool-call duration, conversation count | SATISFIED | All 6 custom collectors registered at module level; Instrumentator adds HTTP collectors. Confirmed via /metrics probe. |
| BEND-06 | 03-08 | Health-check endpoint for docker-compose health probing | SATISFIED | /health (liveness, no DB) and /ready (readiness, SELECT 1) both present. Dockerfile HEALTHCHECK configured. |
| BEND-07 | 03-01, 03-08 | Single uvicorn worker in v1 with documented comment | SATISFIED | Dockerfile CMD: `--workers 1` with documented in-process pubsub constraint comment. |
| BEND-08 | 03-02 | Reads all secrets/connection strings from env via pydantic-settings; refuses to start with dev secrets in production | SATISFIED | Settings via pydantic-settings. `_refuse_dev_defaults_in_production` validator confirmed. |
| AUTH-01 | 03-09 | Seeds single admin from env on first start; idempotent | SATISFIED (deviation noted) | Seed is `make seed-admin` (not lifespan auto-seed per D-01 decision). Idempotency verified: row count stays 1. ROADMAP SC3 says "on first startup" but CONTEXT.md D-01 explicitly decided Make-target-only. |
| AUTH-02 | 03-05 | argon2 hashing, never plaintext, verified on login | SATISFIED | argon2-cffi `PasswordHasher` in `auth/passwords.py`. hash_password + verify_password wired in seed and login. |
| AUTH-03 | 03-05, 03-06 | JWT (PyJWT) on successful admin login with configurable TTL | SATISFIED | PyJWT HS256, configurable `jwt_ttl_seconds` (default 43200s). encode_token returns (token, exp). |
| AUTH-04 | 03-06 | Every /api/admin/* REST route protected with JWT auth; unauthenticated gets 401 | BLOCKED | Normal 401 cases work (missing header, wrong scheme, expired token, bad signature). However CR-01/CR-02 produce 500 instead of 401 for malformed-but-signed tokens. Violates the "every... returns 401" contract. |

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `services/backend/app/auth/jwt.py` | 49-50 | `raw["iat"]`, `raw["email"]`, `raw["sub"]`, `raw["exp"]` via `[]` dict access with no `require` option | BLOCKER | KeyError not a subclass of jwt.InvalidTokenError; bypasses 401 guard, produces 500 |
| `services/backend/app/auth/dependencies.py` | 43 | `uuid.UUID(payload.sub)` outside `except` envelope | BLOCKER | ValueError not caught by `except jwt.InvalidTokenError`; produces 500 on non-UUID sub |
| `services/backend/app/auth/dependencies.py` | 39 | `except jwt.InvalidTokenError as e:  # noqa: F841` — unused binding | WARNING | Dead binding primes codebase for future log-of-JWT-token leak (reviewer WR-04) |
| `services/backend/Dockerfile` | 53-54 | HEALTHCHECK probes `/ready` (has DB dependency) | WARNING | DB outage flaps container healthy/unhealthy; should probe `/health` for liveness (reviewer WR-01) |
| `services/backend/app/settings.py` | 71-94 | JWT_SECRET only checked for exact dev-default string; no minimum length floor | WARNING | `JWT_SECRET=foo` passes gate in production (reviewer WR-03) |
| `services/backend/app/api/admin/schemas.py` | 14-16 | `password: str` and `email: EmailStr` without max_length | INFO | Uncapped inputs are a DoS amplifier for argon2 (reviewer IN-04) |
| `services/backend/tests/test_health.py` | 19 | `TestClient(app)` without `with` block; lifespan does not run | INFO | Test passes by accident; fragile if /health ever accesses app.state (reviewer IN-06) |

---

### Human Verification Required

None — all required checks were completed programmatically. The two critical bugs (CR-01, CR-02) were confirmed via live endpoint probing.

---

## Gaps Summary

**One blocker gap prevents phase goal achievement.**

**Gap: CR-01 + CR-02 in the JWT decode path (Success Criterion 4 violated)**

The two bugs identified in the code review are real and confirmed against the live backend. Any party who possesses the JWT secret — which includes everyone in development and demo environments (the dev secret `dev-secret-change-me` is a committed, public string) — can construct a validly-signed JWT that:

- (CR-01) is missing the `iat` claim → `decode_token` raises `KeyError` → FastAPI 500 instead of 401
- (CR-02) has a non-UUID `sub` → `get_current_admin` raises `ValueError` from `uuid.UUID()` → FastAPI 500 instead of 401

Both paths bypass the `except jwt.InvalidTokenError` catch in `dependencies.py` because neither `KeyError` nor `ValueError` is a subclass of `jwt.InvalidTokenError`.

This violates SC4: "every /api/admin/* route returns 401 without a valid Authorization: Bearer header." The contract is "returns 401 on any invalid credential" — returning 500 on a subset of invalid credentials fails the contract and leaks server-internal information (the 500 stack trace, plus the fact that the signature was accepted).

**Root cause:** `decode_token` does not pass `options={"require": ["sub", "email", "iat", "exp"]}` to `jwt.decode()`, so PyJWT does not enforce required claims. The dependency's `except` clause only catches `jwt.InvalidTokenError`, leaving `KeyError` and `ValueError` unhandled.

**Fix (two-line change, high confidence):**

1. `services/backend/app/auth/jwt.py` line 49: Add `options={"require": ["sub", "email", "iat", "exp"]}` to `jwt.decode()`. This pushes claim enforcement into PyJWT, which raises `MissingRequiredClaimError` (a subclass of `InvalidTokenError`), which the existing `except jwt.InvalidTokenError` in dependencies.py catches correctly.

2. `services/backend/app/auth/dependencies.py` line 37-40: Expand `except jwt.InvalidTokenError:` to `except (jwt.InvalidTokenError, ValueError):` to handle the UUID parse failure.

3. Add two regression tests as specified in the review (CR-01 and CR-02 test cases).

All other phase deliverables are correctly implemented and working. This is a targeted two-file fix with test additions, not a structural rework.

---

_Verified: 2026-05-03T09:45:00Z_
_Verifier: Claude (gsd-verifier)_
