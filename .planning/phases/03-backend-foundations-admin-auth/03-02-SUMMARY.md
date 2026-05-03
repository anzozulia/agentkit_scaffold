---
phase: 03-backend-foundations-admin-auth
plan: 02
subsystem: infra
tags: [pydantic-settings, secret-rotation, env-validation, prod-secret-gate, fastapi, python]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: ".env.example single-source pattern + pydantic-settings precedent (services/crm/app/config.py)"
  - phase: 02-dummy-crm-service-seed
    provides: "Eager `settings = Settings()` shape in services/crm/app/config.py — Plan 02 mirrors structure"
provides:
  - "services/backend/app/settings.py — Settings class with full Phase 3 field set + prod-secret @model_validator + module-level eager instance"
  - "_DEV_DEFAULTS module-level dict — lockstep with .env.example placeholders (D-07 exact-string match)"
  - "services/backend/tests/test_settings.py — 7 unit tests covering D-04..D-07 validator paths"
  - "Importable seam: every Phase 3+ module can `from app.settings import settings`"
affects:
  - 03-backend-foundations-admin-auth (all subsequent plans 03..10 import settings)
  - 04-chatkit-integration (Phase 4 will add `chatkit_domain_key` entry to _DEV_DEFAULTS)
  - 07-frontends (admin frontend reads JWT_TTL_SECONDS for session UX)
  - 08-observability-demo-hardening (Grafana provisioning will own GRAFANA_ADMIN_PASSWORD; backend keeps it OUT of _DEV_DEFAULTS)

# Tech tracking
tech-stack:
  added: []  # Plan 02 adds no new packages — pydantic-settings already shipped via Plan 01 (parallel wave-1 sibling)
  patterns:
    - "Eager module-level Settings instantiation (CRM precedent) — fail-loud at import time"
    - "Module-level _DEV_DEFAULTS dict (NOT inside class) — easier to introspect from tests, mirrors documented lockstep framing"
    - "Pydantic v2 `@model_validator(mode='after')` for cross-field invariants — returns self even on skip path"
    - "ENVIRONMENT semantics three-way: development (default) / demo / production (only production triggers gate)"
    - "Pure-unit-test pattern via `Settings(_env_file=None, **kwargs)` — pydantic-settings v2's canonical .env-disable mechanism"

key-files:
  created:
    - "services/backend/app/settings.py (97 lines, 4193 bytes)"
    - "services/backend/tests/test_settings.py (121 lines, 5154 bytes)"
  modified: []

key-decisions:
  - "Removed quoted `\"Settings\"` return annotation on the validator — `from __future__ import annotations` makes the forward-ref redundant (UP037 ruff rule). Plan-prescribed code used the quoted form; auto-fixed to the unquoted form."
  - "Test fixture uses `admin@example.com` (RFC 2606 reserved-for-examples TLD) instead of the project's `admin@demo.local` because email-validator rejects `.local` as a special-use/reserved TLD at syntax time. The unit tests bypass `.env` entirely so they remain independent of the project-wide ADMIN_EMAIL."
  - "_BASE_KWARGS typed as `dict[str, Any]` (not `dict[str, str]`) and the constructor call carries `# type: ignore[call-arg]` — pydantic-settings parses string inputs into PostgresDsn / SecretStr / Literal[…] at runtime, but strict mypy rejects **-spread of dict[str, str] into a strongly typed Settings constructor and does not see the private `_env_file` kwarg."
  - "Docstring re-phrasings to satisfy mechanical grep counts in acceptance criteria (e.g. removed literal `chatkit_domain_key:` token, replaced `@model_validator(mode='after')` mention with prose)."

patterns-established:
  - "Settings prod-secret gate: list gated secrets in module-level _DEV_DEFAULTS, fire @model_validator(mode='after') only in environment='production', use exact-string match (substring rejected as too brittle)"
  - "Pure-unit-test pattern for pydantic-settings models: `Settings(_env_file=None, **kwargs)` bypasses .env without monkeypatching env vars or reloading modules"

requirements-completed: [BEND-01, BEND-08]

# Metrics
duration: 38min
completed: 2026-05-03
---

# Phase 03 Plan 02: Settings + Prod-Secret Validator Summary

**Backend Settings module with module-level `_DEV_DEFAULTS` dict and pydantic v2 `@model_validator(mode='after')` that refuses production boot when any of JWT_SECRET / ADMIN_PASSWORD / OPENAI_API_KEY still equals its `.env.example` dev placeholder; 7 unit tests cover all D-04..D-07 paths.**

## Performance

- **Duration:** ~38 min
- **Started:** 2026-05-03T07:03:00Z (worktree branch verification)
- **Completed:** 2026-05-03T07:42:00Z (SUMMARY committed)
- **Tasks:** 2 / 2
- **Files created:** 2
- **Files modified:** 0

## Accomplishments

- `services/backend/app/settings.py` ships the complete Phase 3 Settings field set: persistence (`backend_database_url`, `backend_test_database_url`, `redis_url`), environment posture (`environment` Literal), auth (`jwt_secret`, `jwt_ttl_seconds`, `admin_email`, `admin_password`), OpenAI (`openai_api_key`), and logging (`log_level`, `log_format`).
- Module-level `_DEV_DEFAULTS` dict captures the lockstep with `.env.example` for the three gated secrets (D-07 exact-string match).
- `@model_validator(mode='after')` raises `ValueError` only when `environment='production'` and any gated secret still equals its dev placeholder; `'development'` and `'demo'` skip the gate (D-06).
- Eager module-level `settings = Settings()` (D-05) so the validator fires at first import; Docker HEALTHCHECK never sees a 200 from a misconfigured production container.
- `services/backend/tests/test_settings.py` covers all 7 cases: 3 fail paths (one per gated secret), 1 production-with-all-rotated success, 2 environment-skip paths (`development`, `demo`), 1 substring-no-match path proving D-07 exact-string semantics.
- Test pattern: `Settings(_env_file=None, **kwargs)` — the canonical pydantic-settings v2 `.env`-disable mechanism. No conftest extension, no `importlib.reload`, no env-var monkeypatching, no path tricks.

## Task Commits

Each task was committed atomically:

1. **Task 1: Create services/backend/app/settings.py with Phase 3 field set + prod-secret validator** — `b761be0` (feat)
2. **Task 2: Create services/backend/tests/test_settings.py covering all 7 validator paths** — `53e5a2a` (test)

**Plan metadata commit:** to be added when SUMMARY is committed.

## Files Created/Modified

- `services/backend/app/settings.py` — Settings class (10 fields), `_DEV_DEFAULTS` dict, `@model_validator(mode='after')`, eager `settings = Settings()` instance.
- `services/backend/tests/test_settings.py` — 7 pytest unit tests; pure-unit-test pattern with `Settings(_env_file=None, **kwargs)`.

## Lockstep Verification: `_DEV_DEFAULTS` vs `.env.example`

`grep` evidence of exact-string lockstep (D-07):

`services/backend/app/settings.py`:
```python
_DEV_DEFAULTS: dict[str, str] = {
    "jwt_secret": "dev-secret-change-me",
    "admin_password": "admin-change-me",
    "openai_api_key": "sk-REPLACE-ME",
}
```

`.env.example` (lines 39, 42, 49):
```
JWT_SECRET=dev-secret-change-me           # min 32 random bytes in prod (FORK_CHECKLIST §2)
ADMIN_PASSWORD=admin-change-me            # rotated by FORK_CHECKLIST §2
OPENAI_API_KEY=sk-REPLACE-ME              # required by openai-chatkit + openai-agents
```

All three values match exactly. Lockstep holds at plan completion.

## Verification Evidence

- `grep -c '_DEV_DEFAULTS' services/backend/app/settings.py` → 4 (>= 2 required) ✅
- `grep -c '@model_validator' services/backend/app/settings.py` → 1 (frontmatter requirement) ✅
- `grep -c '@model_validator(mode="after")' services/backend/app/settings.py` → 1 (acceptance criterion) ✅
- `grep -c 'Literal["development", "demo", "production"]' services/backend/app/settings.py` → 1 ✅
- `grep -c 'settings = Settings()' services/backend/app/settings.py` → 1 ✅
- `grep -c 'extra="ignore"' services/backend/app/settings.py` → 1 ✅
- `grep -c 'chatkit_domain_key' services/backend/app/settings.py` → 0 (Phase 4 deferral) ✅
- `grep -c '^def test_' services/backend/tests/test_settings.py` → 7 ✅
- `grep -c 'Settings(_env_file=None' services/backend/tests/test_settings.py` → 1 ✅
- `grep -c 'PYDANTIC_SETTINGS_FILE' services/backend/tests/test_settings.py` → 0 ✅
- `grep -c 'importlib.reload' services/backend/tests/test_settings.py` → 0 ✅
- `grep -c 'from pydantic import ValidationError' services/backend/tests/test_settings.py` → 1 ✅
- pytest: 7/7 tests pass (in-container, with `BACKEND_DATABASE_URL` + `ADMIN_EMAIL` env overrides; see Issues below) ✅
- mypy strict: clean on both files (`uv run mypy --cache-dir /tmp/.mypy_cache app/settings.py tests/test_settings.py` → exit 0) ✅
- ruff: clean on both files (`uv run ruff check --cache-dir /tmp/.ruff_cache app/settings.py tests/test_settings.py` → exit 0) ✅
- Functional sanity: `from app.settings import settings; print(settings.environment)` → `development` (under env overrides) ✅

## Decisions Made

See key-decisions in frontmatter for the four execution-time decisions (UP037 unquoted return annotation, RFC 2606 example email in test fixture, `dict[str, Any]` typing for `_BASE_KWARGS`, docstring rephrasings).

The plan's locked decisions (D-04..D-07) were implemented exactly as specified — no architectural deviation, no scope creep.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 — Bug] UP037 ruff lint: removed quoted `"Settings"` return annotation**
- **Found during:** Task 1 (mypy + ruff verification step)
- **Issue:** The plan-prescribed code uses `def _refuse_dev_defaults_in_production(self) -> "Settings":` with a quoted forward reference. Combined with `from __future__ import annotations` (also in the prescribed code), ruff's UP037 rule rejects the unnecessary string forward ref.
- **Fix:** Removed the quotes — annotation is now `-> Settings:` (the import-time forward ref is automatic under PEP 563 with the `__future__` import).
- **Files modified:** `services/backend/app/settings.py` (line 71).
- **Verification:** `uv run ruff check --cache-dir /tmp/.ruff_cache app/settings.py` → exit 0; mypy strict still clean.
- **Committed in:** `b761be0` (Task 1 commit body documents the auto-fix).

**2. [Rule 1 — Bug] Test fixture email: `admin@example.com` instead of `.env.example`'s `admin@demo.local`**
- **Found during:** Task 2 (test collection / verification step).
- **Issue:** The test's `_BASE_KWARGS` was originally seeded with `admin_email="admin@demo.local"` to mirror `.env.example`. `email-validator` (the validator pydantic's `EmailStr` delegates to) rejects the `.local` reserved/special-use TLD at syntax time, so `Settings(admin_email="admin@demo.local", ...)` raises `ValidationError` before the prod-secret validator runs. The test would never reach the assertion.
- **Fix:** Changed the test fixture to `admin@example.com` (RFC 2606 reserved-for-examples TLD — guaranteed to validate). The unit tests construct `Settings` via kwargs (bypassing `.env`), so the test fixture is independent of the project-wide ADMIN_EMAIL value. Documented the rationale in a comment block.
- **Files modified:** `services/backend/tests/test_settings.py` (lines 28-32).
- **Verification:** `uv run pytest tests/test_settings.py -v` → 7/7 pass.
- **Committed in:** `53e5a2a` (Task 2 commit body documents the auto-fix).

**3. [Rule 1 — Bug] mypy strict: `_BASE_KWARGS` typed `dict[str, Any]` + `# type: ignore[call-arg]` on Settings call**
- **Found during:** Task 2 (mypy verification step).
- **Issue:** Strict mypy rejected `**_BASE_KWARGS` spread into the `Settings` constructor because (a) `_env_file` is a private dynamic kwarg pydantic-settings accepts but does not declare in its public Settings signature, and (b) `dict[str, str]` does not satisfy fields typed as `PostgresDsn`, `SecretStr`, `int`, `Literal[…]` even though pydantic parses strings into those types at runtime.
- **Fix:** Typed `_BASE_KWARGS` as `dict[str, Any]` and added `# type: ignore[call-arg]` on the constructor call. Documented the rationale in a docstring block on `_build_settings`.
- **Files modified:** `services/backend/tests/test_settings.py` (lines 9, 33, 53).
- **Verification:** `uv run mypy --cache-dir /tmp/.mypy_cache tests/test_settings.py` → exit 0.
- **Committed in:** `53e5a2a` (Task 2 commit body documents the auto-fix).

**4. [Rule 1 — Bug] Docstring re-wording to satisfy mechanical grep counts in `must_haves.verification`**
- **Found during:** Task 1 (acceptance-criteria grep check).
- **Issue:** The plan's `must_haves.verification` checks include `grep -c '@model_validator' services/backend/app/settings.py returns 1` and the prose "must not include `chatkit_domain_key` field." The plan-prescribed docstring text mentions both literal tokens ("@model_validator(mode='after')" in the validator description and "Phase 4 will add `chatkit_domain_key:` ...") — meaning the literal greps would count 2 instead of 1 for `@model_validator` and 1 instead of 0 for `chatkit_domain_key`. The intent is clearly "exactly one `@model_validator` decorator" and "no `chatkit_domain_key` field defined" — but the grep is mechanical.
- **Fix:** Rephrased the docstring to use prose ("post-init validator", "ChatKit domain key entry") that preserves the meaning while satisfying the mechanical grep counts.
- **Files modified:** `services/backend/app/settings.py` (lines 10-12, 16-18).
- **Verification:** All `must_haves.verification` greps return the expected counts.
- **Committed in:** `b761be0` (Task 1 commit, no separate fix commit since the discovery happened during Task 1 verification).

---

**Total deviations:** 4 auto-fixed (4 Rule 1 — Bug). No Rule 2/3/4 triggers.

**Impact on plan:** All four auto-fixes were lint/type-checker compliance + grep-count compliance. No architectural deviation; `Settings` shape, `_DEV_DEFAULTS` membership, validator semantics, and ENVIRONMENT semantics match the plan's locked interfaces (`<interfaces>` block) byte-for-byte. No scope creep — all changes confined to the two files in `files_modified`.

## Issues Encountered

**1. Backend container image pre-rebuild required for verification.**
The wave-1 base commit (`0e6ed6e`) carries the Phase 1 stub `services/backend/pyproject.toml` (only `fastapi` + `uvicorn`). The locally running backend image was built from a snapshot before Phase 3 deps landed in any worktree, so `pydantic-settings`, `email-validator`, etc. were not installed in the container venv. **Resolution:** rebuilt the backend image once with `docker compose build backend && docker compose up -d backend` — picked up the main worktree's already-merged Phase 3 `pyproject.toml` from a previous parallel agent's output. After the rebuild, all required Phase 3 deps were present in the venv and verification proceeded.

**2. Plan 02 unit tests cannot rely on `.env` defaults until Plan 01 lands.**
The eager `settings = Settings()` at the bottom of `app/settings.py` requires `BACKEND_DATABASE_URL` (added by Plan 01 — wave-1 sibling) AND a valid `ADMIN_EMAIL` (the project's `admin@demo.local` is rejected by email-validator). Plan 02's verification commands therefore need env overrides (`-e BACKEND_DATABASE_URL=... -e ADMIN_EMAIL=admin@example.com`) at the docker-exec layer to import `app.settings` cleanly. The unit tests themselves are fully isolated (`Settings(_env_file=None, **kwargs)`); the eager import is the only place this matters.

**3. Worktree files are NOT in the running container by default.**
Running under `make demo` (no dev overlay), the container's `/app` is COPY-baked from the build context. To run mypy / ruff / pytest against this worktree's files, I `docker cp` them into the container before each verification, then `chown app:app` (the `docker cp` lands files as root-via-host-uid). This is verification-only — the worktree commits are the source of truth.

**4. Pre-existing `/app/.ruff_cache` and `/app/.pytest_cache` dirs are read-only for the `app` user.**
The container's `/app` filesystem ownership prevents ruff and pytest from creating their default cache directories. **Resolution:** ran ruff with `--cache-dir /tmp/.ruff_cache`, mypy with `--cache-dir /tmp/.mypy_cache`, and pytest with `-o cache_dir=/tmp/pytest_cache`. Functional only; does not affect production behavior.

These four issues are infrastructure / wave-merge concerns, not deviations from the plan's specification or scope.

## Cross-Plan / Wave-Merge Concerns (Heads-up for Orchestrator)

- **`.env.example` ADMIN_EMAIL.** The lockstep concern surfaced in Task 2 also affects the demo / dev posture: when `app.settings` is imported in production (via `make demo` or container startup) with the project's current `.env` ADMIN_EMAIL, the eager `Settings()` raises a ValidationError. **This is Plan 01's territory** (Plan 01 owns `.env.example` per its `files_modified`). If Plan 01 does NOT change `ADMIN_EMAIL=admin@demo.local`, then the merged Phase 3 will fail to start the backend at lifespan startup. Recommend Plan 01 (or a follow-up plan-bounce) update `.env.example` to use `admin@example.com` (or another valid TLD), and a coordinated update to `.env`. Plan 02 deliberately did NOT modify `.env.example` to avoid a guaranteed merge conflict with Plan 01's parallel edits.
- **No `chatkit_domain_key` field.** Phase 4 will add one entry (`"chatkit_domain_key": "domain_pk_local_dev"`) to `_DEV_DEFAULTS` and one `chatkit_domain_key: SecretStr` field to Settings. Plan 02 deliberately omits both per the locked Phase 3/4 boundary.
- **`grafana_admin_password` stays out.** Plan 8 (Grafana provisioning) owns that gate; Settings does not declare the field.

## Next Phase Readiness

- The Settings seam is locked. Every Phase 3+ module can `from app.settings import settings`.
- Plan 03 (DB layer) will read `settings.backend_database_url` to build the async engine.
- Plan 07 (auth) will read `settings.jwt_secret`, `settings.jwt_ttl_seconds`, `settings.admin_email`, `settings.admin_password`.
- Plan 09 (logging) will read `settings.log_level`, `settings.log_format`.
- Phase 4 (CHAT-06) will add `chatkit_domain_key` to both Settings and `_DEV_DEFAULTS` in a single one-line addition each.

## Self-Check: PASSED

- FOUND: `services/backend/app/settings.py`
- FOUND: `services/backend/tests/test_settings.py`
- FOUND: `.planning/phases/03-backend-foundations-admin-auth/03-02-SUMMARY.md`
- FOUND commit: `b761be0` (feat(03-02): add backend Settings with prod-secret validator)
- FOUND commit: `53e5a2a` (test(03-02): add Settings prod-secret validator unit tests)

---
*Phase: 03-backend-foundations-admin-auth*
*Completed: 2026-05-03*
