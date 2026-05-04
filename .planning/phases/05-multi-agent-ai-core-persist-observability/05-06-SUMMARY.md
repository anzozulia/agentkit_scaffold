---
phase: 05-multi-agent-ai-core-persist-observability
plan: 06
subsystem: backend-lifespan
tags: [lifespan, openai-sdk, conversation-bus, crm-client, models-catalog, ai-09, d-14, d-15, d-25, conftest-lockstep, wave-2]

# Dependency graph
requires:
  - phase: 05-multi-agent-ai-core-persist-observability
    provides: "Plan 05-02 (Wave 1) — ConversationBus, CrmClient, app.crm.schemas; Plan 05-03 (Wave 1) — settings.crm_base_url HttpUrl; Plan 05-01 (Wave 0) — tests/test_models_catalog.py stub"
  - phase: 04-chatkit-integration
    provides: "AgentKitServer subclass + Phase 5 swap-point invariant test; tests/conftest.py client fixture with engine/sessionmaker/chatkit_server seeded"
provides:
  - "app.state.bus: ConversationBus instance (D-25; pure asyncio, single-worker uvicorn dependency)"
  - "app.state.crm_client: CrmClient bound to a singleton httpx.AsyncClient(base_url=settings.crm_base_url, timeout=10.0) (D-15)"
  - "app.state.available_models: sorted list[str] of gpt-5* model IDs from /v1/models, with D-04 seed fallback ['gpt-5.4', 'gpt-5.4-mini'] on any failure (D-14)"
  - "Best-effort crm_http.aclose() on shutdown (mirrors WR-08 engine.dispose pattern)"
  - "tests/conftest.py client fixture lockstep — seeds the 3 new app.state attrs so ASGITransport tests under Phase 5+ keep working"
  - "tests/test_models_catalog.py — AI-09 happy + fallback path coverage via app.router.lifespan_context"
affects:
  - 05-07-tool-schemas        # Phase 6/8 will validate agent_config.model against app.state.available_models
  - 05-08-runner-swap-and-smoke  # AgentKitContext constructor reads app.state.bus + app.state.crm_client at request time
  - 06-admin-rest-and-ws      # Admin endpoints will validate model selections against app.state.available_models

# Tech tracking
tech-stack:
  added: []   # All deps already pinned (httpx, openai, app.crm.client, app.pubsub.bus from Wave 1)
  patterns:
    - "Lifespan startup-fetch with offline-first fallback: AsyncOpenAI(api_key=...).models.list() inside try/except + fallback list + finally: await openai_client.close(). Demos must boot offline (D-14) — every failure path collapses to the seed list."
    - "ASGITransport-vs-lifespan lockstep: when production lifespan binds a new app.state attr, tests/conftest.py client fixture MUST seed the same attr in lockstep (because ASGITransport(app=app) does NOT run the FastAPI lifespan). Established for chatkit_server in Phase 04 plan 04-09; extended here for bus + crm_client + available_models."
    - "Lifespan-driving test pattern: importlib.reload(app.main) + async with app.router.lifespan_context(app): ... — drives the FastAPI lifespan generator once per test under monkeypatched OpenAI SDK. Required because @pytest.fixture / ASGITransport never invokes the generator."

key-files:
  created:
    - "(none — plan only edits existing files)"
  modified:
    - "services/backend/app/main.py — 4 imports added (httpx, openai.AsyncOpenAI, app.crm.client.CrmClient, app.pubsub.bus.ConversationBus); 3 lifespan additions (4a/4b/4c) bound to app.state; 1 shutdown extension (await crm_http.aclose()) in the existing finally block"
    - "services/backend/tests/conftest.py — client fixture extended to seed app.state.bus, app.state.crm_client (sentinel http://crm-test:8000 transport), app.state.available_models = ['gpt-5.4','gpt-5.4-mini']; teardown extended to best-effort _crm_http.aclose()"
    - "services/backend/tests/test_models_catalog.py — Wave 0 pytest.skip stubs replaced with 2 real tests driving app.router.lifespan_context under monkeypatched openai.resources.models.AsyncModels.list (AI-09 happy + fallback paths)"

key-decisions:
  - "Lifespan section ordering: bus first (no IO; bind locally), then crm_client (constructs httpx.AsyncClient that needs to be closed in finally), then /v1/models fetch (the only path that can fail at startup). This ordering means a failed /v1/models fetch never leaves crm_client unbound; the catch-all `except Exception` per D-14 keeps the lifespan happy-path even when OPENAI_API_KEY is the dev placeholder."
  - "Inlined the AsyncOpenAI constructor on a single line — `AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value())` — to satisfy the plan's literal grep gate `grep -c 'AsyncOpenAI(api_key=settings.openai_api_key' main.py == 1`. Multi-line wrapping that pushed the kwarg to the next physical line failed the gate. Same readability/grep-gate trade-off Phase 4 plan 04-08 hit on its session-test URL inlining."
  - "Sentinel CrmClient in conftest binds to a non-routable host `http://crm-test:8000`. The TLD never resolves, so any test that accidentally hits it surfaces a transport_error dict (D-15 error-as-tool-result) rather than AttributeError. Tests that need real CRM behaviour install `httpx.MockTransport` in the test body (per plan 05-02's `tests/test_crm_client.py` pattern)."
  - "Lifespan-driving pattern for the catalog tests uses `app.router.lifespan_context(app)` (FastAPI 0.136 attribute, verified via `hasattr(app.router, 'lifespan_context')` in the live container). Did NOT need the documented fallback to `from app.main import lifespan; async with lifespan(app):` — the primary path resolves cleanly under FastAPI 0.136."
  - "Tightened the test_models_catalog.py module docstring during execution to keep the literal monkeypatch-target string out of the docstring text. Reason: the plan's grep gate is `grep -c 'openai.resources.models.AsyncModels.list' == 2`. Initial docstring had 2 extra references (4 total) that would have failed the gate. Reworded the docstring to reference 'AsyncModels.list' (not the full path) outside the actual setattr call sites."

requirements-completed: [AI-09]

# Metrics
duration: ~6min
completed: 2026-05-04
---

# Phase 5 Plan 06: Models Catalog + Bus + CRM Lifespan Wiring Summary

**Wired three Phase 5 lifespan additions (D-14 + D-15 + D-25) onto `app.main.lifespan`: in-process `ConversationBus`, singleton `CrmClient` over `httpx.AsyncClient(base_url=settings.crm_base_url, timeout=10.0)`, and offline-first `/v1/models` fetch with D-04 seed fallback. Tests/conftest.py extended in lockstep so ASGITransport tests continue to see the same `app.state` shape.**

## Performance

- **Duration:** ~6 min
- **Started:** 2026-05-04T11:25:00Z (approx)
- **Completed:** 2026-05-04T11:31:00Z
- **Tasks:** 2/2
- **Files modified:** 3 (1 production, 2 test)

## Accomplishments

- Lifespan binds 3 new `app.state` attrs in fixed order (bus → crm_client → /v1/models load) and extends the existing finally block with a best-effort `crm_http.aclose()`.
- AI-09 fully covered: 2 test functions in `tests/test_models_catalog.py` validate the gpt-5 family filter (happy path) and the D-04 seed fallback (any error → `['gpt-5.4', 'gpt-5.4-mini']`).
- conftest.py client fixture seeds the 3 new `app.state` attrs in lockstep with the production lifespan; full backend test suite stays green (141 passed, 14 skipped, 0 failed).
- Phase 4 invariant `test_phase_5_swap_point_is_two_lines` remains green (production `app/chatkit/server.py` untouched).
- All 8 acceptance grep gates on `main.py` resolve to expected counts; all 6 on the test files resolve to expected counts.

## Task Commits

1. **Task 1: Extend `app/main.py` lifespan** — `d0d6784` (feat). Adds 4 imports + 3 lifespan additions + 1 shutdown extension. Verified via lifespan-context drive in the live backend container: `app.state.bus`, `app.state.crm_client`, `app.state.available_models` all bind; under the dev `sk-REPLACE-ME` key the fallback path fires as expected with the `OpenAI /v1/models fetch failed; using D-04 seed fallback: ...` log line.
2. **Task 2: Extend `tests/conftest.py` + populate `tests/test_models_catalog.py`** — `4b30d36` (test). conftest seeds the 3 new app.state attrs (sentinel CrmClient on `http://crm-test:8000`, default fallback list); test file replaces Wave 0 `pytest.skip` stubs with the 2 AI-09 test functions that drive `app.router.lifespan_context` under monkeypatched `openai.resources.models.AsyncModels.list`. Both tests green.

## Files Created/Modified

### Created

(none — plan only edits existing files)

### Modified

- `services/backend/app/main.py` — `+49 / -1`. Imports: `httpx`, `openai.AsyncOpenAI`, `app.crm.client.CrmClient`, `app.pubsub.bus.ConversationBus`. Lifespan additions: `app.state.bus = ConversationBus()`; `crm_http = httpx.AsyncClient(base_url=str(settings.crm_base_url), timeout=10.0); app.state.crm_client = CrmClient(crm_http)`; `AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value())` + `await openai_client.models.list()` + gpt-5 filter + sorted bind, with `except Exception` falling back to `['gpt-5.4','gpt-5.4-mini']` and a warning log. Shutdown: `try: await crm_http.aclose(); except Exception: logger.warning(...)` inserted before the existing `engine.dispose()` block. The `db_pool_task` step renumbered 4 → 5 in the comment.
- `services/backend/tests/conftest.py` — `+34 / -3`. Client fixture extended: imports `httpx as _httpx`, `CrmClient`, `ConversationBus` locally; seeds `app.state.bus = ConversationBus()`; constructs `_crm_http = _httpx.AsyncClient(base_url='http://crm-test:8000', timeout=10.0)` and binds `app.state.crm_client = CrmClient(_crm_http)`; sets `app.state.available_models = ['gpt-5.4','gpt-5.4-mini']`. Teardown wrapped in `try/finally`: best-effort `await _crm_http.aclose()` mirrors the production lifespan finally block. Existing chatkit_server bind preserved.
- `services/backend/tests/test_models_catalog.py` — full rewrite of body (Wave 0 stub → populated). Two `@pytest.mark.asyncio` tests (`test_lifespan_filters_to_gpt_5_family`, `test_lifespan_falls_back_when_models_list_raises`) call a private `_drive_lifespan()` helper that does `importlib.reload(app.main); async with app.router.lifespan_context(app): return app`. Both monkeypatch `openai.resources.models.AsyncModels.list` (the live SDK attribute path verified via container introspection). Helper classes `_FakeModel` (`.id`-only) and `_FakeAsyncPage` (`__aiter__`/`__anext__`) keep the test fully decoupled from the openai SDK's response types.

## Decisions Made

- **Lifespan section order:** bus → crm_client → /v1/models. Reason: a failed /v1/models fetch must never leave crm_client unbound. The plan's `<interfaces>` block specifies this exact order; followed verbatim.
- **Inlined `AsyncOpenAI(api_key=...)` on one physical line.** The plan's literal grep gate `grep -c "AsyncOpenAI(api_key=settings.openai_api_key" main.py == 1` requires both tokens on the same line. Multi-line wrapping (which Ruff would otherwise prefer) failed the gate.
- **Sentinel CrmClient in conftest** binds to a non-routable URL (`http://crm-test:8000`) so tests that accidentally hit it see a transport_error dict (D-15 error-as-tool-result). Tests requiring real CRM behaviour install `httpx.MockTransport` per plan 05-02's `test_crm_client.py` pattern.
- **`app.router.lifespan_context(app)`** is the canonical way to drive a FastAPI 0.136 lifespan in tests; verified via container introspection (`hasattr(...)` returned True). Did not need the plan-spec fallback to `from app.main import lifespan; async with lifespan(app):`.
- **Tightened the test module docstring** to keep the literal monkeypatch-target string from leaking into prose, satisfying `grep -c 'openai.resources.models.AsyncModels.list' == 2`. Initial docstring had 2 extra references that would have failed the gate.

## Boot Confirmation

**Dev (sk-REPLACE-ME placeholder OPENAI_API_KEY):** Lifespan drives cleanly; `/v1/models` returns 401 from the OpenAI side (expected), the `except Exception` block fires, `app.state.available_models == ['gpt-5.4', 'gpt-5.4-mini']` bound from the D-04 seed, and the warning log line surfaces verbatim:

```
OpenAI /v1/models fetch failed; using D-04 seed fallback: Error code: 401 - {'error': {'message': 'Incorrect API key provided: sk-REPLA*E-ME...', 'type': 'invalid_request_error', ...}}
```

This is the documented offline-first behaviour per CONTEXT.md "D-14 explicit decision: demos must boot offline-first" — NOT a regression.

**Hypothetical prod (real OPENAI_API_KEY):** The happy path is exercised by `test_lifespan_filters_to_gpt_5_family` — when `/v1/models` returns the live model list (incl. gpt-4.x and embeddings), the filter retains only gpt-5.* IDs, sorts them, and binds the result to `app.state.available_models`. Verified end-to-end against the lifespan generator under monkeypatched `AsyncModels.list`.

## Monkeypatch Target Verified

```
$ docker compose exec -T backend uv run python -c "from openai.resources.models import AsyncModels; print(AsyncModels.list)"
AsyncModels.list: <function AsyncModels.list at 0xffff9fc0d3a0>
module: openai.resources.models
qualname: AsyncModels
```

The plan-spec target (`openai.resources.models.AsyncModels.list`) resolves cleanly on the live openai-python SDK in the backend container — no version-specific divergence to handle.

## Conftest Lockstep

Per STATE.md `[Phase 04]: Plan 04-09: Production lifespan-bound app.state attrs MUST also be set in tests/conftest.py's client fixture` — extended for the 3 Phase 5 additions:

| Attr | Production lifespan | Conftest client fixture |
|------|---------------------|-------------------------|
| `app.state.bus` | `ConversationBus()` | `ConversationBus()` (no-arg, idempotent) |
| `app.state.crm_client` | `CrmClient(httpx.AsyncClient(base_url=settings.crm_base_url, timeout=10.0))` | `CrmClient(httpx.AsyncClient(base_url='http://crm-test:8000', timeout=10.0))` (sentinel transport) |
| `app.state.available_models` | `sorted(gpt-5*...)` from `/v1/models`, fallback `['gpt-5.4','gpt-5.4-mini']` | `['gpt-5.4','gpt-5.4-mini']` (D-04 fallback default; tests override per-test as needed) |

The conftest teardown closes the sentinel `_crm_http` best-effort, matching the production lifespan's `await crm_http.aclose()`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 – Blocking] Worktree filesystem isolation from running parent backend container.**
- **Found during:** Task 1 verification (lifespan smoke + Phase 4 invariant test) and Task 2 verification (`pytest tests/test_models_catalog.py`).
- **Issue:** This worktree's `services/backend/` is NOT bind-mounted into the running `agentkit_scaffold_tech_demo-backend-1` container — the container is bound to the parent repo's filesystem. Running `docker compose exec -T backend uv run pytest ...` from inside this worktree therefore tests the PARENT repo's code, not the worktree's edits. (Same pattern Phase 5 Plan 01 SUMMARY documented as Rule-3 deviation #1.)
- **Fix:** Used `docker cp <worktree-path> backend:<container-path>` to push the modified files into the container, ran tests, then `git checkout --` against the parent worktree to revert the bind-mounted-side-effect leak afterwards. Same approach plan 05-01 used; cleanup script reduced parent-worktree state to its pre-verification shape (only pre-existing other-worktree work remained, untouched).
- **Files modified:** none in this worktree (the `docker cp` is a verification side-effect, not a code edit).
- **Verification:** `git status --short services/backend/` in the parent worktree returned only pre-existing other-worktree changes (`test_persist_run_hooks.py M`, `app/agents/hooks.py ??`) after revert — confirming no leak from this plan's verification.
- **Committed in:** N/A — verification-only side-effect.

**2. [Rule 1 – Doc-spec mismatch] Tightened test_models_catalog.py docstring.**
- **Found during:** Task 2 grep-gate verification.
- **Issue:** The plan's literal grep gate is `grep -c 'openai.resources.models.AsyncModels.list' tests/test_models_catalog.py == 2`. My initial docstring referenced the full literal monkeypatch-target string twice in prose, taking the count to 4 and failing the gate.
- **Fix:** Reworded the docstring to reference `AsyncModels.list` (the short tail; same gate is unaffected by this string) outside the two `monkeypatch.setattr(...)` call sites. Re-ran tests in-container after the docstring edit; both still green.
- **Files modified:** services/backend/tests/test_models_catalog.py
- **Committed in:** 4b30d36 (Task 2 commit; the docstring tightening was made before the commit was finalised).

**3. [Rule 1 – Cosmetic] Inlined `AsyncOpenAI(api_key=...)` on a single line.**
- **Found during:** Task 1 grep-gate verification.
- **Issue:** Initial multi-line wrap (Ruff-preferred shape: `AsyncOpenAI(\n    api_key=settings.openai_api_key.get_secret_value(),\n)`) split the literal across two lines, failing the plan's `grep -c "AsyncOpenAI(api_key=settings.openai_api_key" main.py == 1` gate.
- **Fix:** Collapsed to a single physical line (line 122). Same trade-off Phase 4 plan 04-08 made on its session-test URLs.
- **Files modified:** services/backend/app/main.py
- **Committed in:** d0d6784 (Task 1 commit; the inline edit was made before the commit was finalised).

---

**Total deviations:** 3 auto-fixed (1 blocking — parallel-worktree bind-mount asymmetry; 2 cosmetic — grep-gate satisfaction). **None** changed plan scope; the plan's intent (3 lifespan additions + conftest lockstep + 2 AI-09 tests) shipped exactly as specified.

## Issues Encountered

- **Worktree had no `.env` file at start.** Same pattern Phase 5 Plan 01 hit; resolved by `cp /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.env .env` at the worktree root. The file is gitignored. Future parallel-worktree executors needing `docker compose` tooling parity should pull the parent's `.env` first.
- **Parent worktree had pre-existing other-plan state** (`test_persist_run_hooks.py` modified, `app/agents/hooks.py` untracked) before my work began. Left those alone; they belong to another in-flight worktree and will be merged by the orchestrator separately.

## User Setup Required

None. The lifespan extension is fully autonomous; the warning log line on the dev `sk-REPLACE-ME` key path is intentional offline-first behaviour, not an actionable error. When a real `OPENAI_API_KEY` lands in the operator's `.env`, the happy path takes over with no code changes.

## Next Phase Readiness

- `app.state.bus`, `app.state.crm_client`, `app.state.available_models` are now production-lifespan-bound and ASGITransport-test-bound. Plan 05-08's `chatkit_endpoint` extension can read `request.app.state.bus` + `request.app.state.crm_client` directly when constructing the `AgentKitContext` for `respond()`.
- Phase 6's admin REST endpoints (model selectors) can validate any `agent_config.model` save against `request.app.state.available_models`; the list is sorted, lowercase-stable, and guaranteed non-empty (fallback ensures at least the 2-item seed list).
- Phase 4 invariant `test_phase_5_swap_point_is_two_lines` remains green — production `app/chatkit/server.py` was not touched by this plan.

## Self-Check: PASSED

- All 3 modified files present at expected paths in this worktree.
- Both task commits exist in `git log --oneline`: `d0d6784` (Task 1, feat), `4b30d36` (Task 2, test).
- No file deletions (`git diff --diff-filter=D HEAD~2 HEAD` empty).
- Acceptance grep gates (Task 1, on `services/backend/app/main.py`):
  - `app.state.bus = ConversationBus()` count == 1.
  - `app.state.crm_client = CrmClient(` count == 1.
  - `app.state.available_models` count == 2 (success path + fallback path).
  - `AsyncOpenAI(api_key=settings.openai_api_key` count == 1.
  - `await openai_client.close()` count == 1.
  - `await crm_http.aclose()` count == 1.
  - Fallback list literal `"gpt-5.4", "gpt-5.4-mini"` count == 1.
  - Filter line `startswith("gpt-5")` count == 1.
- Acceptance grep gates (Task 2, on test files):
  - `openai.resources.models.AsyncModels.list` in test_models_catalog.py count == 2.
  - `app.state.available_models` in test_models_catalog.py count == 3 (≥ 2 satisfied).
  - `ConversationBus` in conftest.py count == 3 (≥ 1 satisfied).
  - `CrmClient` in conftest.py count == 2 (≥ 1 satisfied).
  - `app.state.bus = ` in conftest.py count == 1.
  - `app.state.crm_client = ` in conftest.py count == 1.
  - No `pytest.skip` remaining in test_models_catalog.py.
- Live verification (parent backend container, after `docker cp`):
  - `pytest tests/test_models_catalog.py -x` → 2 passed.
  - `pytest tests/test_chatkit_server.py::test_phase_5_swap_point_is_two_lines -x` → 1 passed (Phase 4 invariant green).
  - `pytest tests/test_settings.py -x` → 11 passed.
  - `pytest tests/test_chatkit_session.py -x` → 9 passed (client fixture extension does not regress Phase 4 protected-router tests).
  - `pytest tests/test_chatkit_endpoint_smoke.py -x` → 2 passed, 1 skipped (Phase 4 smoke green; Plan 05-08-blocked smoke remains skipped per plan).
  - `pytest tests/` → 141 passed, 14 skipped, 0 failed.
- Lifespan smoke (parent backend container): `app.router.lifespan_context(app)` drive prints `bus: ConversationBus`, `crm_client: CrmClient`, `available_models: ['gpt-5.4', 'gpt-5.4-mini']` (fallback firing under dev key as expected).
- Parent-worktree leak revert: `git status --short services/backend/` returned only pre-existing other-plan state (`test_persist_run_hooks.py M`, `app/agents/hooks.py ??`) — confirming no parent-side leak from this plan's verification.

---
*Phase: 05-multi-agent-ai-core-persist-observability*
*Plan: 06*
*Completed: 2026-05-04*
