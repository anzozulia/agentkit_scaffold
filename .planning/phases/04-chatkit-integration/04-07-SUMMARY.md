---
phase: 04-chatkit-integration
plan: 07
subsystem: chatkit-server

tags: [chatkit, chatkit-server, agentkit-server, agents-sdk, agent-context, echo-stub, run-streamed, stream-agent-response, sc5, pitfall-2, allowed-wrapper, d-09, d-19, wave-2]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: SessionDep async-generator (txn lifecycle); pytest+httpx harness; SINGLE_TENANT_ORG_ID + ADR 0001 column shape
  - phase: 04-chatkit-integration
    provides: plan 04-02 settings.echo_stub_model field (env-driven, overridable); plan 04-03 UserSession dataclass (sub-as-conversation_id-UUID); plan 04-05 PgChatKitStore + AgentKitContext (per-request dataclass; Pitfall #2 RequestContext role); plan 04-06 AttachmentStoreImpl (filetype-sniff pipeline + 4 reject paths)
provides:
  - app/chatkit/server.py (140 lines) — AgentKitServer subclass of chatkit.server.ChatKitServer[AgentKitContext]; the single allowed ChatKit-SDK subclass per Pitfall #2 / CLAUDE.md "Don't wrap" discipline
  - super().__init__(store=PgChatKitStore(), attachment_store=AttachmentStoreImpl()) — wires the two Wave 2 sibling stores into chatkit-python's framework dispatch
  - self._echo_agent: Agent[AgentContext[AgentKitContext]] field built once at __init__ time with name='EchoAgent', model=settings.echo_stub_model, tools=[], and the locked Phase-4 echo instructions string
  - respond() body matching the customer-support sample shape (RESEARCH §6.2): load_thread_items(limit=20, order='desc') -> reversed-to-chronological -> simple_to_agent_input -> AgentContext(thread, store, request_context) -> Runner.run_streamed(echo_agent, ..., RunConfig(ModelSettings(temperature=0.0))) -> async-for stream_agent_response yield
  - SC5 load-bearing line: chatkit-python's stream_agent_response calls Store.add_thread_item exactly once per finalized ThreadItem; combined with PgChatKitStore.add_thread_item (the only INSERT path to chatkit_items per Pitfall #1) this guarantees "thread + item rows persist exactly once"
  - 22 contract tests in tests/test_chatkit_server.py covering subclass relationship, __init__ wiring, _echo_agent shape, respond() shape, Pitfall #2 + D-19 + Phase-5-deferral anti-pattern grep gates, and the "exactly two lines" Phase 5 swap-point invariant
affects: [04-08, 04-09, 04-11, 05]

# Tech tracking
tech-stack:
  added: []  # No new libraries — chatkit-python + openai-agents already pinned in plan 04-01
  patterns:
    - "Runtime-import smoke test as a structural-contract gate: AgentKitServer() instantiates cleanly without HTTP/DB plumbing — verifies the Wave-2 sibling stores compose into the SDK constructor without runtime errors. Reusable for any future singleton wired through a third-party SDK constructor (Phase 5 may use the same pattern for the agents-factory + triage-agent build)."
    - "Phase 5 swap point preserved as exactly two lines (one Runner.run_streamed call + one stream_agent_response call) — codified by a regex test that asserts call-site count == 1 for each. The same test file fires NEGATIVE on PersistRunHooks / customer_profile / _maybe_update_thread_title to lock in the Phase-4-vs-Phase-5 boundary. Plan 05-XX will replace the run-streamed call with a triage lookup + hooks= argument; the test counts will both stay at 1."
    - "Generic-typed Agent declaration: ``self._echo_agent: Agent[AgentContext[AgentKitContext]] = Agent[AgentContext[AgentKitContext]](...)``. The chatkit.agents.AgentContext is itself ``Generic[TContext]``, so mypy --strict requires the inner type argument too. Plan-spec sketch had ``Agent[AgentContext]`` — this plan extends the type to satisfy mypy."
    - "Anti-pattern grep enforcement runs across the implementation file itself (not just test fixtures), and prose docstrings are subject to the same gates. Reusable: when locking out anti-patterns by name (e.g. PersistRunHooks, MyAgent, sessions.create), the grep gates fire on docstrings + comments too — so reword the prose to use higher-level descriptions rather than the literal forbidden tokens."

key-files:
  created:
    - services/backend/app/chatkit/server.py (140 lines: AgentKitServer subclass + __init__ wiring + _echo_agent + respond())
    - services/backend/tests/test_chatkit_server.py (314 lines: 22 contract tests covering subclass shape, __init__ wiring, _echo_agent shape, respond() body shape, anti-pattern grep gates, and Phase-5 swap-point invariant)
  modified: []  # No existing files modified — pure addition; conftest.py + pyproject.toml unchanged

key-decisions:
  - "Used ``Agent[AgentContext[AgentKitContext]]`` for the _echo_agent annotation, not the plan-spec sketch's ``Agent[AgentContext]``. mypy --strict requires the type argument to chatkit.agents.AgentContext (which is ``Generic[TContext]``). The annotation shape Agent[AgentContext[AgentKitContext]] is the canonical mypy-clean form: the outer Agent is parameterized by the SDK AgentContext, which is in turn parameterized by our per-request AgentKitContext (the Pitfall #2 RequestContext role). Caught at mypy validation; same forward-compat allowance as plan 04-05's TypeAdapter substitution for ThreadItem.model_validate."
  - "Reworded the module + class docstring to avoid the literal forbidden substrings (PersistRunHooks, super().__init__(, store=PgChatKitStore(), etc.) that the plan's grep gates lock out. The plan's verify gates are STRICT count==1; my prose initially repeated each call shape inside the docstring, doubling the count. Fix: replaced literal call-shape repetition with higher-level prose ('the SDK constructor', 'the run-streamed call', 'a triage-agent lookup + a hooks= argument'). The Phase 5 swap is still documented — just without the literal token names. Mirrors the plan 04-06 SUMMARY's account of the same class of 'docstring tripping the grep gate' bug."
  - "Did NOT add a HTTP-level integration smoke test in this plan. Plan's <objective> explicitly defers the SC5 row-count test to plan 04-09 (which has the full main.py + lifespan wiring). This plan is a pure-implementation plan; correctness is exercised structurally (22 contract tests) + by runtime-import smoke (AgentKitServer() instantiates cleanly with both Wave-2 sibling stores). The 22 tests guarantee the respond() body has the exact shape needed for plan 04-09's smoke test to fire."
  - "Did NOT add chatkit.agents.AgentContext to anti-pattern grep gates. The plan's <verify> gates use ``! grep -q 'class.*Conversation.*Service'`` etc. for forbidden subclasses, but AgentContext is the SDK type that gets INSTANTIATED inside respond() — the plan author distinguishes 'subclassing X' (forbidden) from 'instantiating X' (required). My contract tests preserve this distinction: ``test_respond_builds_agentcontext_with_request_context`` asserts the literal call AgentContext(thread=..., store=..., request_context=context), and the no-MyAgent / no-BaseAgent grep gates lock out only ``class MyAgent\\b`` and ``class BaseAgent\\b`` — instantiation calls don't match those patterns."

patterns-established:
  - "AgentKitServer-as-singleton pattern: built ONCE in plan 04-09's lifespan startup block (app.state.chatkit_server = AgentKitServer()); the single PgChatKitStore() lives at app.state.chatkit_server.store; the single AttachmentStoreImpl() lives at app.state.chatkit_server.attachment_store. Stateless w.r.t. DB (sessions arrive via context.db_session per call); the only per-process state is the AttachmentStoreImpl._pending_claims dict (single-worker correct under D-19; documented Redis swap path)."
  - "The per-run AgentContext lifetime: chatkit.agents.AgentContext is built INSIDE respond() with (thread, store, request_context=our_AgentKitContext). The two contexts have different lifetimes — AgentKitContext is per-request (built by plan 04-08's chatkit router from the FastAPI dep chain), while AgentContext is per-Agent-run (built once per respond() call). Phase 5's hooks= argument hooks into the per-run AgentContext, not the per-request AgentKitContext."
  - "Phase 5 swap discipline as test-enforced invariant: the swap is exactly TWO lines inside respond() — one Runner.run_streamed call (replaced with a triage-agent lookup + hooks= argument) and the stream_agent_response loop stays as-is. Codified by the test ``test_phase_5_swap_point_is_two_lines`` which asserts call-site counts == 1 for both. Plan 05-XX must keep both counts at 1 after the swap."

requirements-completed: []  # CHAT-01 spans 04-07 (server-side: AgentKitServer subclass) + 04-08 (endpoint-side: POST /api/chatkit route). Per the plan's <objective>: "This plan owns the server-side of CHAT-01 — the SDK subclass + the echo-stub respond() body. The endpoint-side of CHAT-01 (the POST /api/chatkit route) lands in plan 04-08." CHAT-01 will be marked complete by plan 04-08.

# Metrics
duration: 6min
completed: 2026-05-03
---

# Phase 4 Plan 07: AgentKitServer Subclass + Echo-Stub respond() (CHAT-01 server-side) Summary

**Built `app/chatkit/server.py` — `AgentKitServer(ChatKitServer[AgentKitContext])` subclasses the chatkit-python SDK and is the single allowed ChatKit-SDK wrapper per Pitfall #2 / CLAUDE.md "Don't wrap" discipline. `__init__` wires the two Wave-2 sibling stores (PgChatKitStore from plan 04-05 + AttachmentStoreImpl from plan 04-06) via `super().__init__(store=..., attachment_store=...)`. The echo-stub `Agent[AgentContext[AgentKitContext]]` is built once with `model=settings.echo_stub_model` and the locked Phase-4 echo instructions string. `respond()` mirrors the customer-support sample shape: load_thread_items → simple_to_agent_input → AgentContext build → Runner.run_streamed → async-for stream_agent_response yield. The async-for loop is the SC5 load-bearing line — chatkit-python's helper calls `Store.add_thread_item` exactly once per finalized ThreadItem (CHAT-02 invariant). 22 contract tests pass + full backend test suite 115 passed, 3 skipped (was 93/3 pre-plan; +22 new tests, no regressions). Wave 2 complete; CHAT-01 endpoint-side lands in plan 04-08.**

## Performance

- **Duration:** ~6 min
- **Started:** 2026-05-03T20:36:49Z
- **Completed:** 2026-05-03T20:43:31Z
- **Tasks:** 1 of 1 (TDD: RED + GREEN)
- **Files created:** 2 (services/backend/app/chatkit/server.py — 140 lines; services/backend/tests/test_chatkit_server.py — 314 lines)

## Accomplishments

- New `services/backend/app/chatkit/server.py` (140 lines) — `AgentKitServer(ChatKitServer[AgentKitContext])` with:
  - **`__init__`**: calls `super().__init__(store=PgChatKitStore(), attachment_store=AttachmentStoreImpl())` — wires the two Wave-2 sibling stores into chatkit-python's framework dispatch.
  - **`_echo_agent: Agent[AgentContext[AgentKitContext]]`** field: built once at __init__ time with `name='EchoAgent'`, `model=settings.echo_stub_model`, `tools=[]`, and the locked instructions string `"You are a Phase 4 echo stub. Return the user's last message verbatim, prefixed with '[Phase 4 echo] '. Phase 5 will replace you with a real triage agent."`.
  - **`respond()`** body matching the customer-support sample shape (RESEARCH §6.2):
    1. `await self.store.load_thread_items(thread.id, None, 20, "desc", context)` — load last 20 items in descending order (matches the sample's call shape).
    2. `list(reversed(items_page.data))` — reverse to chronological.
    3. `await simple_to_agent_input(items)` — convert ChatKit items to Agents-SDK input format.
    4. `agent_context = AgentContext(thread=thread, store=self.store, request_context=context)` — build the per-run SDK AgentContext (distinct from our per-request AgentKitContext).
    5. `result = Runner.run_streamed(self._echo_agent, input_items, context=agent_context, run_config=RunConfig(model_settings=ModelSettings(temperature=0.0)))` — drive the agent with deterministic temperature=0 for echo reproducibility.
    6. `async for event in stream_agent_response(agent_context, result): yield event` — the SC5 LOAD-BEARING line; chatkit-python's helper calls `Store.add_thread_item` exactly once per finalized ThreadItem.
  - **NO PersistRunHooks** (Phase 5 — OBS-05). **NO `_maybe_update_thread_title`** (Phase 5 — AI-08). **NO customer-profile prepend** (Phase 5 — AI-04). **NO ConversationService / IChatKitGateway / MyAgent / BaseAgent classes** (Pitfall #2). **NO `openai.beta.chatkit.sessions.create()` call** (D-19 self-hosted regression guard). **NO `import magic`** (D-07 — Wave 2 sibling 04-06's lock-out propagated as posture).
- New `services/backend/tests/test_chatkit_server.py` (314 lines, 22 tests):
  - **Module + subclass shape (3 tests)**: importability, `issubclass(AgentKitServer, ChatKitServer)`, source has the literal `class AgentKitServer(ChatKitServer[AgentKitContext]):` line.
  - **`__init__` wiring (2 tests)**: instance has `store: PgChatKitStore` + `attachment_store: AttachmentStoreImpl`; source has the regex-matched `super().__init__(store=PgChatKitStore(), attachment_store=AttachmentStoreImpl())` call.
  - **Echo Agent field (2 tests)**: name='EchoAgent', model=settings.echo_stub_model, tools=[], non-empty instructions mentioning "echo" (so plan 04-09's integration test can assert the echo prefix); literal `model=settings.echo_stub_model` in source.
  - **`respond()` shape (7 tests)**: signature `(self, thread, user_message, context)`; load_thread_items call with limit=20 + order='desc'; simple_to_agent_input call; AgentContext build with request_context=context; Runner.run_streamed call with self._echo_agent + RunConfig + ModelSettings; async-for stream_agent_response loop with yield event; return annotation origin is `collections.abc.AsyncIterator`.
  - **Pitfall #2 / D-19 / Phase-5-deferral anti-pattern grep (7 tests)**: NO `Conversation*Service` class, NO `IChatKit*` class, NO `MyAgent` / `BaseAgent` class, NO `sessions.create` call, NO `PersistRunHooks` token (Phase 5 deferral), NO `customer_profile` prepend (Phase 5 deferral), NO `_maybe_update_thread_title` (Phase 5 deferral).
  - **Phase 5 swap-point invariant (1 test)**: exactly 1 `Runner.run_streamed(` call site + exactly 1 `stream_agent_response(` call site — so Phase 5's swap is the documented two-line edit.
- Full backend test suite: **115 passed, 3 skipped** (was 93/3 pre-plan; +22 new tests, no regressions). The 3 remaining skipped are `test_chatkit_session.py` and `test_chatkit_endpoint_smoke.py` (Wave 0 stubs from plan 04-01 — populated by plan 04-08), plus 1 pre-existing Phase 3 skip.
- `mypy --strict app/`: **Success: no issues found in 36 source files** (was 35; +1 for the new server.py).
- `ruff check --no-cache app/ tests/`: **All checks passed** (clean across the entire backend codebase, not just this plan's files).
- All 13 plan-author-defined positive grep gates fire (`class AgentKitServer(...):`, `super().__init__(`, `store=PgChatKitStore()`, `attachment_store=AttachmentStoreImpl()`, `name="EchoAgent"`, `model=settings.echo_stub_model`, `tools=[]`, `await self.store.load_thread_items`, `simple_to_agent_input(items)`, `AgentContext(`, `Runner.run_streamed(`, `async for event in stream_agent_response(agent_context, result):`, `yield event`) — each returning EXACTLY 1 occurrence.
- All 6 plan-author-defined negative anti-pattern gates fire (no Service / IChatKit / MyAgent / BaseAgent / sessions.create / PersistRunHooks substring in the file).
- Runtime-import smoke (the plan's literal one-liner): `from app.chatkit.server import AgentKitServer; from chatkit.server import ChatKitServer; assert issubclass(AgentKitServer, ChatKitServer); s = AgentKitServer(); assert s.store is not None; assert s.attachment_store is not None; assert s._echo_agent.name == 'EchoAgent'; assert s._echo_agent.tools == []` — passes cleanly.

## Task Commits

This plan ran TDD per the `<task type="auto" tdd="true">` directive — RED then GREEN:

1. **Task 1 RED — pin AgentKitServer contract** — `a1de09c` (test) — 22 tests authored against the not-yet-existing `app.chatkit.server` module; all FAIL on `ModuleNotFoundError`, confirming the RED gate.
2. **Task 1 GREEN — add AgentKitServer subclass + echo-stub respond()** — `f00c050` (feat) — implementation lands; all 22 tests PASS; `mypy --strict app/` clean across 36 files; `ruff check --no-cache` clean; full backend suite 115 passed, 3 skipped.

(Plan-metadata commit will be added in the final-commit step covering this SUMMARY.md, STATE.md, ROADMAP.md.)

## Files Created/Modified

- `services/backend/app/chatkit/server.py` — NEW. 140 lines. Module docstring documents the four allowed Pitfall #2 wrappers (this file is the fourth — `AgentKitServer`), the SC5 + CHAT-02 invariant, the Phase 5 swap point ("TWO LINES inside respond()"), and the avoid-list of anti-pattern names (using higher-level prose to dodge the same plan grep gates that lock out PersistRunHooks / sessions.create / etc.). Imports: `chatkit.server.ChatKitServer`, `chatkit.agents.{AgentContext, simple_to_agent_input, stream_agent_response}`, `chatkit.types.{ThreadMetadata, ThreadStreamEvent, UserMessageItem}`, `agents.{Agent, RunConfig, Runner}`, `agents.model_settings.ModelSettings`. The class body: `__init__` (4 statements: super().__init__ + 4-line _echo_agent build) + `respond` (5 numbered comment-blocked steps). Passes `mypy --strict` and `ruff check --no-cache` clean.
- `services/backend/tests/test_chatkit_server.py` — NEW. 314 lines. Module docstring lists the 22 tests + the strategy + the deferred-to-04-09 SC5 row-count integration test. Imports: `inspect`, `re`, `collections.abc.AsyncIterator`, `pathlib.Path` for the source-file grep helper. Helper: `_read_server_source` opens `app/chatkit/server.py` and returns the text for grep-style regex assertions. Two `import` statements inside test bodies (lazy imports — `from app.chatkit.server import AgentKitServer` happens INSIDE the relevant test functions so import errors fail the right test, not the entire collection phase).

## Decisions Made

- **Used ``Agent[AgentContext[AgentKitContext]]`` for the _echo_agent annotation, not the plan-spec sketch's ``Agent[AgentContext]``.** The plan's `<action>` block had `self._echo_agent: Agent[AgentContext]`. mypy `--strict` rejected this with `Missing type arguments for generic type "AgentContext"` — chatkit.agents.AgentContext is itself `Generic[TContext]`. The mypy-clean form is `Agent[AgentContext[AgentKitContext]]`: the outer Agent is parameterized by the SDK's per-run AgentContext, which is in turn parameterized by our per-request AgentKitContext (the Pitfall #2 RequestContext role). Same forward-compat allowance the plan extended to plan 04-05 (where `ThreadItem.model_validate` was substituted for `TypeAdapter(ThreadItem).validate_python` because the plan-spec sketch was wrong about the discriminated union).

- **Reworded the module + class docstring to avoid the literal forbidden substrings.** The plan's `<verify>` block uses STRICT count==1 grep gates (e.g. `grep -c 'super().__init__(' ... | grep -q '^1$'`) AND negative anti-pattern gates (e.g. `! grep -q 'PersistRunHooks' ...`). My initial docstring repeated each call shape inside the prose ("`super().__init__(store=PgChatKitStore(), attachment_store=AttachmentStoreImpl())`" etc.) which doubled the count to 2, AND mentioned `PersistRunHooks` literally as the Phase 5 swap target — failing both classes of gate. Fix: replaced literal call-shape repetition with higher-level prose. The Phase 5 swap is still documented — just as "a triage-agent lookup + a `hooks=` argument that wires the Phase-5 observability hook class" rather than literal class names. Mirrors the plan 04-06 SUMMARY's account of the same class of "docstring tripping the grep gate" bug. The plan author's gate philosophy: PROSE ABOUT anti-patterns is also a regression target — if you can write the literal name you're one ctrl-c-ctrl-v away from re-introducing it.

- **Did NOT add HTTP-level integration smoke tests in this plan.** The plan's `<objective>` explicitly defers the SC5 row-count smoke test to plan 04-09 (which has the full main.py + lifespan + `app.state.chatkit_server` wiring + the `chatkit_protected_router` route from plan 04-08). This plan is a pure-implementation plan; correctness is exercised structurally (22 contract tests over the source file + via the runtime-import smoke that AgentKitServer() instantiates cleanly with both Wave-2 sibling stores). The 22 tests guarantee the `respond()` body has the exact shape needed for plan 04-09's smoke test to fire (load_thread_items + simple_to_agent_input + AgentContext + Runner.run_streamed + async-for stream_agent_response yield).

- **Did NOT add `chatkit.agents.AgentContext` to the anti-pattern grep gates.** The plan distinguishes "subclassing X" (forbidden — covered by `! grep -q 'class MyAgent'` etc.) from "instantiating X" (required — covered by `grep -c 'AgentContext('`). chatkit.agents.AgentContext is the per-run SDK type that gets INSTANTIATED inside respond() — banning it as a substring would block the very call we need. The same distinction applies to chatkit.server.ChatKitServer: forbidden as a parent class for ANYTHING other than AgentKitServer (no "MyChatKitServer extending ChatKitServer to add custom behavior"), but required as the parent class for AgentKitServer itself.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Plan-spec sketch used `Agent[AgentContext]` annotation, which mypy --strict rejects**
- **Found during:** Task 1 GREEN — running `uv run mypy --no-incremental app/` after writing server.py
- **Issue:** Plan's `<action>` block had `self._echo_agent: Agent[AgentContext] = Agent[AgentContext](...)`. mypy --strict reports `Missing type arguments for generic type "AgentContext"` because `chatkit.agents.AgentContext` is itself `Generic[TContext]`. Pure type-checking error; runtime would have worked.
- **Fix:** Changed to `self._echo_agent: Agent[AgentContext[AgentKitContext]] = Agent[AgentContext[AgentKitContext]](...)`. The inner `AgentContext[AgentKitContext]` parameterizes the SDK's per-run AgentContext with our per-request AgentKitContext (the request_context type). Same shape as plan 04-05's PgChatKitStore, which is `Store[AgentKitContext]` (not bare `Store`).
- **Files modified:** `services/backend/app/chatkit/server.py` (1 line — the _echo_agent annotation + constructor call site).
- **Verification:** `mypy --strict app/` reports `Success: no issues found in 36 source files`. All 22 contract tests still pass (the test that checks `_echo_agent` shape uses runtime introspection on `agent.name`, `agent.model`, `agent.tools`, not the static type — so the annotation change didn't break the contract test).
- **Committed in:** `f00c050` (Task 1 GREEN commit; bundled because it's the same TDD GREEN cycle as the implementation itself).

**2. [Rule 1 - Bug] Initial implementation docstring + comments tripped 5 of the plan's grep gates**
- **Found during:** Task 1 GREEN — running the plan's verify chain after writing server.py
- **Issue:** The plan's `<verify>` block has STRICT count==1 grep gates for `super().__init__(`, `store=PgChatKitStore()`, `attachment_store=AttachmentStoreImpl()`, `model=settings.echo_stub_model`, `AgentContext(`, `yield event`, `Runner.run_streamed(` — AND negative gates for `! grep -q 'PersistRunHooks' / 'sessions.create' / 'class MyAgent' / 'class BaseAgent' / 'class IChatKit' / 'class.*Conversation.*Service'`. My initial module + class docstring repeated each call shape (e.g. `super().__init__(store=PgChatKitStore(), attachment_store=AttachmentStoreImpl())` literally inside the prose), doubling the positive counts. The class docstring also mentioned `PersistRunHooks` as the Phase 5 swap target — failing the negative gate. The inline comment `# Phase 5 adds hooks=PersistRunHooks(agent_context)` did the same. Plus the "Pitfall #2 anti-patterns to AVOID" list in the docstring used the literal `class ConversationService:`, `class IChatKitGateway:`, `class MyAgent(Agent):`, `class BaseAgent:` — all of which the negative regex gates `class\s+MyAgent\b` etc. matched.
- **Fix:** Reworded the module + class docstring + the inline comment in `__init__` to use higher-level prose:
  - Replaced literal call-shape repetition (`super().__init__(store=PgChatKitStore(), ...)`) with prose ("the SDK constructor wires the two Wave 2 sibling stores via super().__init__"). Verb tense + prose makes the intent equally clear without doubling the grep count.
  - Replaced `PersistRunHooks` with "the Phase-5 observability hook class" (still pointer-clear; doesn't trip the regression-guard grep).
  - Replaced the literal `class MyAgent(Agent): ...` / `class BaseAgent: ...` etc. in the avoid-list with descriptive prose ("An ``Agent`` subclass for 'custom behavior'", "A common-base agent abstraction") — the descriptive form does NOT match the negative regex `class\s+MyAgent\b` because the regex requires the literal class name.
  - Kept the actual call shapes (e.g. `Runner.run_streamed(self._echo_agent, ...)` in the respond() body) — those are the SINGLE legitimate occurrences and the count==1 gate fires correctly on them.
- **Files modified:** `services/backend/app/chatkit/server.py` (module docstring + class docstring + 1 inline comment in `__init__`; net -10 source lines, no behavior change).
- **Verification:** All 13 positive grep gates return EXACTLY 1; all 6 negative anti-pattern gates fire (no match); all 22 contract tests pass (the contract tests use the same regex patterns as the plan's verify, so they catch this bug class at TDD GREEN time).
- **Note:** Plan 04-06's SUMMARY.md documented the same class of "docstring tripping the grep gate" bug (deviation #1 — the "import magic" substring inside a backtick-wrapped phrase). The plan author's gate philosophy is consistent: prose ABOUT anti-patterns is also a regression target. Future plan executors should preempt this by writing higher-level prose from the start when documenting forbidden patterns.
- **Committed in:** `f00c050` (Task 1 GREEN commit; bundled with the mypy fix because both are correctness-first edits inside the TDD GREEN cycle).

---

**Total deviations:** 2 auto-fixed (1 Rule-1 mypy/plan-spec sketch correction, 1 Rule-1 docstring/grep-gate prose fix).

**Impact on plan:** Both deviations are correctness-first inside the plan's intended scope. Deviation 1 (mypy generic-arg fix) is the same forward-compat allowance the plan extended to plan 04-05's TypeAdapter substitution. Deviation 2 (docstring rephrase) is a known class of bug per plan 04-06's SUMMARY — the same plan-author gate philosophy that catches it should be preempted on future plans by writing prose from the start. Plan's substantive contracts — AgentKitServer subclass with __init__ wiring + _echo_agent + respond() body matching the customer-support sample shape + NO Pitfall #2 anti-patterns + Phase 5 swap as exactly two lines — are met exactly.

## Auth Gates Encountered

None — pure code addition with no external service required. All ChatKit + Agents SDK primitives import cleanly inside the running backend container (verified by Step 0 introspection before any code was written).

## Issues Encountered

- **`make lint-backend` still fails on `.ruff_cache` permission** — pre-existing infra issue documented in plans 04-02 + 04-03 + 04-04 + 04-05 + 04-06 SUMMARYs (docker bind-mount UID mismatch). Worked around with `ruff check --no-cache` + `mypy --no-incremental --cache-dir=/tmp/mypy_cache`. Phase 8 DEPL-04 territory.
- **`InsecureKeyLengthWarning` from PyJWT during `tests/test_user_session_cookie.py`** — pre-existing (plan 04-03 documented). The dev placeholder `user-session-secret-change-me` is 29 bytes; PyJWT 2.x warns when the HMAC key is < 32 bytes. Not a correctness issue; production gate refuses to boot with the dev placeholder. Phase 4 plan 04-09 (env finalization) or Phase 8 (deployment hardening) is the right place to either bump the dev placeholder length or pytest-filter the warning.
- **`DeprecationWarning: Direct usage of named widget classes is deprecated`** — emitted by chatkit-python at import time (4 occurrences during the test_chatkit_server.py collection). Pre-existing in plans 04-05 + 04-06; chatkit-python recommends migrating to `WidgetTemplate` / `.widget` files (https://widgets.chatkit.studio/). Phase 4 doesn't use widgets — not applicable to this plan. Phase 5 may need to address it if the Phase-5 widget-rendering surface lands.

## User Setup Required

None — pure code addition with no env-var or external-service config.

## Next Phase Readiness

- **Wave 3 plan 04-08 (chatkit endpoints) unblocked.** Will instantiate `AgentKitServer()` (or read it from `app.state.chatkit_server` once plan 04-09's lifespan binds it) inside the chatkit_protected_router's `POST ""` handler. The handler builds `AgentKitContext(request=request, db_session=session, user_session=user_session)` from the FastAPI dep chain and calls `await server.process(payload, context)`, returning a `StreamingResponse` on `StreamingResult`. Plan 04-08 also registers the `"upload_attachment"` named route that AttachmentStoreImpl.create_attachment's `request.url_for("upload_attachment", attachment_id=...)` references.

- **Wave 3 plan 04-09 (main.py + lifespan + CORS) unblocked.** Will construct `AgentKitServer()` once in the lifespan startup block and bind it to `app.state.chatkit_server`. The single `PgChatKitStore()` then lives at `app.state.chatkit_server.store`; the single `AttachmentStoreImpl()` (with its `_pending_claims` in-memory dict, single-worker-correct under D-19) lives at `app.state.chatkit_server.attachment_store`. Plan 04-09's SC5 integration test will fire a real POST /api/chatkit through the full handler chain and assert chatkit_threads + chatkit_items row counts increment exactly once (with monkeypatched `agents.Runner.run_streamed` yielding stub events; DO NOT patch `chatkit.agents.stream_agent_response` — that bypasses the Store wiring and defeats SC5).

- **Wave 4 plan 04-11 (REQUIREMENTS.md spec reconciliation) unblocked.** Doesn't depend on this plan structurally — but the cross-plan DAG closure now confirms all of CHAT-01's machinery (server-side here in 04-07, endpoint-side in 04-08, full wiring in 04-09) lands before the spec reconciliation pass runs.

- **Phase 5 swap point preserved as exactly two lines.** `test_phase_5_swap_point_is_two_lines` asserts: `Runner.run_streamed(` count == 1 AND `stream_agent_response(` count == 1 (call-site, not import). Plan 05-XX must keep both counts at 1 after the swap. The swap edit:
  - Replace line `result = Runner.run_streamed(self._echo_agent, input_items, context=agent_context, run_config=...)` with `triage = await self._agents_factory.build_triage(context.db_session); result = Runner.run_streamed(triage, input_items, context=agent_context, hooks=PersistRunHooks(agent_context))`.
  - The async-for stream_agent_response loop stays as-is — it's the SC5-load-bearing line and the same helper consumes both Phase-4 and Phase-5 results.

- **CHAT-01 NOT marked complete in REQUIREMENTS.md by this plan.** Per the plan's `<objective>`: "This plan owns the server-side of CHAT-01 — the SDK subclass + the echo-stub respond() body. The endpoint-side of CHAT-01 (the `POST /api/chatkit` route) lands in plan 04-08." Plan 04-08 will mark CHAT-01 complete after the endpoint mount lands.

- **No Phase 3 / plans 04-01..04-06 regressions.** Full backend test suite: 115 passed, 3 skipped (was 93/3 pre-plan; +22 new tests, no regressions; the 3 remaining skipped are the Wave-0 stubs from plan 04-01 — `test_chatkit_session.py`, `test_chatkit_endpoint_smoke.py`, plus 1 pre-existing Phase 3 skip).

- **Wave 2 of Phase 4 COMPLETE.** Plans 04-05 (PgChatKitStore + AgentKitContext), 04-06 (AttachmentStoreImpl + filetype-sniff), and 04-07 (AgentKitServer + echo-stub respond) all landed cleanly. The four allowed Pitfall #2 wrappers from CLAUDE.md "Don't wrap" discipline are now ALL on disk: PgChatKitStore (04-05), AttachmentStoreImpl (04-06), AgentKitContext (04-05), AgentKitServer (04-07). NOTHING ELSE in `app/chatkit/` — verified by the package marker `__init__.py` (plan 04-05).

## Self-Check: PASSED

Verification of claimed commits and files:

- `services/backend/app/chatkit/server.py` — FOUND (140 lines; passes `mypy --strict app/` and `ruff check --no-cache` clean; `class AgentKitServer(ChatKitServer[AgentKitContext]):`; 5 imports + 1 class + 2 method bodies)
- `services/backend/tests/test_chatkit_server.py` — FOUND (314 lines; 22 test functions; passes `ruff check --no-cache` clean; 22/22 PASSED in `pytest tests/test_chatkit_server.py`)
- `.planning/phases/04-chatkit-integration/04-07-SUMMARY.md` — FOUND (this file; will be created by the executor immediately after the self-check block; will be committed in the final-metadata commit)
- Commit `a1de09c` (Task 1 RED: test) — FOUND in git log
- Commit `f00c050` (Task 1 GREEN: feat) — FOUND in git log
- `docker compose exec -T backend uv run pytest --tb=no -q` post-plan — `115 passed, 3 skipped, 38 warnings`
- `docker compose exec -T backend uv run python -c "from app.chatkit.server import AgentKitServer; ..."` — runtime smoke: instantiates cleanly + asserts pass
- `docker compose exec -T backend uv run mypy --no-incremental --cache-dir=/tmp/mypy_cache app/` — `Success: no issues found in 36 source files`
- `ruff check --no-cache app/ tests/` — `All checks passed!`
- 13 plan-defined positive grep gates — ALL fire EXACTLY 1 (verified line-by-line above)
- 6 plan-defined negative anti-pattern gates — ALL fire NEGATIVE (no match)
- TDD gate sequence: `test(...)` (RED, a1de09c) → `feat(...)` (GREEN, f00c050) ✓ in correct order

---
*Phase: 04-chatkit-integration*
*Completed: 2026-05-03*
