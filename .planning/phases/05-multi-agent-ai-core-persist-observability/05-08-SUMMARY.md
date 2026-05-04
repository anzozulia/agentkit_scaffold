---
phase: 05-multi-agent-ai-core-persist-observability
plan: 08
subsystem: ai
tags: [openai-agents-sdk, chatkit, persistence, observability, fastapi, pytest, fake-llm]

# Dependency graph
requires:
  - phase: 04-chatkit-integration
    provides: AgentKitServer + AgentKitContext (3-field) + chatkit POST /api/chatkit + Phase 4 SC5 invariants
  - phase: 05-multi-agent-ai-core-persist-observability/04
    provides: AgentFactory.build_triage + per-agent subagent factories + MAX_TURNS_PER_RUN
  - phase: 05-multi-agent-ai-core-persist-observability/05
    provides: PersistRunHooks (single observability seam) + close_open_turn_with_error
  - phase: 05-multi-agent-ai-core-persist-observability/06
    provides: app.state.bus + app.state.crm_client + app.state.available_models lifespan-bound singletons
provides:
  - Multi-agent triage swap inside AgentKitServer.respond() (Phase 4 echo agent gone)
  - PersistRunHooks wired to fire on every Runner.run_streamed lifecycle
  - max_turns=20 + handoff_input_filter=remove_all_tools + nest_handoff_history=True (D-06/D-07)
  - D-08 cap message + D-10 finally cleanup
  - AgentKitContext extended to 5 fields (D-19): bus + crm
  - 3 ctor sites in app/api/chatkit.py wired with bus + crm
  - conversations_total Prometheus counter incremented in create_session (CHAT-03)
  - Plan 05-05 hand-off cleanup: 6 # type: ignore[attr-defined] markers removed from hooks.py
  - OBS-04 row-count test driven by real Runner against fake-LLM stub (Option A)
affects: 06-admin-rest-ws, 07-frontends, 08-observability-demo

# Tech tracking
tech-stack:
  added:
    - agents.exceptions.MaxTurnsExceeded
    - agents.extensions.handoff_filters.remove_all_tools
    - agents.models.interface.Model (subclassed for OBS-04 fake)
  patterns:
    - Real-Runner-with-fake-Model test pattern (subclass agents.models.interface.Model; yield ResponseOutputItemDoneEvent + ResponseCompletedEvent)
    - Existing-fixture extension pattern: when adding pre-call dependencies (AgentFactory.build_triage), extend the existing mock fixture rather than creating a new one for legacy tests
    - Lockstep AgentKitContext ctor updates: dataclass extension requires touching every test-internal ctor in the same plan (Rule-1 deviation)

key-files:
  created:
    - .planning/phases/05-multi-agent-ai-core-persist-observability/05-08-SUMMARY.md
    - .planning/phases/05-multi-agent-ai-core-persist-observability/deferred-items.md
  modified:
    - services/backend/app/chatkit/context.py
    - services/backend/app/chatkit/server.py
    - services/backend/app/api/chatkit.py
    - services/backend/app/agents/hooks.py
    - services/backend/tests/test_chatkit_context.py
    - services/backend/tests/test_chatkit_server.py
    - services/backend/tests/test_chatkit_endpoint_smoke.py
    - services/backend/tests/test_attachment_validation.py
    - services/backend/tests/test_chatkit_store.py

key-decisions:
  - "Cap message constructed via AssistantMessageItem.model_validate({...}) — content=[...] required at __init__ (1.6.x ctor signature accepts only id/thread_id/created_at; content/type are required model fields enumerated via model_validate)."
  - "OBS-04 fake-LLM strategy: monkeypatch AgentFactory.build_triage to return an Agent whose model is a Model-ABC subclass (_FakeModel). Reason: Agent.__post_init__ does isinstance(model, Model); plain duck-typed objects fail with TypeError."
  - "Existing Phase 4 SC5 fixture (mock_runner_streamed) extended to also short-circuit AgentFactory.build_triage. Required because respond() now calls AgentFactory before Runner.run_streamed; without this, Phase 4 tests fail with `agent_configs missing keys` since the test DB has no seeded rows."
  - "All 9 test-internal AgentKitContext ctor sites in test_attachment_validation.py + test_chatkit_store.py updated in lockstep (Rule-1 deviation). The plan originally only specified updates to test_chatkit_context.py; the broader test surface needed coverage."
  - "nest_handoff_history shipped as documented (verified present in agents 0.15.x — RunConfig fields list confirms). Fallback path was prepared but not needed."

patterns-established:
  - "Pattern: Real-Runner-with-fake-Model OBS-04 verification — _FakeModel subclasses agents.models.interface.Model and yields ResponseOutputItemDoneEvent + ResponseCompletedEvent so the SDK runtime + chatkit.agents.stream_agent_response chain runs end-to-end"
  - "Pattern: when extending AgentKitContext, update ALL test-internal ctor sites in the same commit (sed-style bulk substitution via Python regex over test files)"
  - "Pattern: cap-message-with-AssistantMessageItem — use AssistantMessageItem.model_validate({...}) when content must be set in the constructor (the 1.6.x __init__ signature shows only id/thread_id/created_at but the validator enforces content/type)"

requirements-completed:
  - AI-06
  - AI-07
  - OBS-04

# Metrics
duration: 35min
completed: 2026-05-04
---

# Phase 05 Plan 08: ChatKit Server Wave-3 Swap Summary

**Multi-agent triage swap inside AgentKitServer.respond(), PersistRunHooks lifecycle wiring, AgentKitContext extended to 5 fields (bus+crm), conversations_total counter wired, OBS-04 row-count proof via real-Runner-with-fake-Model harness — closing AI-06/AI-07/OBS-04.**

## Performance

- **Duration:** ~35 min
- **Started:** 2026-05-04T11:30:00Z (approx)
- **Completed:** 2026-05-04T12:05:00Z (approx)
- **Tasks:** 3 (auto)
- **Files modified:** 9 (3 source + 6 test) + 1 deferred-items.md

## Accomplishments

- **AI-06 closed:** `Runner.run_streamed` no longer carries `session=` (verified by `test_runner_call_has_no_session` regex check on the exact call site).
- **AI-07 closed:** `max_turns=MAX_TURNS_PER_RUN` (=20 from D-06) + `handoff_input_filter=handoff_filters.remove_all_tools` + `nest_handoff_history=True` are present in the Runner.run_streamed call (verified by `test_runner_call_has_max_turns_and_filter` + `test_runner_call_uses_nest_handoff_history`).
- **OBS-04 closed:** `test_one_message_writes_thread_items_and_turns` proves a single user message produces +1 chatkit_threads, +2 chatkit_items, +1 turns, +0 tool_calls in the same per-turn unit. The fake-LLM harness drives a real `Runner.run_streamed` so PersistRunHooks lifecycle methods fire end-to-end.
- **D-08 wired:** `except MaxTurnsExceeded` closes the open Turn with the error tag and appends a polite cap message via `self.store.add_thread_item(thread.id, _build_cap_message(), context)`.
- **D-10 wired:** `except BaseException` closes the open Turn with the exception class name and re-raises.
- **D-19 landed:** AgentKitContext now has 5 typed fields (`request, db_session, user_session, bus, crm`); all 3 ctor sites in `app/api/chatkit.py` wired with `bus=request.app.state.bus, crm=request.app.state.crm_client`.
- **CHAT-03 wired:** `conversations_total.inc()` fires after `await session.flush()` in `create_session`.
- **Plan 05-05 hand-off cleanup:** removed all 6 `# type: ignore[attr-defined]` markers on `self._ctx.bus.publish(...)` in `app/agents/hooks.py` (now possible because the dataclass extension landed).
- **Phase 4 invariant preserved:** `test_phase_5_swap_point_is_two_lines` continues to pass (1 `Runner.run_streamed(` call + 1 `stream_agent_response(` call site).

## Task Commits

1. **Task 1: Extend AgentKitContext with bus + crm fields (D-19)** — `5d6aa79` (feat)
2. **Task 2: Swap respond() to multi-agent triage; wire PersistRunHooks + max_turns/handoff filter; INVERT/DELETE Phase 4 grep gates; add AI-06/07 + D-08/10 invariants** — `38d248e` (feat)
3. **Task 3: Wire bus + crm into 3 AgentKitContext ctor sites; add conversations_total.inc(); add OBS-04 test with real-Runner fake-Model harness** — `0eaf41b` (feat)

## Files Created/Modified

- `services/backend/app/chatkit/context.py` — 5-field dataclass (added `bus: ConversationBus` + `crm: CrmClient` per D-19)
- `services/backend/app/chatkit/server.py` — Phase 5 swap: `AgentFactory(context.db_session).build_triage()` + `PersistRunHooks(context)` + `max_turns=MAX_TURNS_PER_RUN` + `handoff_input_filter=handoff_filters.remove_all_tools` + `nest_handoff_history=True` + `try/except MaxTurnsExceeded` (D-08) + `try/except BaseException` (D-10) + `_build_cap_message()` factory
- `services/backend/app/api/chatkit.py` — 3 AgentKitContext ctor sites wired with `bus + crm`; `conversations_total.inc()` after `await session.flush()` in `create_session`
- `services/backend/app/agents/hooks.py` — 6 `# type: ignore[attr-defined]` markers removed (Plan 05-05 hand-off cleanup) + module docstring updated
- `services/backend/tests/test_chatkit_context.py` — field-count assertion 3→5; new annotation asserts for bus + crm; smoke renamed `..._with_five_args`
- `services/backend/tests/test_chatkit_server.py` — Phase-4 echo gates DELETED (`test_echo_agent_has_locked_shape`, `test_echo_agent_built_with_literal_model`); `test_no_persistrunhooks_phase5_swap_preserved` INVERTED to `test_persistrunhooks_imported_post_swap`; new `test_no_echo_agent_field_post_swap`, `test_no_settings_echo_stub_model_reference`; AI-06/AI-07 stubs replaced with real source-grep invariants; new D-08 `test_respond_catches_max_turns_exceeded_and_appends_cap_message` + D-10 `test_respond_closes_open_turn_in_finally_path`
- `services/backend/tests/test_chatkit_endpoint_smoke.py` — `mock_runner_streamed` extended to also patch `AgentFactory.build_triage`; new `_FakeModel` subclass of `agents.models.interface.Model`; new `real_runner_with_fake_llm` fixture; new `test_one_message_writes_thread_items_and_turns` (OBS-04)
- `services/backend/tests/test_attachment_validation.py` — 7 AgentKitContext ctor sites updated with `bus + crm` (lockstep)
- `services/backend/tests/test_chatkit_store.py` — 2 AgentKitContext ctor sites updated with `bus + crm` (lockstep)
- `.planning/phases/05-multi-agent-ai-core-persist-observability/deferred-items.md` — flag pre-existing lint errors out of scope

### Post-swap respond() body (excerpt)

```python
triage_agent = await AgentFactory(context.db_session).build_triage()
hooks = PersistRunHooks(context)
try:
    result = Runner.run_streamed(
        triage_agent,
        input_items,
        context=agent_context,
        run_config=RunConfig(
            model_settings=ModelSettings(temperature=0.0),
            handoff_input_filter=handoff_filters.remove_all_tools,
            nest_handoff_history=True,  # D-07 — verified present in 0.15.x
        ),
        hooks=hooks,
        max_turns=MAX_TURNS_PER_RUN,
    )
    async for event in stream_agent_response(agent_context, result):
        yield event
except MaxTurnsExceeded as exc:
    await hooks.close_open_turn_with_error(exc)
    await self.store.add_thread_item(thread.id, _build_cap_message(), context)
    return
except BaseException as exc:
    await hooks.close_open_turn_with_error(exc)
    raise
```

### Import diff in `app/chatkit/server.py`

Added:
```python
import uuid
from datetime import UTC, datetime

from agents.exceptions import MaxTurnsExceeded
from agents.extensions import handoff_filters
from chatkit.types import AssistantMessageItem  # for _build_cap_message

from app.agents.constants import MAX_TURNS_PER_RUN
from app.agents.factory import AgentFactory
from app.agents.hooks import PersistRunHooks
```

Removed:
```python
from agents import Agent  # no longer used after _echo_agent field deletion
```

### `nest_handoff_history` decision

Shipped as documented (D-07). Verified at execution time:
```bash
docker compose exec -T backend uv run python -c \
    "from agents import RunConfig; print(sorted(f for f in dir(RunConfig) if not f.startswith('_')))"
# Output included 'nest_handoff_history' alongside 'handoff_input_filter'
```
SDK version: `openai-agents` 0.15.x (the version installed in the running backend container as of execution time). The fallback path was prepared in code (the AI-07 nest test uses `pytest.skip()` if the field disappears in a future patch) but not exercised.

### `_build_cap_message()` ctor shape used

The `chatkit.types.AssistantMessageItem.__signature__` advertises `(id, thread_id, created_at)` only, but the pydantic v2 validator additionally requires `content` and `type`. Resolution: use `AssistantMessageItem.model_validate({...})` with the full dict so the validator accepts the construction without manually matching the (incomplete) `__init__` signature:

```python
return AssistantMessageItem.model_validate({
    "id": f"cap-{uuid.uuid4().hex[:12]}",
    "thread_id": "",  # filled by Store.add_thread_item per ChatKit contract
    "created_at": datetime.now(UTC),
    "type": "assistant_message",
    "content": [
        {
            "type": "output_text",
            "text": CAP_MESSAGE_TEXT,
            "annotations": [],
        },
    ],
})
```

Verified: `import` + `_build_cap_message()` returns a valid `AssistantMessageItem` whose `content[0].text` matches the locked D-08 wording.

### Fake-LLM helper import path used in `real_runner_with_fake_llm`

The 0.15.x SDK does NOT expose `agents.testing.FakeLLM` (the planner-suggested path A). Verified:
```bash
docker compose exec -T backend uv run python -c "import agents.testing"
# ModuleNotFoundError: No module named 'agents.testing'
```

Adopted strategy: build a minimal `_FakeModel` subclass of `agents.models.interface.Model` and inject it via `AgentFactory.build_triage` monkeypatch (returning an Agent whose `model` is the fake instance). The `agents.run_internal.turn_preparation.get_model` path returns `agent.model` directly when `isinstance(agent.model, Model)`, so no provider-level patching is needed.

`_FakeModel.stream_response()` yields:
1. `ResponseOutputItemDoneEvent` carrying a finalized `ResponseOutputMessage(role='assistant', ...)` so chatkit-python's `stream_agent_response` chain produces the SC5-load-bearing `ThreadItemDoneEvent`.
2. `ResponseCompletedEvent` carrying a `Response(usage=ResponseUsage(...))` so the SDK constructs a proper `ModelResponse` and triggers `on_llm_end` -> `on_agent_end` in PersistRunHooks.

Net OBS-04 effect: real `on_agent_start` (writes Turn row), real `on_llm_end` (accumulates tokens), real `on_agent_end` (closes Turn with content/duration_ms). +1 turns row asserted; +0 tool_calls (the fake doesn't emit any).

## Decisions Made

- Cap message `_build_cap_message()` uses `AssistantMessageItem.model_validate({...})` rather than the (incomplete) keyword constructor — the pydantic validator surface is the authoritative shape.
- OBS-04 fixture monkeypatches `AgentFactory.build_triage` instead of `MultiProvider.get_model` (simpler, avoids a global SDK patch, and Agent already accepts `Model` instances in its `model` field).
- `mock_runner_streamed` (Phase 4 fixture) extended to ALSO short-circuit `AgentFactory.build_triage` — required because `respond()` now calls it before `Runner.run_streamed`. Without this, Phase 4 SC5 tests fail with `agent_configs missing keys`. Per the plan's instruction the legacy fixture is preserved (not deleted) so Phase 4 tests retain their test semantics.
- Phase-4 echo-agent grep gates DELETED rather than inverted where the field is meaningfully gone (`test_echo_agent_has_locked_shape` checks an attribute that no longer exists). Replaced with `test_no_echo_agent_field_post_swap` asserting `not hasattr(server, '_echo_agent')`.
- `test_no_persistrunhooks_phase5_swap_preserved` INVERTED to `test_persistrunhooks_imported_post_swap` — the gate flipped meaning (was: forbid; now: require).
- The plan's referenced echo-stub test name was `test_echo_agent_built_with_settings_echo_stub_model` but the actual test in plan-05-03's renamed shape is `test_echo_agent_built_with_literal_model`. Replaced the actual existing test (Rule-3 deviation).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Cap-message ctor shape: kwargs vs model_validate**
- **Found during:** Task 2 (`_build_cap_message()` smoke)
- **Issue:** `AssistantMessageItem.__signature__` advertises only `(id, thread_id, created_at)` but the pydantic v2 validator requires `content` and `type`. The plan's verbatim `AssistantMessageItem(id=..., thread_id=None, created_at=..., content=[...])` raises `pydantic.ValidationError: content Field required`.
- **Fix:** Use `AssistantMessageItem.model_validate({"type": "assistant_message", "content": [...], ...})` instead. Field shape per `__annotations__` introspection.
- **Files modified:** `services/backend/app/chatkit/server.py`
- **Verification:** `docker compose exec -T backend uv run python -c "from app.chatkit.server import _build_cap_message; print(_build_cap_message().content[0].text)"` matches the D-08 locked wording.
- **Committed in:** `38d248e`

**2. [Rule 3 - Blocking] AgentFactory.build_triage missing in test DB context**
- **Found during:** Task 3 (Phase 4 SC5 tests under post-swap respond())
- **Issue:** With the swap landed, `respond()` calls `AgentFactory(context.db_session).build_triage()` BEFORE the Runner. The existing `mock_runner_streamed` fixture monkeypatches `Runner.run_streamed` but the AgentFactory call happens earlier and fails: `agent_configs missing keys ['catalog', 'order', 'returns', 'triage']` (test DB is not seeded).
- **Fix:** Extend `mock_runner_streamed` to also monkeypatch `app.agents.factory.AgentFactory.build_triage` to return a stub Agent with no DB read. New OBS-04 test uses a separate fixture (`real_runner_with_fake_llm`) that takes the same approach but with a real `_FakeModel` instance so PersistRunHooks lifecycle methods fire.
- **Files modified:** `services/backend/tests/test_chatkit_endpoint_smoke.py`
- **Verification:** Both Phase-4 SC5 tests + the new OBS-04 test pass (`tests/test_chatkit_endpoint_smoke.py` 3 passed).
- **Committed in:** `0eaf41b`

**3. [Rule 1 - Bug] AgentKitContext ctor sites in 2 unrelated test files**
- **Found during:** Task 3 (full suite run after the dataclass extension)
- **Issue:** `tests/test_attachment_validation.py` (7 ctor sites) and `tests/test_chatkit_store.py` (2 ctor sites) construct `AgentKitContext` directly without `bus + crm`. Failed with `TypeError: AgentKitContext.__init__() missing 2 required positional arguments`.
- **Fix:** Bulk-update all 9 sites with `bus=ConversationBus(), crm=CrmClient(http=httpx.AsyncClient())`. Added `import httpx` + `from app.crm.client import CrmClient` + `from app.pubsub.bus import ConversationBus` at top of each file (or in the helper function for test_chatkit_store.py).
- **Files modified:** `services/backend/tests/test_attachment_validation.py`, `services/backend/tests/test_chatkit_store.py`
- **Verification:** Full suite passes (192 passed, 1 skipped — the skip is unrelated `test_no_crm_import.py`).
- **Committed in:** `0eaf41b`

**4. [Rule 1 - Bug] _FakeModel TypeError: not a Model instance**
- **Found during:** Task 3 (running OBS-04 test for the first time)
- **Issue:** `Agent.__post_init__` does `isinstance(self.model, Model)` — a duck-typed `_FakeModel` (no inheritance) raises `TypeError: Agent model must be a string, Model, or None, got _FakeModel`.
- **Fix:** Subclass `agents.models.interface.Model` directly. The ABC has 2 abstract methods (`get_response`, `stream_response`); both are implemented (`get_response` raises `NotImplementedError` since Runner.run_streamed only uses `stream_response`).
- **Files modified:** `services/backend/tests/test_chatkit_endpoint_smoke.py`
- **Verification:** `tests/test_chatkit_endpoint_smoke.py::test_one_message_writes_thread_items_and_turns` GREEN.
- **Committed in:** `0eaf41b`

**5. [Rule 2 - Missing Critical] Plan 05-05 # type: ignore cleanup**
- **Found during:** Task 3 (mypy across `app/`)
- **Issue:** Plan 05-05 left 6 `# type: ignore[attr-defined]` markers on `self._ctx.bus.publish(...)` calls in `app/agents/hooks.py` because `AgentKitContext.bus` didn't exist yet. Once Plan 05-08 Task 1 lands the dataclass extension, these markers become "Unused type: ignore" mypy errors. The plan's parallel_execution hand-off note explicitly requested this cleanup.
- **Fix:** Replaced all 6 `# type: ignore[attr-defined]` comments with `# Plan 05-08 D-19: bus is now a typed AgentKitContext field`. Updated the module docstring note.
- **Files modified:** `services/backend/app/agents/hooks.py`
- **Verification:** `uv run mypy app/` — 0 errors.
- **Committed in:** `0eaf41b`

---

**Total deviations:** 5 auto-fixed (1 Rule 1, 2 Rule 2, 2 Rule 3 — all expected lockstep concerns or known SDK shape gaps).
**Impact on plan:** None of the deviations expanded scope — they kept the plan's success criteria met under the live SDK shape. The lockstep ctor updates (#3) are essentially Wave-3 lockstep cleanup that the plan's `read_first` for Task 3 hinted at via the conftest discussion.

## Issues Encountered

- Pre-existing lint errors (13) in unrelated files (alembic migrations, app/agents/seed.py, app/crm_tools/order.py, app/settings.py, tests/test_models_catalog.py). Documented in `.planning/phases/05-multi-agent-ai-core-persist-observability/deferred-items.md`. None of them touch this plan's surface; they should be addressed by a Phase 8 lint sweep.
- The plan's verification block references `make test-tool-schemas`, but that target does not exist in the Makefile — `tests/test_tool_schemas.py` was populated as part of Plan 05-07 but no Makefile target wraps it. Out of scope for this plan; the test file is uncommitted in the worktree (Plan 05-07's executor did not commit it).
- Pytest cache permission warnings (`/app/pytest-cache-files-*: Permission denied`) — pre-existing (Phase 1 / Phase 8 docker-hardening item); does not affect test outcomes.

## User Setup Required

None — no external service configuration required. The OBS-04 verification harness uses an in-process fake LLM; no OpenAI API key needed for the test path.

## Next Phase Readiness

Phase 5 close gates that this plan owned:

- [x] AI-06 (no SDK Session passed to Runner)
- [x] AI-07 (max_turns + handoff filter + nest_handoff_history)
- [x] OBS-04 (1 user message → +1 turns + +0 tool_calls + +1 thread + +2 items in same per-turn unit)
- [x] CHAT-03 (`conversations_total.inc()` wired)
- [x] D-08 cap message + D-10 finally cleanup
- [x] D-19 5-field AgentKitContext + 3-site ctor wiring
- [x] Plan 05-05 hand-off cleanup (6 type-ignore markers removed)

### Hand-off notes for Phase 6 (Admin REST + WS)

- `app.state.bus` is now driven by REAL `Turn` / `ToolCall` / `Handoff` events from `PersistRunHooks` — verified via `test_one_message_writes_thread_items_and_turns` (the on_agent_start/on_llm_end/on_agent_end lifecycle methods fire end-to-end).
- Admin REST `GET /api/admin/conversations/{id}` can `SELECT * FROM turns + tool_calls JOIN ON turn_id WHERE conversation_id=?` — the data source is wired.
- WS-04 fan-out source is fully ready: subscribe to `app.state.bus.subscribe(conversation_id)` and forward events.
- The 4-event `ConversationEvent` discriminated union (`TurnStarted`, `TurnCompleted`, `Handoff`, `ToolCallStarted`, `ToolCallCompleted`) is the published surface — see `app/pubsub/events.py` (Plan 05-02).
- Phase-4 SC5 invariant (`+1 thread, +2 items per ChatKit POST`) PRESERVED end-to-end through Phase 5; the OBS-04 test re-verifies it alongside the new +1 turns assertion.

### Hand-off notes for Phase 8 (Demo + Observability)

- `conversations_total` Prometheus counter now increments per `POST /api/chatkit/session`. Combined with `turns_total` (from PersistRunHooks `on_agent_end`) and `ai_tool_call_duration_seconds` (from `on_tool_end`), the Grafana volume + tool-usage panels (Phase 8) can pull live data without further wiring.
- `MaxTurnsExceeded` events surface as `Turn.error = "MaxTurnsExceeded"` in `turns` rows — admin Phase 6 conversation-detail can render the locked D-08 user message + the actual error tag side-by-side without leaking internals.

## Self-Check: PASSED

All claimed files exist:
- `services/backend/app/chatkit/context.py` (5-field dataclass; verified by Read)
- `services/backend/app/chatkit/server.py` (post-swap; verified by Read)
- `services/backend/app/api/chatkit.py` (3 ctor sites + conversations_total.inc; verified by grep)
- `services/backend/app/agents/hooks.py` (6 type-ignore removed; verified by mypy clean)
- `services/backend/tests/test_chatkit_context.py` (5-field assertion; verified by pytest)
- `services/backend/tests/test_chatkit_server.py` (AI-06/07 + D-08/10 invariants; verified by pytest)
- `services/backend/tests/test_chatkit_endpoint_smoke.py` (OBS-04 GREEN; verified by pytest)
- `services/backend/tests/test_attachment_validation.py` (9 ctor updates lockstep; verified by pytest)
- `services/backend/tests/test_chatkit_store.py` (ctor updates lockstep; verified by pytest)
- `.planning/phases/05-multi-agent-ai-core-persist-observability/deferred-items.md` (created)

All claimed commits exist:
- `5d6aa79` (Task 1) — verified via `git log --oneline`
- `38d248e` (Task 2) — verified via `git log --oneline`
- `0eaf41b` (Task 3) — verified via `git log --oneline`

Test suite passes: 192 passed, 1 skipped (unrelated CRM import test) — verified by `uv run pytest -q`.

Mypy clean: `uv run mypy app/` returns "Success: no issues found in 58 source files".

Lint clean (within scope): the 5 files this plan modified (`app/chatkit/context.py`, `app/chatkit/server.py`, `app/api/chatkit.py`, `app/agents/hooks.py`, the 5 test files) all pass `ruff check`. Pre-existing lint errors in 6 untouched files documented in `deferred-items.md`.

---
*Phase: 05-multi-agent-ai-core-persist-observability*
*Plan: 08*
*Completed: 2026-05-04*
