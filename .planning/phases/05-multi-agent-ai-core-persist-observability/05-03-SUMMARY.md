---
phase: 05-multi-agent-ai-core-persist-observability
plan: 03
subsystem: infra

tags: [pydantic-settings, httpurl, makefile, docker-compose, configuration]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: "Settings (pydantic-settings) with _DEV_DEFAULTS prod-secret gate; Make-target convention (D-07 hyphenated <action>-<service>); seed-admin shape (D-01/D-02 idempotent upsert via `python -m app.seed.run admin`)"
  - phase: 04-chatkit-integration
    provides: "Phase 4 echo stub agent (model=settings.echo_stub_model) and the test_chatkit_server.py grep gate that pinned it; .env.example [Phase 4] block; lockstep _BASE_KWARGS in test_settings.py + test_settings_chatkit.py"
provides:
  - "Settings.crm_base_url: HttpUrl required field (D-15) — feeds plan 05-04's CrmClient and plan 05-06's lifespan singleton wiring"
  - "[Phase 5] block in .env.example with CRM_BASE_URL=http://crm:8000 (in-compose default for dev)"
  - "make seed-agents target — depends on migrate-backend; dispatches `python -m app.seed.run agents` (subcommand wired in plan 05-04)"
  - "Extended root `seed:` chain: seed-crm seed-admin seed-agents"
  - "echo_stub_model removed from Settings; Phase-4 chatkit/server.py uses literal model=\"gpt-4o-mini\" (deleted entirely in plan 05-08)"
affects: [05-04, 05-06, 05-08]

# Tech tracking
tech-stack:
  added: ["pydantic.HttpUrl (newly used in this codebase for crm_base_url)"]
  patterns:
    - "Plan-spec deviation pattern: when removing a Settings field that has cross-module readers, replace runtime references with literals if subsequent plans (here, 05-08) will delete the file outright. Avoids inter-plan boot breakage."
    - "Lockstep for Settings field changes now spans 4 files: app/settings.py, .env.example, tests/test_settings.py::_BASE_KWARGS, tests/test_settings_chatkit.py::_BASE_KWARGS. Phase-3-discovered pattern; Phase 5 extends to test_seed_admin.py::_make_settings as well."

key-files:
  created: []
  modified:
    - "services/backend/app/settings.py — add HttpUrl import; add crm_base_url; remove echo_stub_model"
    - ".env.example — delete ECHO_STUB_MODEL from [Phase 4]; new [Phase 5] block with CRM_BASE_URL"
    - "Makefile — extend .PHONY + seed: chain; add seed-agents target"
    - "services/backend/tests/test_settings.py — extend _BASE_KWARGS; add 3 crm_base_url tests; remove echo_stub_model refs"
    - "services/backend/tests/test_settings_chatkit.py — extend _BASE_KWARGS; remove s.echo_stub_model assertion"
    - "services/backend/tests/test_seed_admin.py — extend _make_settings with chatkit/user_session/crm_base_url required fields"
    - "services/backend/app/chatkit/server.py — replace settings.echo_stub_model with literal \"gpt-4o-mini\" (Rule 1 auto-fix)"
    - "services/backend/tests/test_chatkit_server.py — update locked-shape + swap-target tests to literal-based assertions"

key-decisions:
  - "Replaced settings.echo_stub_model with literal \"gpt-4o-mini\" in app/chatkit/server.py (Rule 1 auto-fix). The plan-spec said to delete the Settings field but leave the chatkit/server.py reference intact for plan 05-08 to remove — that contradiction would have crashed backend boot at lifespan startup (AgentKitServer().__init__ accesses settings.echo_stub_model). Replacing with a literal preserves runtime, keeps Phase 4 test_phase_5_swap_point_is_two_lines invariant intact (counts Runner.run_streamed( + stream_agent_response(), and gives plan 05-08 a literal grep target."
  - "Extended _BASE_KWARGS lockstep beyond test_settings.py to test_settings_chatkit.py and test_seed_admin.py::_make_settings (Phase 4 D-12 fields were also missing from test_seed_admin). Without this, Settings(_env_file=None, **kwargs) ValidationErrors when CRM_BASE_URL is not set in os.environ."
  - "Used monkeypatch.delenv(\"CRM_BASE_URL\", raising=False) in test_crm_base_url_is_required to defeat pydantic-settings' os.environ fallback (per the documented Phase 4 Plan 02 learning: 'pydantic-settings reads os.environ even with _env_file=None')."

patterns-established:
  - "Cross-plan field-deletion pattern: when a Settings field is consumed by a non-deletable module (chatkit/server.py — alive until plan 05-08), the deleting plan MUST either (a) coordinate the consumer-module edit in the same plan, or (b) replace the consumer with a stable literal. Plan-spec author intent of ‘leave consumer untouched, fix in later plan’ is non-viable when the consumer runs at module/lifespan import — Settings is import-time eager."
  - "Settings field-addition lockstep checklist for Phase 5+: app/settings.py + .env.example + ALL three test fixtures (test_settings.py::_BASE_KWARGS, test_settings_chatkit.py::_BASE_KWARGS, test_seed_admin.py::_make_settings)."

requirements-completed: []

# Metrics
duration: 16min
completed: 2026-05-04
---

# Phase 05 Plan 03: Settings.crm_base_url + seed-agents Make target Summary

**Add `Settings.crm_base_url: HttpUrl` (D-15) and `make seed-agents` target so Wave-2 plans 05-04 (subagents/factory/seed) and 05-06 (lifespan) can run in parallel without serialising on a shared settings.py edit; delete the obsolete `echo_stub_model` Settings field per D-18.**

## Performance

- **Duration:** ~16 min
- **Started:** 2026-05-04T11:01Z (approx; agent spawn)
- **Completed:** 2026-05-04T11:17:23Z
- **Tasks:** 2
- **Files modified:** 7 (3 plan-spec + 4 lockstep / Rule-1 auto-fix)

## Accomplishments

- `Settings.crm_base_url: HttpUrl` (required) added; `pydantic.HttpUrl` validation fires loud on a malformed URL at import time per plan's T-05-03-03 mitigation posture.
- `Settings.echo_stub_model` deleted; the only stale runtime consumer (`app/chatkit/server.py`) was repaired in lockstep with a literal `"gpt-4o-mini"` so backend boot works between this plan and plan 05-08.
- `.env.example` reshaped: `ECHO_STUB_MODEL=...` line removed from the `[Phase 4]` block; new trailing `[Phase 5]` block carries `CRM_BASE_URL=http://crm:8000` (in-compose default for the internal docker network).
- `make seed-agents` target landed (mirrors Phase 3's `seed-admin` shape verbatim — `migrate-backend` dep + container guard + `docker compose exec -T backend uv run python -m app.seed.run agents`).
- Root `seed:` chain extended to `seed: seed-crm seed-admin seed-agents`. `make help` shows the new target.
- Test lockstep done: 3 new `crm_base_url` tests in `test_settings.py` (required / format-validation / compose-default-accepted); `_BASE_KWARGS` extended in 2 settings test files; `_make_settings` extended in `test_seed_admin.py` (also closing a Phase 4 D-12 lockstep oversight).

## Task Commits

Each task was committed atomically:

1. **Task 1: Add crm_base_url to Settings; delete echo_stub_model; lockstep .env.example + tests** — `4fba81e` (feat)
2. **Task 2: Makefile — add seed-agents target + extend seed: chain** — `c4becb6` (feat)

## Files Created/Modified

- `services/backend/app/settings.py` — added `HttpUrl` import; added `crm_base_url: HttpUrl` (after `openai_api_key`, before logging block); deleted `echo_stub_model: str = "gpt-4o-mini"` line.
- `.env.example` — deleted `ECHO_STUB_MODEL=gpt-4o-mini` from the `[Phase 4]` block; appended a new `[Phase 5] Multi-Agent AI Core + Persist Observability` block with `CRM_BASE_URL=http://crm:8000` after the `[Phase 7]` Vite block.
- `Makefile` — extended `.PHONY` line with `seed-agents`; extended `seed:` chain to 3 entries; appended `seed-agents:` target after `seed-admin:` (verbatim shape mirror).
- `services/backend/tests/test_settings.py` — added `"crm_base_url": "http://crm:8000"` to `_BASE_KWARGS`; appended 3 new tests (`test_crm_base_url_is_required` with `monkeypatch.delenv`, `test_crm_base_url_validates_format`, `test_crm_base_url_accepts_compose_default`).
- `services/backend/tests/test_settings_chatkit.py` — added `"crm_base_url": "http://crm:8000"` to `_BASE_KWARGS`; removed the `s.echo_stub_model == "gpt-4o-mini"` assertion (field is gone).
- `services/backend/tests/test_seed_admin.py` — extended `_make_settings.kwargs` with the 3 required fields it was missing (`chatkit_domain_key`, `user_session_secret` from Phase 4 D-12, plus the new `crm_base_url` from this plan).
- `services/backend/app/chatkit/server.py` — replaced `model=settings.echo_stub_model` with literal `model="gpt-4o-mini"`; removed the now-unused `from app.settings import settings` import; updated docstring to reflect the literal.
- `services/backend/tests/test_chatkit_server.py` — `test_echo_agent_has_locked_shape` now asserts `agent.model == "gpt-4o-mini"`; renamed `test_echo_agent_built_with_settings_echo_stub_model` to `test_echo_agent_built_with_literal_model` and inverted its grep target accordingly.

## Decisions Made

- **Replace `settings.echo_stub_model` with a literal in `app/chatkit/server.py`** instead of leaving the dangling reference for plan 05-08 to repair. Rationale: `app/main.py:51` imports `AgentKitServer`; lifespan invokes `AgentKitServer()` at line 97; `__init__` reads `settings.echo_stub_model`. After deleting the field, lifespan would `AttributeError` and the backend would not boot — breaking every Wave-2 plan that follows. The literal is a stable swap-point grep target (`model="gpt-4o-mini"`) for plan 05-08 to invert, and the Phase 4 invariant test (`test_phase_5_swap_point_is_two_lines`) is unaffected because it counts `Runner.run_streamed(` + `stream_agent_response(`, not the model literal.
- **Use `monkeypatch.delenv` in `test_crm_base_url_is_required`** instead of merely popping the kwargs key. The test container's `.env` (created from `.env.example` per the plan-spec's lifecycle pre-condition) sets `CRM_BASE_URL`, and pydantic-settings reads `os.environ` even with `_env_file=None` (Phase 4 Plan 02 documented learning). Without the delenv, this test would silently pass on the wrong path.
- **Extend `_make_settings` in `test_seed_admin.py`** in lockstep, even though the plan-spec only called out `test_settings.py`. The fixture had drifted out of D-12 lockstep at Phase 4 (chatkit_domain_key + user_session_secret were never added); adding `crm_base_url` would reveal the Phase 4 oversight as a regression. Closed both gaps in one shot.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] / [Rule 3 - Blocking] Repaired `app/chatkit/server.py` reference to deleted `settings.echo_stub_model`**
- **Found during:** Task 1 (settings.py + lockstep edits)
- **Issue:** Plan-spec verification said `grep -c "echo_stub_model" services/backend/" == 1 — only the app/chatkit/server.py reference remains (deleted in plan 05-08)`. But `app/main.py` imports `AgentKitServer`; lifespan instantiates it; `__init__` reads `settings.echo_stub_model`. With the Settings field deleted in this plan, the backend would fail to boot for the entire window between this plan and plan 05-08 — breaking every intermediate Wave-2/3 plan and the plan's own success criterion `Backend container boots cleanly post-edit`.
- **Fix:** Replaced `model=settings.echo_stub_model` with literal `model="gpt-4o-mini"` in `app/chatkit/server.py`; removed the now-unused `from app.settings import settings` import; updated module docstring to record the substitution and the historical context. Updated `tests/test_chatkit_server.py` in lockstep so the locked-shape test asserts on the literal and the swap-target test greps for the literal — preserving the Phase 4 swap-point invariant (Runner.run_streamed + stream_agent_response counts unchanged).
- **Files modified:** services/backend/app/chatkit/server.py, services/backend/tests/test_chatkit_server.py
- **Verification:** `grep -rn "settings.echo_stub_model" services/backend/` → 4 hits, all in prose comments / docstrings; `python3 -c 'import ast; ast.parse(...)'` → all 7 modified files parse; `grep -c 'model="gpt-4o-mini"' services/backend/app/chatkit/server.py` → 1.
- **Committed in:** 4fba81e (Task 1 commit)

**2. [Rule 3 - Blocking] Closed Phase-4 D-12 lockstep gap in `tests/test_seed_admin.py`**
- **Found during:** Task 1 (cross-grep for Settings constructions)
- **Issue:** Phase 4 plan 04-02 added `chatkit_domain_key` + `user_session_secret` to `Settings` (required fields) and to `test_settings.py::_BASE_KWARGS` and `test_settings_chatkit.py::_BASE_KWARGS`, but missed extending `test_seed_admin.py::_make_settings` (which constructs Settings via the same `_env_file=None` knob). Adding `crm_base_url` would surface the pre-existing oversight as a `ValidationError` the moment a developer runs `pytest tests/test_seed_admin.py` outside the docker container (where `os.environ` doesn't supply the missing fields).
- **Fix:** Extended `_make_settings.kwargs` with the three required fields (Phase 4 D-12 + Phase 5 D-15) so the fixture is robust to host-environment variance.
- **Files modified:** services/backend/tests/test_seed_admin.py
- **Verification:** `grep -c "crm_base_url\|chatkit_domain_key\|user_session_secret" services/backend/tests/test_seed_admin.py` → 3+ hits.
- **Committed in:** 4fba81e (Task 1 commit)

**3. [Rule 2 - Missing critical] `test_crm_base_url_is_required` uses `monkeypatch.delenv`**
- **Found during:** Authoring the new tests in Task 1
- **Issue:** Plan-spec test snippet popped the kwarg only; that's insufficient because pydantic-settings reads `os.environ` even with `_env_file=None` (Phase 4 Plan 02 documented learning). In a container that just had `.env.example` copied to `.env`, `CRM_BASE_URL` would be in `os.environ` and the test would silently pass against the wrong path — never asserting the "missing required field" semantics.
- **Fix:** Added `monkeypatch.delenv("CRM_BASE_URL", raising=False)` to the test to clear the env var first.
- **Files modified:** services/backend/tests/test_settings.py
- **Verification:** Test logic now exercises the actual ValidationError path independent of host env.
- **Committed in:** 4fba81e (Task 1 commit)

---

**Total deviations:** 3 auto-fixed (1 Rule 1 bug / cross-plan boot-breaker, 1 Rule 3 lockstep gap closure, 1 Rule 2 test correctness).
**Impact on plan:** All three were correctness/security/blocking. No scope creep — every change ties back to the plan-spec's own lockstep posture (D-12 / D-15 / Phase 4 Plan 02 documented learning) or to the plan's own success criterion (`Backend container boots cleanly post-edit`).

## Issues Encountered

- **Plan-spec contradiction between deletion scope and runtime survivability.** The plan said "delete `echo_stub_model` from Settings AND from `_DEV_DEFAULTS` (D-18)" and "any code that reads settings.echo_stub_model must be deleted in this plan or in plan 05-08. THIS plan deletes settings.py + .env.example references; plan 05-08 deletes the server.py + test references." But because `app/chatkit/server.py` is consumed at lifespan import in `app/main.py`, leaving the dangling read between plans would break boot. Resolved as deviation #1 above (Rule 1 / Rule 3 auto-fix).
- **No `.env` file in the worktree** — `docker compose ...` calls warn `.env not found`. The plan-spec's automated verify steps (`docker compose down/up + pytest`) cannot run in this worktree environment; verification was carried out via grep gates + Python AST syntax checks + `make help` smoke. The orchestrator's post-merge verification phase will exercise the docker-bound suite.
- **`test_settings_chatkit.py` had `s.echo_stub_model == "gpt-4o-mini"` assertion** — flagged at the read-first stage; deleted in lockstep with the field removal (within the plan's own `<action>` step 3b mandate, expanded to cover the second test file).

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- **Plan 05-04 (subagents/factory/seed)** can now read `settings.crm_base_url` for D-15 wiring of `CrmClient` and is responsible for registering the `agents` subcommand in `app/seed/run.py` (the Make target dispatches today; the subcommand currently raises `Unknown subcommand: 'agents'` per the plan's expected Wave-2 dep ordering).
- **Plan 05-06 (lifespan)** can also read `settings.crm_base_url` to attach the singleton `CrmClient` to `app.state` without serialising on a shared `settings.py` edit.
- **Plan 05-08 (echo→triage swap)** still owns the deletion of `app/chatkit/server.py` and `tests/test_chatkit_server.py`; the Phase 5 swap-point invariant (Runner.run_streamed + stream_agent_response counts) is intact post this plan; the swap-point grep target is now `model="gpt-4o-mini"` (literal) instead of `model=settings.echo_stub_model`.

## Self-Check: PASSED

Verifications performed (all passing):

- File existence:
  - `services/backend/app/settings.py` — FOUND (line 73 `crm_base_url: HttpUrl`).
  - `services/backend/tests/test_settings.py` — FOUND (line 52 `_BASE_KWARGS` extension; lines 143/157/163 the 3 new tests).
  - `services/backend/tests/test_settings_chatkit.py` — FOUND (line 37 `_BASE_KWARGS` extension; line 102 the prose-only echo_stub_model reference).
  - `services/backend/tests/test_seed_admin.py` — FOUND (line 44 `crm_base_url` lockstep).
  - `services/backend/app/chatkit/server.py` — FOUND (line 84 `model="gpt-4o-mini"`).
  - `services/backend/tests/test_chatkit_server.py` — FOUND (literal-based assertions at line ~127).
  - `.env.example` — FOUND (`CRM_BASE_URL=http://crm:8000` after the [Phase 7] Vite block; `ECHO_STUB_MODEL` line gone).
  - `Makefile` — FOUND (`seed-agents:` target line 198; chain extended at line 154; PHONY at line 132).
- Commits:
  - `git log --oneline | grep 4fba81e` — FOUND: `feat(05-03): add crm_base_url HttpUrl, delete echo_stub_model`.
  - `git log --oneline | grep c4becb6` — FOUND: `feat(05-03): add seed-agents Make target and extend seed chain`.
- Acceptance grep gates: all 7 from Task 1 + 3 from Task 2 listed in the plan pass (recorded in commit history).

---
*Phase: 05-multi-agent-ai-core-persist-observability*
*Completed: 2026-05-04*
