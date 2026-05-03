---
phase: 03-backend-foundations-admin-auth
reviewed: 2026-05-03T00:00:00Z
depth: deep
files_reviewed: 44
files_reviewed_list:
  - services/backend/Dockerfile
  - services/backend/pyproject.toml
  - services/backend/alembic.ini
  - services/backend/alembic/env.py
  - services/backend/alembic/script.py.mako
  - services/backend/alembic/versions/b7630a67cf01_initial_backend_schema.py
  - services/backend/app/main.py
  - services/backend/app/settings.py
  - services/backend/app/db.py
  - services/backend/app/api/__init__.py
  - services/backend/app/api/admin/__init__.py
  - services/backend/app/api/admin/auth.py
  - services/backend/app/api/admin/schemas.py
  - services/backend/app/api/deps.py
  - services/backend/app/auth/__init__.py
  - services/backend/app/auth/dependencies.py
  - services/backend/app/auth/jwt.py
  - services/backend/app/auth/passwords.py
  - services/backend/app/obs/__init__.py
  - services/backend/app/obs/logging.py
  - services/backend/app/obs/metrics.py
  - services/backend/app/persistence/__init__.py
  - services/backend/app/persistence/base.py
  - services/backend/app/persistence/models/__init__.py
  - services/backend/app/persistence/models/admin_user.py
  - services/backend/app/persistence/models/agent_config.py
  - services/backend/app/persistence/models/chatkit_item.py
  - services/backend/app/persistence/models/chatkit_thread.py
  - services/backend/app/persistence/models/conversation.py
  - services/backend/app/persistence/models/tool_call.py
  - services/backend/app/persistence/models/turn.py
  - services/backend/app/seed/__init__.py
  - services/backend/app/seed/admin.py
  - services/backend/app/seed/run.py
  - services/backend/tests/conftest.py
  - services/backend/tests/test_auth_login.py
  - services/backend/tests/test_auth_me.py
  - services/backend/tests/test_health.py
  - services/backend/tests/test_jwt.py
  - services/backend/tests/test_migration_schema.py
  - services/backend/tests/test_no_crm_import.py
  - services/backend/tests/test_passwords.py
  - services/backend/tests/test_seed_admin.py
  - services/backend/tests/test_settings.py
  - infra/postgres/init.sql
  - Makefile
findings:
  critical: 2
  warning: 5
  info: 6
  total: 13
status: issues_found
---

# Phase 3: Code Review Report

**Reviewed:** 2026-05-03
**Depth:** deep
**Files Reviewed:** 44 (1 omitted from `files_reviewed_list` count to match: 44 distinct paths above)
**Status:** issues_found

## Summary

Phase 3 ships a well-structured backend foundation: SQLAlchemy 2.0 async models with `org_id` discipline (ADR 0001), a single-tenant Alembic baseline that mirrors the CRM precedent, argon2-cffi password hashing, PyJWT HS256 with an `algorithms=["HS256"]` algorithm-confusion defense, and a clean public-vs-protected router split. The architectural seams hold: the backend `Base` is its own DeclarativeBase (Pitfall #14), `tests/test_no_crm_import.py` mechanically forbids cross-service imports (with the WR-09 comment-stripping fix already applied), and no ChatKit/Agents SDK wrappers are introduced.

However, the JWT-decode and bearer-resolve paths contain **two correctness defects that turn malformed-but-validly-signed tokens into HTTP 500 leaks instead of 401 rejections**. Both are reachable in production once the JWT secret is in use:

1. `decode_token` reads `raw["iat"]`, `raw["email"]`, `raw["sub"]`, `raw["exp"]` with `[]` (KeyError on any missing claim). PyJWT does **not** require any of these by default — a perfectly-signed token missing any claim raises `KeyError`, which is **not** a subclass of `jwt.InvalidTokenError`, so `get_current_admin`'s `except jwt.InvalidTokenError` does not catch it. The middleware/server emits 500.
2. `get_current_admin` calls `uuid.UUID(payload.sub)` without `try/except`. Any non-UUID `sub` (or even a UUID-shaped string with a non-hex char) raises `ValueError`, which again bypasses the `jwt.InvalidTokenError` catch. 500 leaks.

Both are exploitable post-secret-leak (or in any environment running with the dev `JWT_SECRET=dev-secret-change-me` default, which `ENVIRONMENT=development` and `demo` both keep in place — and *anyone* can sign a payload). They violate the D-10 contract that "every /api/admin/* returns 401 [on auth failure]." Test coverage missed both because all forged-token tests in `test_auth_me.py` use `encode_token()` or hand-build payloads with all 4 claims present and `sub=str(uuid.uuid4())`.

The remaining findings are smaller: a missed `await session.flush()` opportunity in the seed, a Dockerfile HEALTHCHECK that flaps the container if Postgres is briefly unavailable, the dev `noqa: F841` binding in `dependencies.py` is unused, and a few documentation/lint cleanups.

## Critical Issues

### CR-01: `decode_token` raises `KeyError` on missing JWT claims (bypasses 401 → 500)

**File:** `services/backend/app/auth/jwt.py:50`
**Issue:** `decode_token` accesses `raw["sub"]`, `raw["email"]`, `raw["iat"]`, `raw["exp"]` via the indexing operator. PyJWT's default `decode()` only enforces `exp` validation (and only if it's present); `iat` and `email` are entirely optional, and even `sub` has no required-claim contract. A token signed with the live `JWT_SECRET` but missing any of these claims returns from `jwt.decode()` cleanly, then crashes at the dict access:

```python
return JwtPayload(sub=raw["sub"], email=raw["email"], iat=raw["iat"], exp=raw["exp"])
```

`KeyError` is **not** a subclass of `jwt.InvalidTokenError`. The caller `app/auth/dependencies.py:38` does:

```python
try:
    payload = decode_token(creds.credentials)
except jwt.InvalidTokenError as e:
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None
```

so the `KeyError` propagates up to FastAPI's exception middleware → HTTP 500 with a stack trace. This:
1. Violates the D-10 contract that "every /api/admin/* returns 401" on bad credentials.
2. Leaks server-internal information (the 500 stack trace + the fact that the token signature was actually accepted).
3. Is reachable by **anyone** in dev/demo postures (the dev `JWT_SECRET=dev-secret-change-me` is a static, public-in-the-repo string) and by any attacker who has obtained the secret in production.

I confirmed the bug by running `jwt.encode({"sub": str(uuid.uuid4()), "email": "x@y.z", "exp": 99999999999}, secret, algorithm="HS256")` then `jwt.decode(...)` — `iat` is missing in the result and `raw["iat"]` raises `KeyError: 'iat'`.

**Fix:** Either (a) require all four claims at decode time via `options={"require": ["sub", "email", "iat", "exp"]}` so PyJWT raises `jwt.MissingRequiredClaimError` (a subclass of `InvalidTokenError`), or (b) catch `KeyError` and re-raise as `jwt.InvalidTokenError`. Option (a) is preferred — it pushes the contract into PyJWT and catches the error at the right layer:

```python
def decode_token(token: str) -> JwtPayload:
    raw = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=["HS256"],
        options={"require": ["sub", "email", "iat", "exp"]},
    )
    return JwtPayload(sub=raw["sub"], email=raw["email"], iat=raw["iat"], exp=raw["exp"])
```

Add a regression test in `tests/test_jwt.py`:

```python
def test_decode_rejects_token_missing_iat_claim() -> None:
    """A signed token missing the iat claim must raise InvalidTokenError, NOT KeyError."""
    payload_no_iat = {"sub": str(uuid.uuid4()), "email": "x@y.z", "exp": int(time.time()) + 3600}
    secret = settings.jwt_secret.get_secret_value()
    token = pyjwt.encode(payload_no_iat, secret, algorithm="HS256")
    with pytest.raises(pyjwt.InvalidTokenError):
        decode_token(token)
```

### CR-02: `get_current_admin` raises `ValueError` on non-UUID `sub` (bypasses 401 → 500)

**File:** `services/backend/app/auth/dependencies.py:43`
**Issue:** After `decode_token` succeeds, the dependency calls:

```python
select(AdminUser).where(AdminUser.id == uuid.UUID(payload.sub))
```

`uuid.UUID()` raises `ValueError` (not `InvalidTokenError`) if `payload.sub` is not a valid UUID string. The dependency only catches `jwt.InvalidTokenError`, so the `ValueError` propagates up → HTTP 500. Confirmed by running `uuid.UUID("not-a-uuid")` → `ValueError: badly formed hexadecimal UUID string`, and by signing a JWT with `sub="not-a-uuid"` (which decode_token accepts because `sub` is a string in `JwtPayload`).

This is the same exploit shape as CR-01: any party with the JWT secret (which includes anyone, in dev/demo) can crash the bearer-protected admin surface. Same D-10 violation, same information leak.

**Fix:** Wrap the UUID parse in the same try/except envelope as the decode call:

```python
async def get_current_admin(...) -> AdminUser:
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    try:
        payload = decode_token(creds.credentials)
        admin_uuid = uuid.UUID(payload.sub)
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None
    admin = (
        await session.execute(select(AdminUser).where(AdminUser.id == admin_uuid))
    ).scalar_one_or_none()
    if admin is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return admin
```

Add a regression test in `tests/test_auth_me.py`:

```python
@pytest.mark.asyncio
async def test_me_returns_401_with_non_uuid_sub_in_token(client: AsyncClient) -> None:
    """A JWT whose `sub` claim is not a valid UUID must return 401, NOT 500."""
    forged = pyjwt.encode(
        {"sub": "not-a-uuid", "email": "x@y.z", "iat": int(time.time()), "exp": int(time.time()) + 3600},
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    resp = await client.get("/api/admin/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert resp.status_code == 401
```

## Warnings

### WR-01: Dockerfile HEALTHCHECK probes `/ready` — Postgres outage will flap the container

**File:** `services/backend/Dockerfile:53-55`
**Issue:** The HEALTHCHECK is wired to `/ready`, which performs `SELECT 1` against the Postgres pool. The comment at line 51-52 says this "INTENTIONALLY diverges from services/crm/Dockerfile (which keeps /health to avoid Postgres-flap restart loops)" — but **the rationale that protects the CRM applies equally here**. With `--retries=3` and `--interval=10s`, a 30-second Postgres hiccup (e.g. during `make migrate-backend` running in another terminal, or Postgres restart for a config tweak in dev) marks the backend container `unhealthy` and any orchestrator with `restart: on-failure` (or a future `depends_on: condition: service_healthy` consumer) will treat that as a restart trigger. The CLAUDE.md / `app/main.py` docstrings explicitly call out the "DB outage should not cause Docker to flap the container" pitfall and route `/health` for liveness specifically to avoid it.

**Fix:** Probe `/health` (no DB), not `/ready`:

```dockerfile
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request, sys; sys.exit(0) if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else sys.exit(1)" \
        || exit 1
```

Use `/ready` only for an external readiness gate (compose `depends_on: condition: service_healthy`, k8s readiness probe) where the policy on a 503 is "stop sending traffic," not "kill the process."

### WR-02: `decode_token` does not enforce a leeway, so clock skew between hosts emits spurious 401s

**File:** `services/backend/app/auth/jwt.py:49`
**Issue:** With `jwt.decode(token, secret, algorithms=["HS256"])`, PyJWT validates `exp` against `time.time()` with **zero leeway**. In the v1 single-host topology this is fine, but the moment the demo/scaffold runs across two hosts (FORK_CHECKLIST §2 multi-host scaling, or even a docker-desktop dev box drifting from NTP), valid in-flight tokens at the `exp` boundary will 401 the user. PyJWT supports a `leeway=` arg (seconds) for exactly this.

**Fix:** Add a small leeway (60s is conventional) to absorb cross-host clock drift:

```python
raw = jwt.decode(
    token,
    settings.jwt_secret.get_secret_value(),
    algorithms=["HS256"],
    leeway=60,
    options={"require": ["sub", "email", "iat", "exp"]},
)
```

(Combine with the CR-01 fix in the same edit.)

### WR-03: `JWT_SECRET` validator does not enforce a minimum entropy floor

**File:** `services/backend/app/settings.py:71-94`
**Issue:** The prod-secret gate refuses **only** the exact dev-default string `"dev-secret-change-me"`. A production deploy with `JWT_SECRET=foo` (3 chars) passes the validator and signs HS256 tokens with a 3-byte HMAC key. PyJWT itself emits an `InsecureKeyLengthWarning` when the key is < 32 bytes (we observed it during a probe run); this signal isn't surfaced anywhere. The `.env.example` line 41 says "min 32 random bytes in prod (FORK_CHECKLIST §2)" but the contract isn't enforced.

**Fix:** In production, also require `len(jwt_secret.get_secret_value().encode("utf-8")) >= 32`:

```python
if self.environment == "production":
    if len(self.jwt_secret.get_secret_value().encode("utf-8")) < 32:
        violations.append("JWT_SECRET (must be ≥ 32 bytes per RFC 7518 §3.2)")
```

Same fix block can also reject `ADMIN_PASSWORD` shorter than, say, 12 chars in prod.

### WR-04: `dependencies.py:39` — `as e` binding is unused; `noqa: F841` is suppressing a real signal

**File:** `services/backend/app/auth/dependencies.py:39`
**Issue:**

```python
except jwt.InvalidTokenError as e:  # noqa: F841 — caught for the 401, never re-raised
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None
```

If `e` is intentionally unused, the right pattern is `except jwt.InvalidTokenError:` (no binding). The `noqa: F841` was added to suppress the unused-variable warning, but the warning is correct — the binding is dead. The `from None` already controls exception chaining; the `as e` is purely vestigial. Worse: this is the kind of dead code that gets "fixed" later by a well-meaning contributor adding a `logger.debug(f"jwt decode failed: {e}")` — which would then **leak the JWT decode error message to the structured log stream** (the structured logger picks up message contents; nothing redacts JWT fragments). The current shape primes the codebase for that regression.

**Fix:** Drop the binding and the noqa:

```python
except jwt.InvalidTokenError:
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None
```

If a debug log is later wanted, log a fixed string (`"bearer rejected: invalid jwt"`) — never the exception value.

### WR-05: Tests do not assert that `last_login_at` actually persists after login

**File:** `services/backend/tests/test_auth_login.py` (full file)
**Issue:** The login endpoint mutates `admin.last_login_at = datetime.now(UTC)` and relies on `SessionDep`'s post-yield commit to persist it. The test suite verifies the 200/401/422 status codes and the response body shape, but nothing re-queries the DB after login to confirm `last_login_at` is no longer `NULL`. The chain is correct — `SessionDep`'s `try: yield session; await session.commit()` covers the success path — but it is currently unverified. A future refactor that, say, swaps `SessionDep` for a no-commit variant (or moves login under a router that uses a different session contract) would silently regress the bookkeeping write that admin observability (Phase 6 `/me`, Plan 06 admin dashboard) depends on.

**Fix:** Extend `test_login_returns_200_with_valid_creds` to re-query and assert:

```python
@pytest.mark.asyncio
async def test_login_persists_last_login_at(
    client: AsyncClient, session: AsyncSession, admin_creds: tuple[str, str]
) -> None:
    email, password = admin_creds
    seeded = await _seed_admin(session, email, password)
    assert seeded.last_login_at is None  # baseline

    resp = await client.post("/api/admin/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200

    # Re-query through a fresh session — confirms the SessionDep commit fired.
    refreshed = (
        await session.execute(select(AdminUser).where(AdminUser.email == email))
    ).scalar_one()
    await session.refresh(refreshed)
    assert refreshed.last_login_at is not None
```

(Note: depending on the conftest's session-scoping you may need to expire the cached row or open a new sessionmaker.)

## Info

### IN-01: `_db_pool_tick` reads `engine.pool.checkedout()` via `getattr` — fragile

**File:** `services/backend/app/main.py:65`
**Issue:**

```python
db_pool_in_use.set(engine.pool.checkedout())  # type: ignore[attr-defined]
```

Wrapped in `try/except Exception` (line 66), so a regression won't crash the app — but the `# type: ignore[attr-defined]` suggests mypy can't see the method on the async pool. SQLAlchemy 2.0's `AsyncEngine.pool` is the underlying sync `AsyncAdaptedQueuePool`, which **does** have `checkedout()` (verified by probe). A future SQLAlchemy minor that swaps the underlying pool type (e.g. for `NullPool` users) would silently zero out the gauge. Consider exposing this via `engine.pool.status()` parsing or via the SQLAlchemy `engine.pool._pool.qsize()` etc., gated by an isinstance check.

**Fix (optional):** Add an isinstance guard so a non-QueuePool gauges as 0 instead of a silent never-update:

```python
from sqlalchemy.pool import AsyncAdaptedQueuePool

if isinstance(engine.pool, AsyncAdaptedQueuePool):
    db_pool_in_use.set(engine.pool.checkedout())
else:
    db_pool_in_use.set(0)  # NullPool / StaticPool — no concept of checkout
```

### IN-02: `print()` in seed CLI is structured-logger-bypass

**File:** `services/backend/app/seed/admin.py:97,106` and `services/backend/app/seed/run.py:51,64,65`
**Issue:** The seed module emits `print(f"[seed-admin] inserted: {email}")`. This is intentional (the seed is a CLI; it never calls `configure_structlog()`), and the security comment correctly states that **only the email** is logged (no plaintext password, no hash). Acceptable for v1.

**Fix:** None required. If a future operator wants the seed output to be JSON-log-grep-able with the rest of the backend logs, swap to a `structlog.get_logger("seed-admin")` call after `configure_structlog(settings)`.

### IN-03: `test_passwords.test_verify_returns_false_on_corrupted_hash_truncation` swallows `Exception`

**File:** `services/backend/tests/test_passwords.py:53-62`
**Issue:** The test catches the bare `Exception` from `verify_password(...)` and treats both "returned False" and "raised any exception" as PASS. The Plan 05 contract is "return False on mismatch, propagate otherwise." A truncated hash that argon2 silently accepts as "no match" (argon2 sometimes does this depending on truncation length) would pass; a truncated hash that raises `InvalidHash` (a different argon2 error class) would also pass. The test cannot distinguish a real bug from contract-correct behavior. Consider asserting the **specific** exception type allowed, e.g. `argon2.exceptions.InvalidHash`.

**Fix:** Tighten the assertion:

```python
from argon2.exceptions import InvalidHash, VerifyMismatchError
try:
    result = verify_password("test", truncated)
    assert result is False
except (InvalidHash, VerifyMismatchError):
    pass  # Both are valid "corrupted hash" responses
```

### IN-04: `LoginRequest.password` and `LoginRequest.email` lack length caps

**File:** `services/backend/app/api/admin/schemas.py:14-16`
**Issue:** `email: EmailStr` and `password: str` accept arbitrary-length input. The `AdminUser.email` column is `String(255)` and `password_hash` is `String(255)` — but the **inputs** to the API are uncapped. A client posting a 10MB password would burn argon2 CPU before being rejected (argon2id is intentionally slow; this is a free DoS amplifier). Similarly an 8KB email would pass `EmailStr` validation, then get `.lower()`'d, then SELECT-miss → 401, but burn CPU/RAM along the way.

**Fix:** Add `Field(..., max_length=...)` constraints:

```python
from pydantic import Field

class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=1024)
```

(1024 is generous for a real password. Tighter is fine; argon2 has its own internal cap.)

### IN-05: `alembic.ini` sqlalchemy.url has trailing whitespace before the comment marker

**File:** `services/backend/alembic.ini:81`
**Issue:**

```
sqlalchemy.url =                 ; intentionally blank — env.py reads from BACKEND_DATABASE_URL
```

ConfigParser treats `;` as a comment **only** when it's the leading character of a line (or after specific whitespace patterns depending on Python version). Python 3.13's configparser **does** support inline `;` comments, but the value before the `;` includes the leading whitespace, then is stripped. Verified to round-trip correctly, but the line is fragile — if a future operator tightens the line-stripping behavior or uses a different parser to introspect the file, this becomes ambiguous. Either move the comment to its own line (`# intentionally blank — env.py reads from BACKEND_DATABASE_URL` above) or set the value explicitly to an empty string with a trailing comment like the rest of the file.

**Fix:**
```ini
# Intentionally blank — env.py reads from BACKEND_DATABASE_URL at runtime
sqlalchemy.url =
```

### IN-06: `tests/test_health.py:19` — synchronous TestClient(app) does NOT enter the lifespan

**File:** `services/backend/tests/test_health.py:17-22`
**Issue:**

```python
def test_health_returns_ok() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
```

This test passes by accident: TestClient used **without** a `with` block does NOT trigger the FastAPI lifespan context manager. So `/health` works because it doesn't touch `app.state` (it only returns `{"ok": True}`). This is the right contract — `/health` is a no-DB liveness probe — but if `/health` ever picks up a `request.app.state.X` lookup (or any code path that requires lifespan-time state), this test will start producing surprising errors with no obvious cause. Consider making the test use `with TestClient(app) as client:` so the lifespan runs (catching e.g. settings construction errors at test time too).

**Fix:**
```python
def test_health_returns_ok() -> None:
    with TestClient(app) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"ok": True}
```

---

_Reviewed: 2026-05-03_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: deep_
