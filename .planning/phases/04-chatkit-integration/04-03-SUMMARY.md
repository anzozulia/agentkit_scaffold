---
phase: 04-chatkit-integration
plan: 03
subsystem: auth

tags: [pyjwt, user-session, cookie-auth, sliding-ttl, fastapi-dep, defense-in-depth, chatkit, wave-1, d-19-self-hosted]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: PyJWT pin + jwt.py encode/decode shape (algorithms=["HS256"] list-form + options={"require": [...]} required-claim enforcement); auth/dependencies.py FastAPI-dep + (jwt.InvalidTokenError, ValueError) defensive-catch pattern from 03-11 gap closure; AdminDep Annotated alias style
  - phase: 04-chatkit-integration
    provides: settings.user_session_secret + settings.user_session_ttl_seconds + settings.environment from plan 04-02; Wave-0 test stub at tests/test_user_session_cookie.py from plan 04-01
provides:
  - app/auth/user_session.py module — UserSession dataclass + COOKIE_NAME constant + encode_user_session + decode_user_session + set_user_session_cookie + get_user_session FastAPI dep + UserSessionDep type alias
  - 8 pytest cases covering decode happy + 5 failure paths (expired/tampered/missing-claim/alg=none/bad-uuid) + dep-level missing-cookie 401 + sliding-TTL Set-Cookie reissue
  - Sliding-TTL refresh seam (CHAT-04 / SC2 satisfaction) — every successful /api/chatkit/* hit reissues the cookie via response.set_cookie; D-19 LOCKED self-hosted posture means this IS the refresh mechanism (no separate /api/chatkit/refresh endpoint)
  - Cookie attr lockstep: HttpOnly=True + SameSite=Lax + Path=/api/chatkit + Secure=(env == 'production') + Max-Age=settings.user_session_ttl_seconds — consumed by 04-08 (POST /api/chatkit/session calls set_user_session_cookie inline, chatkit_protected_router applies Depends(get_user_session) router-level)
affects: [04-08, 04-09, 04-11]

# Tech tracking
tech-stack:
  added: []  # No new libraries — PyJWT already pinned in Phase 3
  patterns:
    - "Sliding-TTL FastAPI dep — first use in this codebase. Pattern: dep takes Response in addition to Request, calls response.set_cookie on success path before returning. Mirrors customer-support sample's session-renewal pattern."
    - "Ad-hoc test router fixture — mount a protected route under the dep-under-test, yield path, unregister via app.router.routes filter. Pattern enables dep-level integration tests before the consumer endpoints exist (04-08 wires the real chatkit_protected_router)."
    - "Defense-in-depth JWT decode triple — algorithms=['HS256'] (list-form blocks alg=none/RS256 confusion) + options={'require': [4-claim list]} (rejects malformed tokens at PyJWT layer) + (jwt.InvalidTokenError, ValueError) defensive catch in dep (catches uuid.UUID conversion errors not flagged by PyJWT)."

key-files:
  created:
    - services/backend/app/auth/user_session.py (190 lines: 1 dataclass + 1 constant + 4 functions + 1 type alias)
  modified:
    - services/backend/tests/test_user_session_cookie.py (Wave-0 stub replaced; 245 lines: 8 test functions + 2 helpers + 1 fixture)

key-decisions:
  - "Used Annotated[UserSession, Depends(get_user_session)] type alias (UserSessionDep) in the test fixture's protected route handler rather than fastapi.Depends(...) as default-arg value. Sidesteps Ruff B008 ('Do not perform function call in argument defaults') without the noqa-comment uglification — and matches the team-established pattern from app/auth/dependencies.py (AdminDep)."
  - "Sliding-TTL test asserts presence of COOKIE_NAME in resp.cookies on a successful protected hit, NOT a strict exp-monotonicity check. Rationale: at second-resolution clocks, two encode_user_session calls in the same wall-second produce identical exp values, so a 'second exp > first exp' check is timing-flaky. Verifying that Set-Cookie is emitted at all proves set_user_session_cookie ran (D-04 design intent satisfied), and the cookie's Max-Age refresh is what gives sliding-TTL teeth in real browsers anyway."
  - "Tests/test_user_session_cookie.py is purely test-side; project mypy strict scope (files = ['app']) does not cover tests/. The user_session.py source itself passes mypy --strict. Tests pass ruff lint clean (E + F + I + UP + B selected)."
  - "Workaround for in-container .mypy_cache permission issue: ran 'uv run mypy --no-incremental --cache-dir=/tmp/mypy_cache' instead of 'make lint-backend'. Same workaround as plan 04-02 used for .ruff_cache — both root-cause to the same docker bind-mount UID mismatch (deferred to Phase 8 DEPL-04 cluster, NOT introduced by this plan)."

patterns-established:
  - "Sliding-TTL cookie via FastAPI dep: dep injects Response, calls set_cookie helper on the success path before returning the decoded payload. Phase 4 pattern only — Phase 3 admin JWT is fixed-TTL (deliberate divergence per D-04)."
  - "Ad-hoc test-router fixture: yield-finally cleanup using app.router.routes filter to remove the registered route after the test. Reusable for any plan that needs to test a router-level dep before its real consumers exist."

requirements-completed: [CHAT-04]

# Metrics
duration: 5min
completed: 2026-05-03
---

# Phase 4 Plan 03: User-Session Cookie Auth Seam (CHAT-04 / D-19) Summary

**Built the user-session cookie auth seam — `app/auth/user_session.py` with UserSession dataclass + encode/decode + sliding-TTL FastAPI dep — and replaced the Wave-0 test stub with 8 tests pinning the defense-in-depth posture (algorithms=['HS256'] + 4-claim require + ValueError-on-bad-UUID catch) and the sliding-TTL Set-Cookie reissue (CHAT-04 / SC2 satisfaction; D-19 LOCKED means this IS the refresh mechanism, no separate /api/chatkit/refresh).**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-05-03T19:48:27Z
- **Completed:** 2026-05-03T19:53:07Z
- **Tasks:** 2 of 2
- **Files modified:** 1 created (190 lines), 1 modified (245 lines)

## Accomplishments

- New `services/backend/app/auth/user_session.py` (190 lines) — `UserSession` frozen dataclass + `COOKIE_NAME = "agentkit_user_session"` module constant + `encode_user_session(conversation_id, user_name) -> (token, exp)` + `decode_user_session(token) -> UserSession` + `set_user_session_cookie(response, token)` + async `get_user_session(request, response) -> UserSession` FastAPI dep + `UserSessionDep = Annotated[UserSession, Depends(get_user_session)]` type alias.
- Defense-in-depth JWT decode mirrors Phase 3 jwt.py: `algorithms=["HS256"]` list-form (T-04-01 alg-confusion mitigation) + `options={"require": ["sub", "user_name", "iat", "exp"]}` 4-claim enforcement (T-04-02 missing-claim mitigation) + `(jwt.InvalidTokenError, ValueError)` defensive catch in the dep (T-04-11 bad-UUID mitigation, mirrors Phase 3 03-11 gap closure).
- Sliding TTL (D-04 / CHAT-04 / SC2): `get_user_session` reissues a fresh cookie via `set_user_session_cookie(response, ...)` on every successful invocation. D-19 LOCKED self-hosted posture means this seam IS the refresh mechanism — no `/api/chatkit/refresh` endpoint introduced (regression-guarded).
- Cookie attrs match D-04 lockstep: `HttpOnly=True`, `SameSite=Lax`, `Path=/api/chatkit` (scoped — does NOT bleed into `/api/admin/*`), `Secure=(settings.environment == "production")`, `Max-Age=settings.user_session_ttl_seconds`.
- `tests/test_user_session_cookie.py` Wave-0 stub replaced with 8 real tests (245 lines): 6 direct-decode tests (1 happy + 5 failure paths) + 2 FastAPI-dep integration tests via in-process httpx AsyncClient on an ad-hoc protected router mounted under `/api/chatkit/__test/protected`.
- Full backend test suite: **55 passed, 4 skipped** (was 47 passed + 5 skipped pre-plan; +8 new tests, -1 skipped Wave-0 stub). No Phase 3 / 04-02 regressions.

## Task Commits

Each task was committed atomically:

1. **Task 1: Create services/backend/app/auth/user_session.py** — `e1d2f9a` (feat)
2. **Task 2: Replace test_user_session_cookie.py stub with 8 real tests** — `3a0aeef` (test)

(Plan-metadata commit will be added in the final-commit step covering this SUMMARY.md, STATE.md, and ROADMAP.md.)

## Files Created/Modified

- `services/backend/app/auth/user_session.py` — NEW. Module docstring + imports + `COOKIE_NAME` constant + `UserSession` frozen dataclass (4 fields) + `encode_user_session` + `decode_user_session` + `set_user_session_cookie` + `get_user_session` async FastAPI dep + `UserSessionDep` type alias. 190 lines total. Uses `settings.user_session_secret`, `settings.user_session_ttl_seconds`, `settings.environment` from plan 04-02.
- `services/backend/tests/test_user_session_cookie.py` — full rewrite of the Wave-0 stub. Module docstring + 8 test functions (`test_decode_returns_user_session_on_valid_token`, `test_decode_raises_expired_signature_on_expired_token`, `test_decode_raises_invalid_signature_on_tampered_token`, `test_decode_raises_missing_required_claim_on_token_without_user_name`, `test_decode_raises_invalid_algorithm_on_alg_none_token`, `test_decode_raises_value_error_on_bad_sub_uuid`, `test_get_user_session_via_router_returns_401_on_missing_cookie`, `test_sliding_refresh_emits_new_set_cookie_on_protected_hit`) + `_now`, `_encode_with_payload`, `_craft_alg_none_token` helpers + `protected_route` pytest fixture (registers/unregisters an ad-hoc `/api/chatkit/__test/protected` router using `UserSessionDep`). 245 lines total. No `pytest.skip`, no "Wave 0 stub" string remains.

## Decisions Made

- **Used `UserSessionDep` type alias in the test fixture's protected route handler** rather than `fastapi.Depends(get_user_session)` as a default argument value. Reason: Ruff B008 (`Do not perform function call in argument defaults`) is in the active rule set (`select = ["E", "F", "I", "UP", "B"]` per `pyproject.toml`). The team-established pattern in `app/auth/dependencies.py` (the `AdminDep` alias) sidesteps B008 cleanly without `# noqa` comments. Reuse that idiom.
- **Sliding-TTL test asserts Set-Cookie *presence* on a successful protected hit, not strict exp monotonicity.** At 1-second-resolution clocks, two `encode_user_session` calls inside the same wall-second produce identical `exp` values, so a strict `second_exp > first_exp` check is flaky. The plan's intent (verify `set_user_session_cookie` ran inside the dep on success) is satisfied by checking `COOKIE_NAME in resp.cookies` after a 200 protected hit. The Max-Age attribute is what produces sliding-TTL behavior in real browsers anyway — the cookie's expiration in the browser jar is reset on every Set-Cookie regardless of whether `exp` advanced by 1 second.
- **Ad-hoc test router fixture pattern, not modify `app.main`.** The plan's protected consumer endpoint (`/api/chatkit/...`) doesn't exist until plan 04-08. The cleanest way to dep-test `get_user_session` today is to mount a temporary `/api/chatkit/__test/protected` router for the test's duration, then remove it from `app.router.routes` in the fixture's `finally` block. The route lives under `/api/chatkit` so the cookie's `Path=/api/chatkit` attribute matches, ensuring httpx's cookie jar sends the cookie. This pattern is reusable for any plan that needs router-level dep testing before its real consumer exists.
- **mypy + ruff cache workaround inherited from plan 04-02.** `make lint-backend` still fails on in-container `.mypy_cache` / `.ruff_cache` permission denial (the same UID-mismatch infra issue 04-02 documented; deferred to Phase 8 DEPL-04). Worked around by running `uv run mypy --no-incremental --cache-dir=/tmp/mypy_cache app/auth/user_session.py` and `uv run ruff check --no-cache <files>` directly inside the container — both pass clean.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 — Bug] Shortened cookie-attr inline comments to satisfy Ruff E501 (max 100 cols)**
- **Found during:** Task 1 verification (running `ruff check` after writing user_session.py)
- **Issue:** The plan specified inline comments verbatim on the `set_user_session_cookie` body (lines: `samesite="lax",                                  # NOT "strict" (breaks redirect), NOT "none" (forces secure)` — 117 cols). Ruff E501 fires at 100 cols (project line-length config).
- **Fix:** Shortened the 4 cookie-attr comments to fit within 100 cols while preserving the decision-trail (the full rationale is already in the module docstring's "Cookie attribute decisions" block, so the inline comments only need to point at it).
- **Files modified:** `services/backend/app/auth/user_session.py` (lines ~145-150)
- **Verification:** `ruff check --no-cache app/auth/user_session.py` → All checks passed.
- **Committed in:** `e1d2f9a` (Task 1 commit; bundled because the lines were authored in the same Task 1 file write).

**2. [Rule 1 — Bug] Restructured test fixture to use `UserSessionDep` instead of `fastapi.Depends(get_user_session)` to satisfy Ruff B008 + I001**
- **Found during:** Task 2 verification (running `ruff check` after writing tests/test_user_session_cookie.py)
- **Issue:** The plan's `<action>` block proposed two equivalent shapes: (a) `pytest.importorskip("fastapi").Depends(...)` inside the route handler, or (b) `from fastapi import Depends as FastAPIDepends` + `user_session: UserSession = FastAPIDepends(get_user_session)`. Ruff B008 (`Do not perform function call in argument defaults`) flags shape (b), and shape (a) is a pytest-idiom that won't pass either (still calls Depends in default args). The plan's `<action>` block did not anticipate that Ruff B008 was in the active rule set.
- **Fix:** Use the existing `UserSessionDep` type alias (`Annotated[UserSession, Depends(get_user_session)]`) — the same pattern Phase 3's `app/auth/dependencies.py` exports as `AdminDep`. This is the team-established idiom for sidestepping B008 without `# noqa` comments. Reduced imports accordingly: dropped `from fastapi import Depends as FastAPIDepends` and `from app.auth.user_session import get_user_session`; added `UserSessionDep` to the existing `from app.auth.user_session import (...)` block. Auto-fix `ruff check --fix` then resorted the import block (I001 reformat).
- **Files modified:** `services/backend/tests/test_user_session_cookie.py`
- **Verification:** `ruff check --no-cache tests/test_user_session_cookie.py app/auth/user_session.py` → All checks passed; `pytest tests/test_user_session_cookie.py -v` → 8 passed.
- **Committed in:** `3a0aeef` (Task 2 commit).

---

**Total deviations:** 2 auto-fixed (both Rule-1 lint-correctness bugs against verbatim plan content)
**Impact on plan:** Both fixes are purely lint-cosmetic / pattern-alignment. The plan's substantive contracts (8 tests covering the named cases, all defense-in-depth grep gates present in code, sliding-TTL Set-Cookie reissue verified, no `/api/chatkit/refresh` endpoint introduced) are met exactly. The B008 fix actually *improved* alignment with the team's existing AdminDep idiom — same shape, same place in the import order.

## Issues Encountered

- **InsecureKeyLengthWarning during tests** — PyJWT 2.x warns when the HMAC key is < 32 bytes (the dev placeholder `user-session-secret-change-me` is 29 bytes). 12 warnings during `pytest tests/test_user_session_cookie.py` (one per test/encode call). Not a correctness issue — the production gate refuses to boot with the dev placeholder anyway, so any real prod deployment will rotate to a sufficiently long key. Phase 4 plan 04-09 (env-finalization) or Phase 8 (deployment hardening) is the right place to either bump the dev placeholder length or pytest-filter the warning.
- **`make lint-backend` still fails on `.mypy_cache` permission** (same root cause as plan 04-02's `.ruff_cache` issue — docker bind-mount UID mismatch). Worked around by running `uv run mypy --cache-dir=/tmp/mypy_cache` directly. Same workaround pattern as 04-02; deferred to Phase 8 DEPL-04.

## User Setup Required

None — pure code addition. The settings the new module reads (`user_session_secret`, `user_session_ttl_seconds`, `environment`) were all wired up in plan 04-02; the dev placeholder values in `.env` and `.env.example` are sufficient. No new env vars to add.

## Next Phase Readiness

- **Plan 04-08 (chatkit endpoints) unblocked.** Will consume:
  - `from app.auth.user_session import COOKIE_NAME, UserSessionDep, encode_user_session, set_user_session_cookie`
  - `chatkit_protected_router = APIRouter(dependencies=[Depends(get_user_session)])` for the 4 protected endpoints (POST /, /attachments/{id}/upload, /attachments/{id}/content, plus whatever else is locked).
  - `set_user_session_cookie(response, token)` inline inside the public POST `/api/chatkit/session` handler (the dep does NOT apply to session-creation; the cookie didn't exist yet).
- **Plan 04-09 (env finalization) unblocked.** No more lockstep pressure on USER_SESSION_SECRET — already added to `.env.example` + `.env` in plan 04-02.
- **No regression on Phase 3 admin auth.** `app/auth/jwt.py` and `app/auth/dependencies.py` untouched. `tests/test_jwt.py` and `tests/test_auth_login.py` still pass (verified by full-suite run: 55 passed, 4 skipped).
- **Defense-in-depth grep gates from PATTERNS.md L153-159 all hit in code:**
  - `algorithms=["HS256"]` ✓ (line 119, in `decode_user_session`)
  - `options={"require": ["sub", "user_name", "iat", "exp"]}` ✓ (line 120, in `decode_user_session`)
  - `except (jwt.InvalidTokenError, ValueError):` ✓ (line 176, in `get_user_session`)
  - `samesite="lax"` ✓ (line 147, in `set_user_session_cookie`)
  - `path="/api/chatkit"` ✓ (line 148, in `set_user_session_cookie`)
  - `httponly=True` ✓ (line 145, in `set_user_session_cookie`)
- **Wave 1 next plan: 04-04 (Conversation model + migration).** Independent of this plan's outputs (Wave 1 plans 02/03/04 were planned as parallelizable; this is the second of three).

## Self-Check: PASSED

Verification of claimed commits and files:

- `services/backend/app/auth/user_session.py` — FOUND (190 lines; all 6 grep gates present in code; passes `ruff check --no-cache` and `mypy --strict` clean)
- `services/backend/tests/test_user_session_cookie.py` — FOUND (245 lines; 8 test functions; no `pytest.skip`, no "Wave 0 stub" markers; passes `ruff check --no-cache` clean)
- Commit `e1d2f9a` (Task 1: feat) — FOUND in git log
- Commit `3a0aeef` (Task 2: test) — FOUND in git log
- `pytest tests/test_user_session_cookie.py -v` — 8 passed (matched against the 8 named tests in plan's verify command)
- `make test-backend` (full suite) — 55 passed, 4 skipped (was 47/5 pre-plan; +8 tests, -1 skipped Wave-0 stub; no regressions)
- D-19 regression guard — no `/api/chatkit/refresh` endpoint introduced; no `chatkit.sessions.create` SDK call in user_session.py
- CLAUDE.md compliance — no `passlib`, no `python-jose`, no `Dict[str, Any]` in tool input models (no tool input models in this plan); used PyJWT (locked Phase 3 pin); module is a sibling of `app/auth/jwt.py` (the Allowed-wrappers list permits `AdminAuthService`-shaped helpers, and this is the user-side analog).

---
*Phase: 04-chatkit-integration*
*Completed: 2026-05-03*
