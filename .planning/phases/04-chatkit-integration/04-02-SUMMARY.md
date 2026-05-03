---
phase: 04-chatkit-integration
plan: 02
subsystem: config

tags: [pydantic-settings, secret-rotation, prod-gate, fork-checklist, chatkit-domain-key, user-session-secret, settings, env-validation, wave-1]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: Settings class + _DEV_DEFAULTS dict + @model_validator prod-gate (D-04..D-07); `_BASE_KWARGS` test pattern with `_env_file=None`; pydantic-settings v2 integration
  - phase: 04-chatkit-integration
    provides: Wave-0 stub at services/backend/tests/test_settings_chatkit.py (plan 04-01 Task 3 created the empty placeholder; this plan fills it)
provides:
  - 5 new Settings fields (2 SecretStr required, 3 typed defaults: int, list[str], str, int)
  - 2 new _DEV_DEFAULTS entries (chatkit_domain_key, user_session_secret) — production-startup gate now covers 5 keys
  - 1 new @field_validator (frontend_origins CSV → list parsing; mode='before')
  - 4 new test cases in tests/test_settings_chatkit.py (2 prod-gate failures + 1 prod-success + 1 dev-skip)
  - Phase-3 test_settings.py _BASE_KWARGS extended for cross-suite consistency (regression-fix)
  - settings.user_session_secret + settings.user_session_ttl_seconds → consumed by 04-03 (UserSessionService)
  - settings.frontend_origins → consumed by 04-09 (CORSMiddleware)
  - settings.max_attachment_bytes → consumed by 04-06 (AttachmentStoreImpl)
  - settings.echo_stub_model → consumed by 04-07 (echo Agent stub)
affects: [04-03, 04-06, 04-07, 04-08, 04-09]

# Tech tracking
tech-stack:
  added: []  # No new libraries — pure extension of pydantic + pydantic-settings already pinned in Phase 1
  patterns:
    - "pydantic field_validator(mode='before') for env-driven CSV → list[str] parsing — first use in this codebase"
    - "_DEV_DEFAULTS dict-driven prod-gate forward-extensibility validated end-to-end (Phase 3 designed it; Phase 4 is the first consumer)"

key-files:
  created: []
  modified:
    - services/backend/app/settings.py (+22 lines: 5 fields + field_validator + 2 dict entries + import + docstring)
    - services/backend/tests/test_settings_chatkit.py (Wave-0 stub replaced with 110-line test file: 4 tests + _BASE_KWARGS + helper)
    - services/backend/tests/test_settings.py (Phase 3 file: _BASE_KWARGS gains 2 keys; 2 prod-success tests rotate them — regression-fix)
    - .env.example (+1 line: USER_SESSION_SECRET=user-session-secret-change-me; lockstep with _DEV_DEFAULTS per D-07)
    - .env (host file, gitignored: same +1 line so backend container can boot after recreate)

key-decisions:
  - "Added USER_SESSION_SECRET to .env.example + .env in this plan rather than waiting for plan 04-09 Task 3. Rule 3 blocking: Settings module loads at import time, so the moment a required SecretStr field is added without an env-var source, the backend container's `from app.settings import settings` fails — and so does every test (since pytest also imports the module). The _DEV_DEFAULTS lockstep with .env.example placeholders (D-07) is preserved exactly; plan 04-09 Task 3 will be a no-op for this entry but the rest of its env-var work stands."
  - "Updated Phase-3 test_settings.py _BASE_KWARGS + 2 prod-success tests to also rotate the new keys. Rule 3 blocking: pydantic-settings reads from os.environ unconditionally even when `_env_file=None` is passed, so once the backend container had USER_SESSION_SECRET=user-session-secret-change-me in os.environ, the Phase-3 prod-rotation tests started tripping the new gate via env-var injection. Fix preserves the test's intent (Phase-3 fields rotated) and adds parallel rotations for the 2 new gated keys."
  - "Recreated the backend container with `docker compose up -d backend` rather than just `restart`. docker compose restart re-runs the container's CMD but does NOT re-read `env_file: .env` — only `up` (or recreate) does that. After my .env edit, restart did NOT inject USER_SESSION_SECRET; up -d did."
  - "Shortened 2 docstring/comment lines to satisfy E501 (max 100 cols) — Ruff fix on Task 1 lines as part of Task 2 commit. Pre-existing make lint-backend target fails to run because of an in-container .ruff_cache permission issue (orthogonal infra problem, NOT introduced by this plan); ran ruff with --no-cache directly to verify."

patterns-established:
  - "Wave-0 stub → real-tests transition: replace the entire file content with Write tool (preserves git history as a single rename-equivalent), keep the same module docstring intent (CHAT-* requirement reference), keep the same import surface, expand _BASE_KWARGS over the existing Phase-N pattern."
  - "Cross-suite _BASE_KWARGS lockstep: when a new gated key is added to _DEV_DEFAULTS, ALL test files that construct Settings() must include it in their _BASE_KWARGS (even Phase-3's test_settings.py) because pydantic-settings reads os.environ regardless of `_env_file=None`. Document this in the ChatKit test file's _BASE_KWARGS comment so future plans don't repeat the regression."

requirements-completed: [CHAT-06]

# Metrics
duration: 6min
completed: 2026-05-03
---

# Phase 4 Plan 02: Settings Extension for ChatKit (CHAT-06) Summary

**Backend Settings extended with 5 new fields + 2 new _DEV_DEFAULTS entries — production-startup gate now refuses to boot if `CHATKIT_DOMAIN_KEY` or `USER_SESSION_SECRET` are still at their dev placeholders, with 4 new pytest cases proving it.**

## Performance

- **Duration:** ~6 min
- **Started:** 2026-05-03T19:38:49Z
- **Completed:** 2026-05-03T19:44:40Z
- **Tasks:** 2 of 2
- **Files modified:** 4 tracked + 1 gitignored (.env)

## Accomplishments

- `_DEV_DEFAULTS` dict in `services/backend/app/settings.py` extended from 3 entries to 5 — adds `chatkit_domain_key` → `domain_pk_local_dev` (CHAT-06 / SC4) and `user_session_secret` → `user-session-secret-change-me` (D-03 / D-12). The `@model_validator(mode='after')` body is byte-for-byte unchanged (it iterates `_DEV_DEFAULTS.items()` so adding entries is sufficient).
- `Settings` class gains 6 new attributes: `chatkit_domain_key: SecretStr` (required, gated), `user_session_secret: SecretStr` (required, gated), `user_session_ttl_seconds: int = 3600` (D-04), `frontend_origins: list[str] = ["http://localhost:5173"]` (D-10, CSV-parsed), `echo_stub_model: str = "gpt-5.4-mini"` (D-09), `max_attachment_bytes: int = 26_214_400` (D-08).
- New `@field_validator("frontend_origins", mode="before")` parses comma-separated env values into `list[str]`, passing list defaults through unchanged. First use of `field_validator(mode='before')` in this codebase.
- `tests/test_settings_chatkit.py` Wave-0 stub replaced with 4 real test cases — 2 prod-gate ValidationError tests, 1 prod-success test exercising all 5 rotated keys + asserting the 4 new defaults (3600 / 25MB / "gpt-5.4-mini" / `["http://localhost:5173"]`), 1 dev-skip test.
- 11/11 settings tests pass (4 Phase 4 + 7 Phase 3); full backend test suite: **47 passed, 5 skipped** (up from baseline 43 passed, 6 skipped — the 5 Wave-0 stubs minus the now-populated test_settings_chatkit.py).

## Task Commits

Each task was committed atomically:

1. **Task 1: Extend services/backend/app/settings.py with Phase 4 fields, _DEV_DEFAULTS entries, and field_validator** — `5f4dad0` (feat)
2. **Task 2: Replace test_settings_chatkit.py stub with 4 real tests + extend _BASE_KWARGS** — `a3871a1` (test; also includes Ruff E501 fix on a Task-1 line)

(Plan-metadata commit will be added in the final-commit step covering this SUMMARY.md, STATE.md, and ROADMAP.md.)

## Files Created/Modified

- `services/backend/app/settings.py` — module docstring updated (no longer says "Phase 4 will add"), `from pydantic import …, field_validator, model_validator` (added `field_validator`), `_DEV_DEFAULTS` grows from 3 to 5 entries, new ChatKit field block (6 attrs + 1 validator) inserted between Logging block and `@model_validator(mode='after')`. Net +22 lines.
- `services/backend/tests/test_settings_chatkit.py` — full rewrite: Wave-0 `pytest.skip(...)` stub replaced with 4 real test cases, an extended `_BASE_KWARGS` containing both new gated keys at dev placeholders, and a `_build_settings(**overrides)` helper mirroring Phase 3's pattern.
- `services/backend/tests/test_settings.py` — `_BASE_KWARGS` gains the 2 new keys at dev placeholders (so dev-environment tests still construct cleanly); `test_production_with_all_rotated_succeeds` and `test_production_with_partial_substring_match_succeeds` now also rotate the 2 new keys (regression-fix; see Deviations).
- `.env.example` — `USER_SESSION_SECRET=user-session-secret-change-me` added under the `[Phase 4]` block, immediately after `CHATKIT_DOMAIN_KEY`. Lockstep with `_DEV_DEFAULTS` per D-07 exact-string match.
- `.env` (gitignored) — same line added so the running backend container can pick up the env var via `docker compose up -d backend` (recreate); without this, `from app.settings import settings` fails at module load with `Field required user_session_secret`.

## Decisions Made

- **USER_SESSION_SECRET landed in this plan, not 04-09 Task 3** — Settings construction at import time is a hard gate. The plan's `<key_links>` section flagged the lockstep requirement; this plan fulfills it because waiting would brick every test in the suite.
- **Phase 3's test_settings.py touched** — pydantic-settings reads os.environ even with `_env_file=None`, so adding the 2 dev-default env vars to the running container's environment is enough to trip Phase 3's prod-rotation tests via env-injection. Adding the 2 new keys to Phase 3's `_BASE_KWARGS` + rotating them in the 2 prod-success tests preserves test intent and fixes the regression. This is the most surgical fix; the alternative (clearing os.environ keys in `_build_settings`) would have invasive ripple effects on other test files.
- **Container recreate, not restart** — `docker compose restart` does NOT re-read `env_file:` declarations; only `up` (or `up --force-recreate`) does. Spent one round-trip discovering this; documented for future plan executors who edit `.env` and need the change to land in a running service.
- **Lint-backend target works around** — `make lint-backend` fails inside the backend container due to `.ruff_cache` permission denial (a pre-existing infra issue, not introduced by this plan). Verified with `docker compose exec -T backend uv run ruff check --no-cache <files>` which is functionally equivalent for this plan's scope. `deferred-items.md` for the phase should track this for Phase 8 hardening.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 — Blocking] Added USER_SESSION_SECRET to .env.example + .env**
- **Found during:** Task 1 verification (`docker compose exec -T backend uv run python -c 'from app.settings import …'`)
- **Issue:** The plan's `<key_links>` section names `services/backend/app/settings.py _DEV_DEFAULTS → .env.example placeholder strings` as a lockstep edit per D-07 ("exact-string match per D-07; lockstep edits required"). The plan body, however, did not include an explicit edit to `.env.example` (it noted line 51 already had `CHATKIT_DOMAIN_KEY` and that 04-09 Task 3 would add `USER_SESSION_SECRET`). With the new `user_session_secret: SecretStr` declared in Settings, the running backend container's `from app.settings import settings` immediately failed with `pydantic_core._pydantic_core.ValidationError: user_session_secret Field required` because the env var didn't exist. Every subsequent test invocation also failed at import.
- **Fix:** Added `USER_SESSION_SECRET=user-session-secret-change-me  # D-03 — separate from JWT_SECRET; rotated per FORK_CHECKLIST §2` to both `.env.example` (line 51, immediately after `CHATKIT_DOMAIN_KEY`) and `.env` (line 51, gitignored). Recreated the backend container with `docker compose up -d backend` to re-read `env_file:`.
- **Files modified:** `.env.example`, `.env` (gitignored)
- **Verification:** `docker compose exec -T backend env | grep USER_SESSION_SECRET` → `USER_SESSION_SECRET=user-session-secret-change-me`. Settings construction succeeds: `docker compose exec -T backend uv run python -c "from app.settings import settings; print(settings.user_session_secret.get_secret_value())"` → `user-session-secret-change-me`.
- **Committed in:** `5f4dad0` (Task 1 commit)
- **Forward impact:** Plan 04-09 Task 3 will be a no-op for this entry; the rest of its env-var work (`MAX_ATTACHMENT_BYTES`, `FRONTEND_ORIGINS`, etc., if any) stands unaffected.

**2. [Rule 3 — Blocking] Updated Phase-3 test_settings.py _BASE_KWARGS + 2 prod-success tests**
- **Found during:** Task 1 verification (running `pytest tests/test_settings.py` after the new dict entries landed)
- **Issue:** pydantic-settings reads from `os.environ` unconditionally even when `_env_file=None` is passed at instantiation. The backend container's `os.environ` now contains `CHATKIT_DOMAIN_KEY=domain_pk_local_dev` and `USER_SESSION_SECRET=user-session-secret-change-me` (both injected from `.env`). Phase 3's `test_production_with_all_rotated_succeeds` and `test_production_with_partial_substring_match_succeeds` rotate ALL 3 Phase-3-gated keys but did not know about the 2 new ones — so the new prod-gate fires on these env-injected dev defaults and the tests fail with `ValidationError: Refusing to start: ENVIRONMENT=production with dev defaults still set for: CHATKIT_DOMAIN_KEY, USER_SESSION_SECRET`. The plan's success criteria explicitly requires "No regression on Phase 3's test_settings.py (7 existing tests still pass)."
- **Fix:** (a) Extended `_BASE_KWARGS` with `chatkit_domain_key: "domain_pk_local_dev"` and `user_session_secret: "user-session-secret-change-me"` so dev-environment tests still construct cleanly. (b) Updated `test_production_with_all_rotated_succeeds` and `test_production_with_partial_substring_match_succeeds` to also override the 2 new keys with rotated values. The rotated values for `user_session_secret` in `test_production_with_partial_substring_match_succeeds` deliberately contains the substring "change-me" to also exercise D-07's exact-vs-substring distinction for the new key.
- **Files modified:** `services/backend/tests/test_settings.py`
- **Verification:** `pytest tests/test_settings.py -v` → 7 passed (no regression).
- **Committed in:** `5f4dad0` (Task 1 commit; bundled with the Settings change because Settings + Phase-3 test fix are inseparable — the regression cannot exist without the Settings change, and Settings cannot pass tests without the regression fix)

**3. [Rule 1 — Bug] Shortened 2 lines to satisfy E501 (max 100 cols)**
- **Found during:** Task 2 verification (running `ruff check --no-cache` after writing the new test file)
- **Issue:** Ruff reported E501 on (a) `services/backend/app/settings.py` line 80: `echo_stub_model: str = "gpt-5.4-mini"  # D-09 — Phase 4 echo Agent; Phase 5 deletes (admin DB-driven)` was 105 cols; (b) `services/backend/tests/test_settings_chatkit.py` line 66: docstring `"""ENVIRONMENT=production + user_session_secret still 'user-session-secret-change-me' → fail loud.` was 102 cols. The plan body specified both lines verbatim, so this is a planner-supplied line-length issue that surfaced on Ruff invocation.
- **Fix:** Shortened settings.py inline comment to `# D-09 — Phase 4 echo; Phase 5 deletes (admin DB-driven)` (97 cols). Shortened test docstring first line to `"""ENVIRONMENT=production + dev user_session_secret value → fail loud.` (74 cols). The substantive D-12 + D-03 explanation remains in the docstring's body. The settings.py comment still names the decision ID + intent.
- **Files modified:** `services/backend/app/settings.py`, `services/backend/tests/test_settings_chatkit.py`
- **Verification:** `docker compose exec -T backend uv run ruff check --no-cache app/settings.py tests/test_settings.py tests/test_settings_chatkit.py` → `All checks passed!`. All 11 settings tests still pass.
- **Committed in:** `a3871a1` (Task 2 commit; bundled because both lines were authored in the same Task 1 / Task 2 file edits and the fix is purely cosmetic)

---

**Total deviations:** 3 auto-fixed (2 Rule-3 blocking, 1 Rule-1 lint)
**Impact on plan:** All three were strict correctness fixes inside the plan's intended scope. The 2 Rule-3 blockers address gaps where the plan's `<action>` body did not include necessary lockstep edits (env-file + Phase-3 test) that the plan's own success criteria + `<key_links>` demanded. The Rule-1 fix is purely Ruff-cosmetic on lines the plan specified verbatim. No scope creep — the plan's intent (extend Settings with 5 fields + 2 dict entries, replace Wave-0 stub with 4 real tests, keep `@model_validator` body untouched) is met exactly.

## Issues Encountered

- **`docker compose restart` does NOT re-read `env_file:`** — discovered when restarting the backend after `.env` edit didn't inject `USER_SESSION_SECRET`. Resolved by `docker compose up -d backend` which forces container recreation. This is a docker-compose semantics fact (not a bug); documenting here for future plan executors.
- **`make lint-backend` fails on `.ruff_cache` permission inside the backend container** — pre-existing infra issue (Phase 1 / Phase 8 territory). The container's `/app/.ruff_cache` directory is owned by a different UID than the in-container user (likely root-owned bind mount vs. uv-installed-as-non-root scenario). Worked around by running `ruff check --no-cache` directly. NOT a deviation since it pre-dates this plan; flag for Phase 8 docker-hardening (DEPL-04 cluster).

## User Setup Required

None — all changes are local (Settings + tests + .env additions). The new `.env` line is at the dev default placeholder; FORK_CHECKLIST §2 already documents the rotation step for fork consumers.

## Next Phase Readiness

- **Wave 1 sibling plans 04-03 + 04-04 unblocked.** Plan 04-03 consumes `settings.user_session_secret.get_secret_value()` + `settings.user_session_ttl_seconds` in the user-session cookie codec. Plan 04-04 (Conversation model + migration) does not consume any of this plan's settings but Wave 1 is otherwise independent.
- **Wave 2 plans 04-06 + 04-07 unblocked w.r.t. Settings.** Plan 04-06 reads `settings.max_attachment_bytes` (25 MB cap) for `AttachmentStoreImpl`; plan 04-07 reads `settings.echo_stub_model` for the Phase-4 echo Agent stub.
- **Wave 3 plan 04-09 unblocked w.r.t. CORS.** Reads `settings.frontend_origins` for `CORSMiddleware`. Note: 04-09 Task 3 originally planned to add `USER_SESSION_SECRET` to `.env.example`; that line is already present after this plan, so 04-09 Task 3 should skip that edit (or re-verify and no-op).
- **Phase 3 test suite preserved:** `make test-backend` reports 47 passed + 5 skipped (was 43 passed + 6 skipped pre-plan; +4 new tests, -1 skipped Wave-0 stub). No regressions.
- **Production-startup gate now covers 5 keys:** `JWT_SECRET`, `ADMIN_PASSWORD`, `OPENAI_API_KEY`, `CHATKIT_DOMAIN_KEY`, `USER_SESSION_SECRET`. Plans 04-08 (admin secret rotation policy in FORK_CHECKLIST) + 04-11 (final pre-flight check) should reference this 5-key list.

## Self-Check: PASSED

Verification of claimed commits and files:

- `services/backend/app/settings.py` — FOUND (124 lines; 5 new fields, 2 new _DEV_DEFAULTS entries, field_validator imported, @model_validator body unchanged)
- `services/backend/tests/test_settings_chatkit.py` — FOUND (110 lines; 4 test functions, no `pytest.skip`, no "Wave 0 stub" string)
- `services/backend/tests/test_settings.py` — FOUND (modified; _BASE_KWARGS has 2 new keys; 2 prod-success tests rotate them)
- `.env.example` — FOUND (USER_SESSION_SECRET line on 51)
- `.env` — FOUND (gitignored; USER_SESSION_SECRET line on 51)
- Commit `5f4dad0` (Task 1: feat) — FOUND in git log
- Commit `a3871a1` (Task 2: test) — FOUND in git log
- `pytest tests/test_settings.py tests/test_settings_chatkit.py -v` — 11 passed
- `make test-backend` post-plan — 47 passed, 5 skipped (no regressions; +4 new vs. baseline)
- `ruff check --no-cache` on the 3 modified Python files — All checks passed
- `grep -c 'chatkit_domain_key\|user_session_secret' services/backend/app/settings.py` — 6 (well above the required 4)
- `grep '@model_validator(mode="after")' services/backend/app/settings.py | wc -l` — 1 (unchanged, exactly as required)

---
*Phase: 04-chatkit-integration*
*Completed: 2026-05-03*
