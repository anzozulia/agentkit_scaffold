---
phase: 03-backend-foundations-admin-auth
plan: 11
subsystem: auth
tags: [jwt, pyjwt, fastapi, security, regression]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: "decode_token + get_current_admin from plans 03-05 / 03-06"
provides:
  - "Required-claims enforcement in decode_token via PyJWT options={'require': [...]}"
  - "Combined (jwt.InvalidTokenError, ValueError) catch envelope in get_current_admin with hoisted uuid.UUID parse"
  - "Regression tests: test_decode_rejects_token_missing_iat_claim (test_jwt.py); test_me_returns_401_with_non_uuid_sub_in_token (test_auth_me.py)"
  - "WR-04 cleanup: dropped unused `as e` binding + noqa: F841 in dependencies.py"
affects: [phase-04-chatkit-server, phase-06-admin-rest-ws, phase-07-admin-frontend]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "PyJWT options={'require': [...]} for forced-claim enforcement before dict access"
    - "Coordinated tuple-catch (jwt.InvalidTokenError, ValueError) with uuid parse hoisted into the same try block"

key-files:
  created: []
  modified:
    - services/backend/app/auth/jwt.py
    - services/backend/app/auth/dependencies.py
    - services/backend/tests/test_jwt.py
    - services/backend/tests/test_auth_me.py

key-decisions:
  - "Two-line atomic source fix landed in a single commit (6fd30be) — partial application leaves SC4 partially broken on either path"
  - "Regression tests assert against the parent class jwt.InvalidTokenError rather than MissingRequiredClaimError for forward-compatibility with future PyJWT class-hierarchy tweaks"
  - "Drove WR-04 (unused `as e` + noqa: F841) closed in the same edit as CR-02 since the line was already being touched — kills the future-leak priming"
  - "Out-of-scope review findings (WR-01 healthcheck, WR-02 leeway, WR-03 secret length, IN-04 max_length, IN-06 TestClient) deliberately NOT touched per the gap-closure-specifics block"

patterns-established:
  - "Required-claims enforcement: any future JWT decode_token analog should pass options={'require': [<all consumed claims>]} so PyJWT raises before user code dereferences"
  - "Catch envelope discipline: when an auth dependency does post-decode parsing of an attacker-controlled string, hoist the parse INSIDE the try block and broaden except to cover the parse's exception type — never split the validate / parse / consume chain across try boundaries"

requirements-completed: [AUTH-04]

# Metrics
duration: 12min
completed: 2026-05-03
---

# Phase 03 Plan 11: CR-01 + CR-02 JWT 401 Path Hardening Summary

**Closed the SC4 BLOCKER: forged-but-validly-signed JWTs missing required claims or with non-UUID sub now return HTTP 401 instead of leaking HTTP 500 from a KeyError / ValueError that bypassed the auth dependency's `except jwt.InvalidTokenError` envelope.**

## Performance

- **Duration:** ~12 min
- **Tasks:** 3 (Task 1 source fix + Task 2 regression tests + Task 3 live curl verify)
- **Files modified:** 4 (2 source + 2 test)
- **Lines changed:** +70 / -4 across both commits

## Accomplishments

- **CR-01 closed:** `decode_token` now passes `options={"require": ["sub", "email", "iat", "exp"]}` to `jwt.decode()`. PyJWT raises `MissingRequiredClaimError` (a subclass of `InvalidTokenError`) BEFORE the dict access on the next line — the existing `except jwt.InvalidTokenError` in `dependencies.py` catches it and returns 401.
- **CR-02 closed:** `get_current_admin` now hoists `admin_uuid = uuid.UUID(payload.sub)` INSIDE the try block and the except clause is broadened to `(jwt.InvalidTokenError, ValueError)`. A non-UUID `sub` claim now produces 401 instead of 500.
- **WR-04 closed (drive-by):** the unused `except jwt.InvalidTokenError as e:  # noqa: F841` binding is dropped — there is no `e` variable to capture into a future `logger.debug(...)` regression. Future contributors must consciously re-introduce the binding to leak token fragments.
- **Regression tests added:** one sync test in `test_jwt.py` (forges missing-iat token via `pyjwt.encode` with the live secret, asserts `InvalidTokenError`); one async test in `test_auth_me.py` (forges non-UUID-sub token, hits `GET /api/admin/auth/me`, asserts status 401).
- **Live curl reproduction:** Both BLOCKER attack paths from VERIFICATION.md now return HTTP 401 against the running backend container; the no-bearer / garbage-bearer / happy-path 200 sweeps remain green.

## Task Commits

1. **Task 1: Atomic two-file source fix (jwt.py + dependencies.py)** — `6fd30be` (fix)
2. **Task 2: Regression tests (test_jwt.py + test_auth_me.py)** — `8c15e77` (test)
3. **Task 3: Live curl reproduction** — no source files modified; verification-only task. No commit. Live curl evidence captured below.

## Files Created/Modified

- `services/backend/app/auth/jwt.py` (modified) — Added `options={"require": ["sub", "email", "iat", "exp"]}` kwarg to `jwt.decode()`. Drive-by: rewrapped `encode_token` docstring to fit the 100-char ruff cap (pre-existing E501 was blocking the touched-file `ruff check` exit-0). Final size: 58 lines.
- `services/backend/app/auth/dependencies.py` (modified) — Hoisted `admin_uuid = uuid.UUID(payload.sub)` into the try block; broadened catch to `except (jwt.InvalidTokenError, ValueError):`; dropped the `as e` binding and `noqa: F841` comment; updated `select(...)` to use `admin_uuid` local instead of inline `uuid.UUID(payload.sub)`. Final size: 53 lines.
- `services/backend/tests/test_jwt.py` (modified) — Added `test_decode_rejects_token_missing_iat_claim` (sync) between `test_decode_rejects_alg_none_attack` and `test_decode_rejects_malformed_token`. Final size: 125 lines (was 102; +23). File now has 7 tests (was 6).
- `services/backend/tests/test_auth_me.py` (modified) — Added `test_me_returns_401_with_non_uuid_sub_in_token` (async) between `test_me_returns_401_when_admin_row_missing` and `test_me_returns_200_with_valid_bearer_and_no_password_hash`. Final size: 156 lines (was 122; +34). File now has 7 tests (7 async @pytest.mark.asyncio markers).

## Diff Snippets (load-bearing)

### `app/auth/jwt.py` — `decode_token` REPLACE
```python
# Before:
raw = jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"])

# After:
raw = jwt.decode(
    token,
    settings.jwt_secret.get_secret_value(),
    algorithms=["HS256"],
    options={"require": ["sub", "email", "iat", "exp"]},
)
```

### `app/auth/dependencies.py` — `get_current_admin` envelope REPLACE
```python
# Before:
try:
    payload = decode_token(creds.credentials)
except jwt.InvalidTokenError as e:  # noqa: F841 — caught for the 401, never re-raised
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None
admin = (
    await session.execute(
        select(AdminUser).where(AdminUser.id == uuid.UUID(payload.sub)),
    )
).scalar_one_or_none()

# After:
try:
    payload = decode_token(creds.credentials)
    admin_uuid = uuid.UUID(payload.sub)
except (jwt.InvalidTokenError, ValueError):
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None
admin = (
    await session.execute(
        select(AdminUser).where(AdminUser.id == admin_uuid),
    )
).scalar_one_or_none()
```

## Verification Evidence

### Task 1 grep acceptance criteria (all 10 green)

```
=== jwt.py: options require ===
53:        options={"require": ["sub", "email", "iat", "exp"]},
=== jwt.py: algorithms still HS256 === 1
=== deps.py: tuple catch (must be 1) === 1
=== deps.py: old single+binding catch (must be 0) === 0
=== deps.py: old single no-binding catch (must be 0) === 0
=== deps.py: noqa F841 (must be 0) === 0
=== deps.py: 'as e' anywhere (must be 0) === 0
=== deps.py: admin_uuid hoist (must be 1) === 1
=== deps.py: old inline parse in select (must be 0) === 0
=== deps.py: new pre-validated local in select (must be 1) === 1
```

### Task 2 pytest evidence

```
$ docker compose exec -T backend uv run pytest \
    tests/test_jwt.py::test_decode_rejects_token_missing_iat_claim \
    tests/test_auth_me.py::test_me_returns_401_with_non_uuid_sub_in_token -q
..                                                                       [100%]
2 passed, 5 warnings in 0.06s

$ docker compose exec -T backend uv run pytest tests/test_jwt.py tests/test_auth_me.py -q
14 passed, 20 warnings in 0.40s

$ docker compose exec -T backend uv run pytest -q
43 passed, 1 skipped, 22 warnings in 1.51s
```

(InsecureKeyLengthWarning warnings are from PyJWT's recommendation that HMAC keys be ≥32 bytes; the dev secret is intentionally 20 bytes — unrelated to this plan, addressed by future WR-03 work.)

### Task 3 live curl evidence

```
$ docker compose ps backend
agentkit_scaffold_tech_demo-backend-1   ... Up About an hour (healthy) ...

$ curl -fsS http://localhost:8000/health
{"ok":true}

# CR-01: forged token with iat omitted, signed with container's actual JWT_SECRET
CR-01 missing-iat status: 401   # PASS — was 500 before fix

# CR-02: forged token with sub="not-a-uuid", all 4 required claims present
CR-02 non-uuid-sub status: 401   # PASS — was 500 before fix

# Regression sweep:
no-bearer status: 401            # PASS — unchanged from VERIFICATION.md
garbage-bearer status: 401       # PASS — unchanged
happy-path /me status: 200       # PASS — unchanged (login → bearer → /me)
```

### mypy + ruff on every touched file

```
$ docker compose exec -T backend uv run mypy --cache-dir /tmp/.mypy_cache_final \
    app/auth tests/test_jwt.py tests/test_auth_me.py
Success: no issues found in 6 source files

$ docker compose exec -T backend uv run ruff check --no-cache \
    app/auth tests/test_jwt.py tests/test_auth_me.py
All checks passed!
```

## Decisions Made

- **Atomic two-file commit (6fd30be) for the source fix** — partial application (only one of the two files patched) leaves SC4 partially broken: jwt.py-only leaves the non-UUID-sub path 500, deps.py-only leaves the missing-iat path 500. The plan explicitly noted both edits MUST land together; chose a single commit over two sequential commits to make the "atomic" property explicit in git history.
- **Assertion against parent class `pyjwt.InvalidTokenError`** in `test_decode_rejects_token_missing_iat_claim` rather than `pyjwt.MissingRequiredClaimError` — forward-compatible with any future PyJWT class-hierarchy tweaks; matches the recommendation in `03-REVIEW.md` lines 124-131.
- **WR-04 cleanup folded into CR-02 fix** — the `as e` binding sits on the line being modified for CR-02. Removing it concurrently is zero-extra-cost and kills a future-leak priming. Documented as a drive-by in the commit message.
- **Drive-by: encode_token docstring rewrap** — pre-existing E501 (line was 101 chars, ruff cap is 100) was blocking the Task 1 verify command from exiting 0 on a file I had to touch. Trivially fixed via wrapped docstring (semantics identical). Logged below as a Rule 3 deviation.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Pre-existing E501 in jwt.py encode_token docstring**
- **Found during:** Task 1 (after the source edit; running `ruff check app/auth/jwt.py`)
- **Issue:** Line 37 of `jwt.py` (the `encode_token` docstring) was 101 chars on master, violating the 100-char ruff cap. This was a pre-existing condition (verified via `git stash` + ruff check on the unmodified file: same E501 reported). Plan 11's `<verify>` block runs `uv run ruff check app/auth/jwt.py app/auth/dependencies.py` and the success criterion #9 is "mypy + ruff clean on every touched file" — the pre-existing E501 prevented exit-0 on a file Plan 11 was modifying.
- **Fix:** Rewrapped the docstring across two lines (no semantic change — same wording, just an explicit linebreak after "exp_unix_seconds)."). The `Returns ...` summary stays on its own first line per PEP 257; the `Caller persists last_login_at separately (Plan 06).` follow-on prose moves to its own line.
- **Files modified:** `services/backend/app/auth/jwt.py`
- **Verification:** `ruff check --no-cache app/auth/jwt.py app/auth/dependencies.py` → "All checks passed!"
- **Committed in:** `6fd30be` (folded into the Task 1 atomic commit; commit message calls it out as a drive-by)

---

**Total deviations:** 1 auto-fixed (Rule 3 - blocking)
**Impact on plan:** Necessary to make Task 1 verify exit 0 as the plan demanded. Zero scope creep — change is one wrapped docstring, no logic touched. No other pre-existing review findings (WR-01, WR-02, WR-03, IN-04, IN-06) were touched per the plan's explicit out-of-scope rules.

## Issues Encountered

- **mypy `.mypy_cache` permission denied inside container** — pre-existing infra issue (the container runs as a non-root UID and the workdir is owned differently). Worked around by passing `--cache-dir /tmp/.mypy_cache_<task>` explicitly. Not in scope for this plan; logging here so a future Phase 8 docker-hardening pass can fix the cache-dir permissions in the dev overlay.
- **ruff `--no-cache` required** — same root cause (`/app/.ruff_cache` permission denied). Used `--no-cache` flag throughout. Not in scope.
- **Container reload behavior** — uvicorn `--reload` on the dev overlay does pick up Python file edits via the bind mount, but I restarted the container explicitly between Task 1 and Task 3 to make sure the patched code paths were exercised by the live curl probes (eliminates any reload-watcher-missed-edit doubt).

## TDD Gate Compliance

This plan has `type: execute` (not `type: tdd`), so the strict RED→GREEN→REFACTOR gate sequence does not apply. Task ordering chosen for this gap-closure was: **Task 1 (source fix) → Task 2 (regression tests) → Task 3 (live curl verify)**.

This is the inverse of strict TDD (test-first) because:
1. The bugs are already-reproduced live BLOCKERs from VERIFICATION.md — the "RED" state is the current production behavior, no test needed to demonstrate it
2. The plan's `<context>` and `<interfaces>` blocks specify exact target code shape with grep-checkable acceptance criteria — committing failing tests against unfixed source would just delay the eventual atomic fix without reducing risk
3. Task 2's tests are explicitly regression tests (per the plan wording: "Add regression tests"), not driver tests — their job is to PIN the fix in place against future regression, not to drive the implementation

Both new tests pass against post-Task-1 code (verified) and would have failed against pre-Task-1 code (the bug behavior is exactly what they assert against).

## Threat Surface Scan

No new network endpoints, auth paths, file access patterns, or schema changes introduced. The plan TIGHTENS existing surface (existing /api/admin/auth/me path, existing JWT decode entry) — no new surface added. STRIDE register from `<threat_model>` lines 656-677 of the plan is fully mitigated:

- **T-03-11-01** (info disclosure via 500 from missing-claim KeyError): mitigated — Task 1 jwt.py fix
- **T-03-11-02** (info disclosure via 500 from non-UUID-sub ValueError): mitigated — Task 1 dependencies.py fix
- **T-03-11-03** (server fingerprinting via 5xx leak): mitigated — both 500 paths now 401 with empty body
- **T-03-11-04** (future operator broadens to `except Exception`): mitigated by acceptance criteria grep-pin; tuple form is exact-match-only
- **T-03-11-05** (future `logger.debug(f"...{e}")` token leak): mitigated by WR-04 cleanup — the `e` binding is gone; reintroducing requires a conscious edit
- **T-03-11-06** (future regression reintroduces inline `uuid.UUID(payload.sub)`): mitigated by both grep-pin acceptance + Task 2 regression test

## User Setup Required

None — no external service configuration required. The fix is purely internal to the backend service.

## Next Phase Readiness

- **AUTH-04 unblocked** — re-verification of SC4 in `03-VERIFICATION.md` will now flip from FAILED → VERIFIED. Recommendation: run `/gsd-verify-phase 03 --reverify` (or the orchestrator's equivalent post-merge gate) so the gaps_found status updates.
- **Phase 4 (ChatKit) hand-off intact** — no changes to `app/persistence/`, `app/db.py`, or `app/main.py`. ChatKit endpoints will still inherit the now-correct 401 behavior from the router-level `Depends(get_current_admin)` dep.
- **Phase 7 (admin frontend) hand-off intact** — login/me/logout endpoint signatures unchanged; admin FE token-storage flow unaffected.
- **Out-of-scope review findings remain open** for future targeted plans:
  - WR-01: Dockerfile HEALTHCHECK probes `/ready` (DB-dependent) instead of `/health` (liveness)
  - WR-02: no `leeway=` kwarg on `jwt.decode` for clock skew
  - WR-03: no minimum-length floor on `JWT_SECRET` (`JWT_SECRET=foo` passes the prod gate)
  - IN-04: `LoginRequest.password` / `email` lack `max_length` (argon2 DoS amplifier)
  - IN-06: `test_health.py` uses bare `TestClient(app)` without `with` lifespan block
  These are WARNING / INFO findings (not BLOCKERs) and should be addressed individually.

## Self-Check: PASSED

All claimed artifacts verified to exist on disk and in git:

- `services/backend/app/auth/jwt.py` — FOUND (58 lines)
- `services/backend/app/auth/dependencies.py` — FOUND (53 lines)
- `services/backend/tests/test_jwt.py` — FOUND (125 lines, 7 tests)
- `services/backend/tests/test_auth_me.py` — FOUND (156 lines, 7 tests)
- Commit `6fd30be` (Task 1) — FOUND in `git log`
- Commit `8c15e77` (Task 2) — FOUND in `git log`

---
*Phase: 03-backend-foundations-admin-auth*
*Plan: 11 (gap-closure)*
*Completed: 2026-05-03*
