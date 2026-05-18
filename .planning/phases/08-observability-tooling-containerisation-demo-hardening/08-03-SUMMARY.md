---
phase: 08-observability-tooling-containerisation-demo-hardening
plan: 03
subsystem: backend
tags: [phase-8, mock-llm, agents-swap, streamer, scenarios, integration-tests, tdd]

# Dependency graph
requires:
  - phase: 08-observability-tooling-containerisation-demo-hardening (plan 01)
    provides: settings.mock_llm boolean field (BEND-08 production-refusal guard); Probe 2 verified MockRunResultStreaming 4-attribute surface; Probe 3 verified PersistRunHooks callback signatures.
  - phase: 04-chatkit-integration (plan 04-07)
    provides: services/backend/app/chatkit/server.py::respond() — the single Runner.run_streamed call site that this plan wraps in an if/else.
  - phase: 05-agents-persist-run-hooks
    provides: PersistRunHooks (the four async callbacks the streamer invokes); AgentKitContext shape (db_session, user_session.conversation_id, bus).
provides:
  - app/mock_llm/__init__.py + streamer.py + scenarios.py — Phase 8 MOCK_LLM=1 deterministic-pacing fake.
  - mock_run_streamed free function (NOT a Runner subclass — CLAUDE.md compliance) with the four-attribute MockRunResultStreaming return surface from Probe 2.
  - Seven Ukrainian-locale MockScenario constants for POL-01 seeder (Plan 04) and TEST-04 Playwright (Plan 06) consumption.
  - app/chatkit/server.py — single ``if settings.mock_llm:`` conditional wrapping the existing Runner.run_streamed call (Phase 5 swap-point invariant preserved — Runner.run_streamed( count == 1).
  - tests/test_chatkit_server_mock_llm_swap.py — 3 swap tests (real-runner / mock-streamer / kwarg-shape preservation).
  - tests/integration/__init__.py + conftest.py + test_mock_llm_streamer.py — 2 contract tests asserting PersistRunHooks invocation produces ≥1 turns row + ≥1 tool_calls row (Pitfall #3 mitigation).
affects: [08-04, 08-05, 08-06, 08-07, 08-08]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "MOCK_LLM swap pattern: ``if settings.mock_llm: from app.mock_llm.streamer import mock_run_streamed; mock_run_streamed(...) else: Runner.run_streamed(...)`` — local import inside the True arm keeps the production hot path (mock_llm=False) free of the app.mock_llm import cost; identical kwarg surface on both branches (verified by test_swap_preserves_run_config_kwargs)."
    - "Free-function mock pattern (NOT subclass): mock_run_streamed is a free function returning MockRunResultStreaming — the four attributes (stream_events, new_items, context_wrapper.usage, is_complete) match the surface Probe 2 in Plan 01 documented as sufficient. Subclassing Runner / RunResultStreaming would couple the fake to ~30 private SDK fields and break across minor versions (CLAUDE.md 'don't wrap Agents SDK primitives' contract preserved at the grep-gate level: grep -cE 'class .*\\(Runner\\)' streamer.py == 0)."
    - "Pitfall #3 contract test pattern: a SpyHooks wrapper records every callback name while delegating to a real PersistRunHooks bound to the test session; assertions cover both the call log (order + multiplicity) and the persisted state (turns count + tool_calls count under expected conversation_id). Catches the empty-turns-table failure mode at integration time instead of in admin Conversation Detail at demo time."

key-files:
  created:
    - "services/backend/app/mock_llm/__init__.py"
    - "services/backend/app/mock_llm/streamer.py"
    - "services/backend/app/mock_llm/scenarios.py"
    - "services/backend/tests/test_chatkit_server_mock_llm_swap.py"
    - "services/backend/tests/integration/__init__.py"
    - "services/backend/tests/integration/conftest.py"
    - "services/backend/tests/integration/test_mock_llm_streamer.py"
  modified:
    - "services/backend/app/chatkit/server.py (single Runner.run_streamed call site wrapped in if/else + from app.settings import settings)"

key-decisions:
  - "Tool-context shim shape: PersistRunHooks.on_tool_start reads context.tool_call_id (key for _open_tools dict) AND context.tool_arguments (JSON-string for IN-01 argument capture). The streamer builds a SimpleNamespace per tool call with tool_call_id=f'mock-tool-{idx}-{name}' and tool_arguments=json.dumps(args), preserving the outer agent_context as .context. Result is that PersistRunHooks records non-empty arguments_json on every tool call — the integration test asserts ≥1 tool_calls row but mirrored production behaviour comes for free."
  - "Empty-stream iteration in swap tests: the _StubStreamingResult sentinel exposes an async generator that yields nothing (empty stream_events). Sufficient for the swap tests (which assert which function is called, not what it emitted) and keeps the HTTP round-trip fast (~10ms per test instead of ~200ms+ if real assistant deltas streamed). new_items=[] and context_wrapper.usage.input_tokens=0 short-circuit Phase 7.4 D-01 post-stream INSERT + M5 token metric without raising."
  - "Integration test conftest is minimal: parent tests/conftest.py fixtures (session, seed_conversation) auto-discover via pytest's nested-conftest mechanism. No duplication of engine / sessionmaker / TRUNCATE machinery. The integration/ folder name signals layer intent (full hook → DB → bus pipeline) rather than fixture-shape difference."
  - "TDD ordering: Task 1 ran a real RED commit (failing ImportError on the missing app.mock_llm module) before the GREEN commit added the module + the swap. Task 2's integration tests passed on first run because Task 1's GREEN already correctly implemented the hook invocation contract — committing as a single test commit (no synthetic RED) is the principled outcome for a contract test against a correctly-implemented dependency."

patterns-established:
  - "Phase 8 mock_run_streamed surface: free function returning a four-attribute stand-in. Plan 04's seeder + Plan 06's Playwright + future MOCK_LLM consumers add scenarios to scenarios.py and pass them via the kwarg-only `scenario` parameter (default None → _infer_scenario picks by user-text keyword); they do NOT touch the streamer module."
  - "Integration tests live under tests/integration/. Parent conftest fixtures auto-discover. The folder is the contract for 'tests that exercise more than one layer end-to-end against a real Postgres' — pure-unit tests stay at tests/. Plans 04-06 add more integration tests in the same folder."
  - "Tool-call activity in the fake is shape-faithful: PersistRunHooks records arguments_json (parsed from the JSON string) and result_json (parsed from the JSON string), producing tool_calls rows admin REST can render identically to live conversations. Seeded conversations (Plan 04) and Playwright conversations (Plan 06) therefore look the same in admin Conversation Detail as production conversations."

requirements-completed: [TEST-01, TEST-04]

# Metrics
duration: 5min
completed: 2026-05-18
---

# Phase 08 Plan 03: MOCK_LLM Streamer + Swap Summary

**Phase 8 MOCK_LLM=1 fake landed at services/backend/app/mock_llm/ — a free-function ``mock_run_streamed`` returning a four-attribute MockRunResultStreaming stand-in plus seven Ukrainian-locale MockScenario constants — and the single ``Runner.run_streamed`` call site in app/chatkit/server.py is now wrapped in ``if settings.mock_llm`` with both branches passing the identical kwarg surface; five tests (3 swap + 2 integration) pin the contract Plans 04 and 06 will rely on.**

## Performance

- **Duration:** 5 min wall-clock (RED commit 10:30:22 → final commit 10:35:40)
- **Started:** 2026-05-18T10:30:22Z (RED commit)
- **Completed:** 2026-05-18T10:35:40Z
- **Tasks:** 2 (Task 1 RED + GREEN; Task 2)
- **Files modified:** 8 (7 created + 1 modified)

## Accomplishments

- **MOCK_LLM=1 fake shipped (Pattern 4 from RESEARCH):** ``services/backend/app/mock_llm/streamer.py`` exposes ``mock_run_streamed`` as a free function returning ``MockRunResultStreaming`` whose four attributes (``stream_events``, ``new_items``, ``context_wrapper.usage``, ``is_complete``) match the surface Probe 2 in Plan 08-01 documented as sufficient. ``stream_events()`` invokes ``hooks.on_agent_start`` / ``on_tool_start`` / ``on_tool_end`` / ``on_agent_end`` in scenario order with deterministic ``asyncio.sleep`` pacing (50 ms per assistant-text delta, 200 ms per tool call, optional ``duration_jitter_ms`` outlier).
- **Seven Ukrainian scenarios shipped:** ``services/backend/app/mock_llm/scenarios.py`` exports ``SCENARIO_ORDER_STATUS``, ``SCENARIO_SEARCH_PRODUCT``, ``SCENARIO_CANCEL_NONEXISTENT``, ``SCENARIO_RETURN_INITIATE``, ``SCENARIO_ATTACHMENT``, ``SCENARIO_LONG_MULTI_TURN``, ``SCENARIO_SLOW_TOOL`` — covering the Pitfall #17 outlier mix (slow-tool turn, attachment turn, cancelled-non-existent, returns flow, very long conversation, plus the two base flows).
- **Single-conditional swap landed at the call site:** ``services/backend/app/chatkit/server.py`` L479 now has ``if settings.mock_llm:`` branching to ``mock_run_streamed`` (local import inside the True arm) vs. the existing ``Runner.run_streamed`` call. Both branches share an extracted ``_run_config = RunConfig(...)`` so the kwarg surface is provably identical (verified by ``test_swap_preserves_run_config_kwargs``). Phase 5 swap-point invariant preserved: ``grep -c 'Runner\.run_streamed('`` against the source returns exactly 1.
- **Three swap tests green:** ``tests/test_chatkit_server_mock_llm_swap.py`` asserts (a) ``settings.mock_llm=False`` calls Runner.run_streamed exactly once and mock_run_streamed zero times, (b) ``settings.mock_llm=True`` flips the counts, (c) both branches present the same kwarg keys (``context`` / ``hooks`` / ``max_turns`` / ``run_config``) with matching ``max_turns`` value. Tests drive a full POST /api/chatkit round-trip with both call sites monkeypatched — mirroring the existing ``tests/test_chatkit_endpoint_smoke.py`` pattern.
- **Two integration tests green (Pitfall #3 contract):** ``tests/integration/test_mock_llm_streamer.py`` drives ``mock_run_streamed`` directly with a real ``PersistRunHooks`` bound to the test session and a ``SpyHooks`` wrapper that records every callback. Asserts the four hooks fire in order for ``SCENARIO_ORDER_STATUS`` AND ≥ 1 ``turns`` row + ≥ 1 ``tool_calls`` row are persisted under the expected conversation_id; for ``SCENARIO_ATTACHMENT`` (zero tool calls) the agent hooks fire, the tool hooks do NOT, and zero ``tool_calls`` rows result. Closes Pitfall #3 (empty-turns-table failure mode) at integration time instead of in admin Conversation Detail at demo time.
- **CLAUDE.md compliance verified at the grep-gate level:** ``grep -cE 'class .*\(Runner\)' services/backend/app/mock_llm/streamer.py`` returns 0 — no Runner subclass. ``grep -c '^def mock_run_streamed' streamer.py`` returns 1 — free function. Probe 2's structural duck-type decision (locked in Plan 08-01) is enforced.
- **No regressions:** Full backend suite 363 passed + 1 skipped (was 358 + 1 pre-plan; +5 new tests = exact). Existing ``test_phase_5_swap_point_is_two_lines`` still PASSED with the new if/else block.

## Task Commits

Each task was committed atomically; Task 1 followed the TDD RED/GREEN cycle:

1. **Task 1 RED:** ``a89d277`` — ``test(08-03): add failing tests for MOCK_LLM swap at chatkit/server.py`` (3 swap tests failing with ``ImportError: No module named 'app.mock_llm'``).
2. **Task 1 GREEN:** ``46e94c0`` — ``feat(08-03): add app.mock_llm package + chatkit/server.py MOCK_LLM swap`` (streamer.py + scenarios.py + __init__.py + chatkit/server.py edit; 3 swap tests pass, 358 → 361 backend tests).
3. **Task 2:** ``5542999`` — ``test(08-03): add integration test enforcing PersistRunHooks contract on mock_run_streamed`` (integration/__init__.py + conftest.py + test_mock_llm_streamer.py; 2 integration tests pass on first run because Task 1's GREEN already correctly implemented the hook invocation contract, 361 → 363 backend tests).

## Files Created/Modified

**Created (7):**
- ``services/backend/app/mock_llm/__init__.py`` — Module marker with a 1-line docstring.
- ``services/backend/app/mock_llm/streamer.py`` — ``mock_run_streamed`` free function, ``MockRunResultStreaming`` stand-in, ``MockScenario`` dataclass, ``_infer_scenario`` keyword router, deterministic pacing constants.
- ``services/backend/app/mock_llm/scenarios.py`` — Seven ``MockScenario`` constants in Ukrainian.
- ``services/backend/tests/test_chatkit_server_mock_llm_swap.py`` — 3 swap tests + ``_StubStreamingResult`` helper + ``_install_stub_triage`` helper.
- ``services/backend/tests/integration/__init__.py`` — Python package marker.
- ``services/backend/tests/integration/conftest.py`` — Minimal docstring-only file documenting that parent fixtures auto-discover.
- ``services/backend/tests/integration/test_mock_llm_streamer.py`` — 2 integration tests + ``SpyHooks`` wrapper + ``_build_agent_kit_context`` / ``_build_stub_agent`` helpers.

**Modified (1):**
- ``services/backend/app/chatkit/server.py`` — Added ``from app.settings import settings`` import; wrapped the single ``Runner.run_streamed`` call at L479 in ``if settings.mock_llm:`` with both branches sharing an extracted ``_run_config = RunConfig(...)``.

## Decisions Made

See ``key-decisions`` frontmatter. Three plan-level decisions affect later phases:

1. **Tool-context shim shape** — the streamer builds a SimpleNamespace per tool call carrying ``tool_call_id`` + ``tool_arguments`` (JSON string) + the outer agent context. PersistRunHooks records non-empty ``arguments_json`` automatically (IN-01 argument capture path stays unchanged).
2. **Empty-stream iteration in swap tests** — the ``_StubStreamingResult`` returns an empty async generator. Sufficient because swap tests only care which function was called; full-shape streams stay the integration test's job.
3. **Minimal integration conftest** — parent ``tests/conftest.py`` fixtures auto-discover via pytest's nested-conftest mechanism. No fixture duplication.

## Deviations from Plan

### Plan-text drift (non-blocking)

**1. [Note — plan-text drift] Acceptance gate ``grep -c 'Runner.run_streamed'`` plan text vs. semantic intent**

- **Found during:** Task 1 GREEN verification.
- **Issue:** The plan's acceptance criterion says ``grep -c 'Runner.run_streamed' services/backend/app/chatkit/server.py`` returns exactly 1 (preserves the single call site invariant). The file already had 3 docstring mentions of ``Runner.run_streamed`` pre-edit (lines 33 / 231 / 251); Task 1's edit added 1 more comment mention (line 475), bringing the literal-substring count to 5. The actual call-site invariant is ``grep -c 'Runner\.run_streamed('`` (with the opening paren) — which returns exactly 1.
- **Action:** No code change. The load-bearing invariant ``test_phase_5_swap_point_is_two_lines`` uses ``re.findall(r"Runner\.run_streamed\(", src)`` and PASSED post-edit. Documented here so future plan-text revisions can tighten the gate to ``Runner\.run_streamed\(``.
- **Impact:** Zero — the call-site count is exactly 1 (the load-bearing semantic intent); the literal-substring count of 5 reflects 4 docstring/comment mentions + 1 call.

### Auto-fixed Issues

None — both tasks executed as written. The only nuance was deciding to commit Task 2 as a single ``test()`` commit (no synthetic RED) because Task 1's GREEN already satisfied the hook invocation contract; Task 2 is a contract verification test and passed on first run. Documented in the task commit message.

---

**Total deviations:** 0 auto-fixed + 1 plan-text observation (non-blocking).
**Impact on plan:** No scope creep; the single call-site invariant is preserved per the existing ``test_phase_5_swap_point_is_two_lines`` gate.

## Issues Encountered

- **Plan-text gate drift on ``grep -c 'Runner.run_streamed'``** — literal-substring count is 5 post-edit (4 docstring/comment mentions + 1 call) but the load-bearing invariant is the call count (``Runner\.run_streamed\(``) == 1, which PASSES. Future plan-text revisions should tighten the gate. Documented above and in the SUMMARY's key-decisions frontmatter.

## User Setup Required

None — no external service configuration required. The plan ships entirely inside the backend container; ``settings.mock_llm`` already defaults to ``False`` (Plan 08-01 default), so production behaviour is unchanged until ``MOCK_LLM=1`` is set in ``.env`` for Plan 04's seed run and Plan 06's Playwright runs.

## Next Phase Readiness

- **Plans 08-04 through 08-08 are unblocked:**
  - Plan 04 (demo conversation seed POL-01/02): can import ``mock_run_streamed`` + the seven ``MockScenario`` constants and drive seeded conversations through the full PersistRunHooks + ConversationBus pipeline; the integration test contract guarantees normalised Turn + ToolCall rows.
  - Plan 05 (cassette layer TEST-05): independent of the streamer; runs against real ``Runner.run_streamed`` paths.
  - Plan 06 (Playwright TEST-04): can rely on the deterministic 50 ms delta pacing + the ``[data-msg-status="complete"]`` selector from Plan 08-01 Probe 1.
  - Plans 07-08 (FORK_CHECKLIST + DEMO.md + deviation tests): independent of the streamer; can reference docs/testing/llm-mocking.md (the canonical Phase 8 mock strategy doc).

- **Macroscopic project posture:** The MOCK_LLM swap is the single boolean toggle separating production behaviour from demo / test behaviour. ``settings.mock_llm=False`` (the default) keeps the production hot path free of any app.mock_llm import cost; ``settings.mock_llm=True`` enables deterministic-pacing fakes for seed + Playwright. BEND-08 production-refusal guard (Plan 08-01) prevents the toggle from being enabled under ``ENVIRONMENT=production``.

- **No blockers.** Full backend suite 363 passed + 1 skipped (was 358 + 1 pre-plan; +5 new tests; zero regressions). All five plan-level success criteria met: package exists, single swap conditional, 7 scenarios, 5 tests pass, no Runner subclass, PersistRunHooks contract enforced.

## Self-Check: PASSED

All 8 files exist on disk (7 created + 1 modified). All 3 commit hashes (``a89d277``, ``46e94c0``, ``5542999``) are present in ``git log --oneline``. No missing items.

---
*Phase: 08-observability-tooling-containerisation-demo-hardening*
*Completed: 2026-05-18*
