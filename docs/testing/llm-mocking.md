# Layered LLM Mocking Strategy

- **Status:** Accepted (strategy only — implementation lands in Phase 8)
- **Date:** 2026-05-02
- **Phase:** Foundation (Phase 1) — strategy; concrete tooling + fixtures in Phase 8 (TEST-05)
- **Source:** Pitfall #19 (`PITFALLS.md`)

## Why this is a strategy doc, not a code patch

The trap with "mock vs real" is a binary choice. Either over-mock (CI green, prod broken)
or under-mock (CI flaky, costs money, gated on someone's API key). The right answer is
**three layers, each catching different failures**, plus a manual smoke layer. This
document specifies the layers; Phase 8 (TEST-05) wires the actual fixtures, cassettes,
and Make targets.

## The four layers

### Layer 1 — Unit tests with mocked OpenAI client (the bulk of the suite)

**What:** Mock `openai.AsyncOpenAI` (or whatever the SDK exposes — verify in Phase 5 whether
to mock the OpenAI client directly or the `Runner` from `openai-agents`).

**Catches:** Bugs in *our* code. Fast (sub-second), deterministic, no API key required, no
network. Target ~80% of the test suite.

**Phase 8 will provide:** A pytest fixture (`mock_openai_client`) in `services/backend/tests/conftest.py`
that yields a fully-stubbed AsyncMock. Patches `openai.AsyncOpenAI` for the test's lifetime.

### Layer 2 — Tool-schema integration tests with real Pydantic / `function_tool`

**What:** Don't mock the SDK plumbing — exercise the schema generation, strict-mode validation,
and handoff routing with real `function_tool` decorations and a stubbed `Runner.run`.

**Catches:** Pitfall #5 (Pydantic / OpenAI strict-schema mismatch). The kind of bug where
`Dict[str, Any]` works in dev and 4xx's in production.

**Phase 8 will provide:** `make test-tool-schemas` target plus the test cases that import every
`function_tool` and assert no banned constructs (`additionalProperties: true`, anonymous
`dict`, bare arrays, `Optional[Union[A,B,C]]`) appear in the generated JSON schema.

### Layer 3 — VCR cassette tests (recorded real-OpenAI interactions, replayed)

**What:** Use `pytest-recording` (or `vcrpy`) to record a real OpenAI call once,
commit the cassette, replay forever after. Re-record on intentional model upgrades.

**Catches:** Real OpenAI response shape changes. Real streaming chunk boundaries. Real
error formats.

**Critical hygiene rule:** Cassettes MUST redact `Authorization` headers before commit.
`pytest-vcr` does NOT do this by default; the Phase 8 fixture wires a `before_record_response`
filter that strips `Authorization`, `OpenAI-Organization`, `OpenAI-Project`, and
`Set-Cookie`. **Pre-commit secret-scan (gitleaks) is the second line of defence** — any
cassette with `sk-…` in it gets blocked at commit.

**Phase 8 will provide:** `tests/cassettes/` directory, the redaction fixture, a `make test-cassettes`
target. Each cassette tagged with the SDK + model version it was recorded against.

### Layer 4 — Manual smoke (run on demand, not in CI / `make test`)

**What:** A handful of tests that hit real OpenAI. Run manually before a release or
when "did the OpenAI API break?" is the question. Marked `@pytest.mark.smoke` and excluded
from `make test`.

**Catches:** Deprecations, model retirements, breaking response shape changes between
recording the cassettes and now.

**Phase 8 will provide:** `make test-smoke` target. Deliberately requires `OPENAI_API_KEY`
to be set or the suite refuses to run.

## Which layer goes where

| Test scenario | Layer |
|---------------|-------|
| Agent factory rebuilds graph from DB rows correctly | Layer 1 |
| `PersistRunHooks` writes one Turn row per agent run | Layer 1 |
| `function_tool`-decorated `cancel_order` produces valid strict JSON schema | Layer 2 |
| End-to-end: user message → triage → handoff → tool call → DB row | Layer 3 (cassette) |
| "Does GPT-5.5 still exist?" / "Does the Responses API still stream this way?" | Layer 4 (smoke) |
| Playwright streaming UI (deterministic) | Layer 1 + `MOCK_LLM=1` env (forward-declared in `.env.example`) |

## What `make test` runs in v1

`make test` runs Layers 1, 2, and 3 — fully offline. Layer 4 is opt-in via `make test-smoke`.

## Phase 1's contract

Phase 1 commits this strategy document. It does **not** commit fixtures, cassettes, or
test code — those land in Phase 8. The reason this is a Phase 1 deliverable is that the
test posture decision propagates through every later phase's plan: "you have three
mocking layers available, pick the right one per test" is a constraint the planner
needs to know about from Phase 5 onwards.

## §5 — The MOCK_LLM=1 env-mode (Phase 8 TEST-04 + POL-01)

A deterministic-pacing fake of `Runner.run_streamed` lives in
`services/backend/app/mock_llm/`. Enabled by `MOCK_LLM=1` in `.env`; the swap
point is a single conditional at `services/backend/app/chatkit/server.py`
(the only call site to `Runner.run_streamed`).

**Dual purpose:**
- Playwright E2E (`make e2e`) — deterministic 50ms delta intervals make
  streaming tests pass without `wait_for_timeout` (Pitfall #20).
- Demo conversation seed (`make seed-conversations`) — runs through the
  same PersistRunHooks pipeline so seeded conversations have realistic
  turn/tool_call shapes.

**Production safety:** the BEND-08 prod-secret guard in `app/settings.py::_refuse_dev_defaults_in_production`
refuses to boot when `MOCK_LLM=1 AND ENVIRONMENT=production` (Phase 8 plan 08-01).

**Scenarios:** `services/backend/app/mock_llm/scenarios.py` exposes 7 named
`MockScenario` constants for the seed + Playwright keyword routing.

## §6 — Cassette layer (Phase 8 TEST-05 L2)

Surgical cassette tests under `services/backend/tests/cassettes/` cover exactly
three places where schema drift would silently break the demo:

1. `test_runner_run_streamed_shape.py` — Runner.run_streamed event-stream shape
2. `test_models_discovery.py` — OpenAI /v1/models response shape
3. `test_chatkit_attachment_create.py` — ChatKit attachment-create multipart shape

Cassettes use `pytest-recording` + `vcrpy` with `vcr_config.filter_headers`
redacting `Authorization` before write. The `_enforce_redaction_on_commit`
autouse fixture asserts the filter is in place. Cassette YAML payloads are
in `.gitignore`; the conftest + test source files are committed.

**Re-recording:**
```bash
# Delete the cassette + set OPENAI_API_KEY (will be REDACTED in the new file)
rm services/backend/tests/cassettes/cassettes/<test_name>.yaml
docker compose exec -T -e OPENAI_API_KEY="$OPENAI_API_KEY" backend uv run pytest tests/cassettes/<test_file>.py -v
# ALWAYS verify redaction before commit:
grep -i 'authorization' services/backend/tests/cassettes/cassettes/*.yaml | grep -v REDACTED
# Output must be empty — if any unredacted bearer appears, DELETE and investigate.
```

The `gitleaks` pre-commit hook (FOUND-05) is the second line of defence.

## §7 — Playwright E2E (Phase 8 TEST-04)

`e2e/` is a separate Python project (own pyproject + uv.lock so Chromium
doesn't bloat `make test-backend`). Three tests:

- `e2e/test_happy_path.py` — pre-chat name → ChatKit ready → user message →
  completion-signal assertion → admin sees conversation
- `e2e/test_deviation_empty_conv_list.py` — empty admin list doesn't crash
- `e2e/test_deviation_crm_down.py` — CRM stopped mid-tool-call recovers

**One-time install** (operator action; not part of `make demo`):
```bash
cd e2e && uv sync && uv run playwright install --with-deps chromium
```

After that, `make e2e` does the rest: `docker compose up -d --wait`
(blocks on healthchecks per Pitfall #7) then `pytest -x` against the
MOCK_LLM=1 backend.

## §8 — Layered strategy summary

| Layer | Where | When | Why |
|-------|-------|------|-----|
| L1 Unit-mock | tests/test_*.py mocking openai.AsyncOpenAI at the SDK boundary | every `make test-backend` | Fast; 90% of coverage |
| L2 Cassettes | tests/cassettes/*.py with `@pytest.mark.vcr` | opt-in (after intentional model upgrade); replay-only by default | Schema-drift sentinel |
| L3 MOCK_LLM=1 | mock_llm/streamer.py via env switch | `make seed-conversations`, `make e2e` | Deterministic streaming pacing; realistic turn shapes |
| L4 Manual smoke | docs/DEMO.md + docs/DEMO-DEVIATIONS.md | before each demo | Human judgment for "polished" |

`make test` runs L1 + L2 (cassettes replay only) entirely offline. L3 + L4
require the compose stack running.

## Phase 8 Wave 0 Probes

Recorded 2026-05-18 during Plan 08-01 Task 3 (Wave 0 foundation). Three open
assumptions from `.planning/phases/08-observability-tooling-containerisation-demo-hardening/08-RESEARCH.md`
(A1 / A2 / A10) needed concrete evidence before downstream plans commit:

- **Plan 03** ships `services/backend/app/mock_llm/streamer.py` (the deterministic-pacing
  `Runner.run_streamed` fake). It needs the exact `RunResultStreaming` surface to mirror
  and the exact `PersistRunHooks` callbacks to invoke.
- **Plan 06** ships Playwright E2E tests. It needs the DOM completion signal to assert on.

All three probes ran against the live `make dev` stack (backend container 11 days old,
@openai/chatkit-react 1.5.x, openai-agents 0.15.x, openai-chatkit 1.6.x).

### Probe 1: ChatKit-React completion signal

**What was probed:** Whether `@openai/chatkit-react` exposes a deterministic event we
can hook in `services/user-frontend/src/components/ChatKitPanel.tsx` to drive Playwright
auto-wait, or whether we have to add a wrapper attribute ourselves.

**What was found:** The `@openai/chatkit` base package's TypeScript definitions
(`services/user-frontend/node_modules/@openai/chatkit/types/index.d.ts` L1104-1146)
declare a `ChatKitEvents` map. Two events are directly relevant:

```ts
'chatkit.response.start': CustomEvent<void>;   // assistant begins sending a response
'chatkit.response.end':   CustomEvent<void>;   // assistant finishes sending a response
```

`@openai/chatkit-react/dist/index.cjs` L43-44 maps these dot-event names to camelCase
React callback props via a `DotToCamelCase` template-literal type
(`@openai/chatkit-react/dist/index.d.ts` L11-13):

```js
"chatkit.response.end":   "onResponseEnd",
"chatkit.response.start": "onResponseStart",
```

So `useChatKit({ onResponseEnd: () => {...}, ... })` is a first-class option recognised
by the SDK with no wrapper required. The existing `ChatKitPanel.tsx` already uses the
sibling `onError` callback the same way (L73-91); adding `onResponseEnd` is symmetric.

**Decision (Option B — thin attribute wrapper):** Plan 06 wires `onResponseEnd` in
`ChatKitPanel.tsx` to set `data-msg-status="complete"` on a stable wrapper element
(e.g., the existing `<div className="relative flex h-full w-full flex-col">` root).
Playwright's `expect(locator).toHaveAttribute("data-msg-status", "complete")`
auto-retries on this and is the canonical streaming-completion-signal pattern
(Playwright Best Practices, Pitfall #20).

**Implication for Plan 06:** No DevTools spelunking required. The Playwright happy-path
test uses:

```python
# e2e/test_happy_path.py (Plan 06)
await page.locator('[data-msg-status="complete"]').wait_for(timeout=10_000)
```

Selector and attribute name are stable contract points. The wrapper edit is allowed
under CLAUDE.md "Don't wrap ChatKit / Agents SDK primitives" because we're listening to
a documented public event (not abstracting over the SDK) and writing a DOM attribute on
our own UI element (not modifying ChatKit's internal rendering). The wrapper component
itself is `ChatKitPanel.tsx` — an integration shell that the upstream sample also owns.

### Probe 2: Runner.run_streamed return shape

**What was probed:** The full attribute surface of the `RunResultStreaming` object that
Plan 03's `mock_run_streamed` fake must mirror so `chatkit.agents.stream_agent_response`
and the post-stream batch-INSERT path in `services/backend/app/chatkit/server.py` work
unchanged.

**What was found:**

- Signature (introspected via `inspect.getsource(Runner.run_streamed)`):
  `Runner.run_streamed(starting_agent, input, *, context, max_turns, hooks, run_config, ...) -> RunResultStreaming`.
- `RunResultStreaming` inherits from `RunResultBase`. The relevant **public** fields
  (dataclass `dataclasses.fields(...)`):

  | Source              | Attribute            | Type                                       | Consumer in chatkit/server.py |
  | ------------------- | -------------------- | ------------------------------------------ | ------------------------------ |
  | `RunResultBase`     | `new_items`          | `list[RunItem]`                            | L514 `items_to_persist = list(result.new_items)` (Phase 7.4 batch INSERT). |
  | `RunResultBase`     | `context_wrapper`    | `RunContextWrapper[Any]`                   | L542 `result.context_wrapper.usage.input_tokens` (Phase 7.4 metric). |
  | `RunResultStreaming`| `stream_events()`    | `() -> AsyncIterator[StreamEvent]`         | L493 `async for event in stream_agent_response(agent_context, result):` (the SDK consumes this internally). |
  | `RunResultStreaming`| `is_complete`        | `bool`                                     | Not currently read by chatkit/server.py; required by `stream_agent_response` internally. |

- Other public attrs present on `RunResultStreaming` for completeness: `agent_tool_invocation`,
  `cancel`, `ensure_sandbox_cleanup_on_completion`, `final_output_as`, `last_agent`,
  `last_response_id`, `release_agents`, `run_loop_exception`, `run_loop_task`,
  `to_input_list`, `to_state`. None of these are touched by `chatkit/server.py:respond()`
  in the success path verified via `grep -nE 'result\.' services/backend/app/chatkit/server.py`
  (only the four bullets above appear).

**Implication for Plan 03:** Plan 03's `mock_run_streamed` does NOT need to subclass
`RunResultStreaming` (that's risky — the SDK changes its internal fields between minor
versions). Instead, it returns a structural duck-type with exactly four attributes:

```python
# services/backend/app/mock_llm/streamer.py (Plan 03 sketch)
@dataclass
class MockRunResultStreaming:
    new_items: list[RunItem]                                   # populated post-stream
    context_wrapper: RunContextWrapper[AgentKitContext]        # carry input_tokens=0 in mock_run
    _events: list[StreamEvent]                                 # private buffer

    async def stream_events(self) -> AsyncIterator[StreamEvent]:
        for evt in self._events:
            yield evt
            await asyncio.sleep(DELTA_INTERVAL_S)   # 50ms — Playwright-friendly pacing
```

The `context_wrapper.usage` access at L542 is already guarded with `except (AttributeError, TypeError): pass`,
so the mock's `context_wrapper` can supply a trivial `SimpleNamespace(usage=SimpleNamespace(input_tokens=0))`
and the Phase 7.4 metric path stays green.

### Probe 3: PersistRunHooks invocation sequence

**What was probed:** Exact callable signatures of every `on_*` method on
`PersistRunHooks` (so Plan 03's mock streamer can invoke each by hand) and whether any
callback relies on Runner-internal context (thread-local, AsyncContext, etc.) that
would prevent direct invocation.

**What was found** (via `inspect.signature` against the live class):

```python
on_agent_start(self, context: AgentHookContext[AgentContext[AgentKitContext]],
               agent: Agent[AgentContext[AgentKitContext]]) -> None    # async
on_llm_start  (self, context: RunContextWrapper[TContext],
               agent: Agent[TContext], system_prompt: str | None,
               input_items: list[<TResponseInputItemParam union>]) -> None    # async
on_llm_end    (self, context: RunContextWrapper[AgentContext[AgentKitContext]],
               agent: Agent[AgentContext[AgentKitContext]],
               response: ModelResponse) -> None                                # async
on_tool_start (self, context: RunContextWrapper[AgentContext[AgentKitContext]],
               agent: Agent[AgentContext[AgentKitContext]],
               tool: Tool) -> None                                              # async
on_tool_end   (self, context: RunContextWrapper[AgentContext[AgentKitContext]],
               agent: Agent[AgentContext[AgentKitContext]],
               tool: Tool, result: str) -> None                                 # async
on_handoff    (self, context: RunContextWrapper[AgentContext[AgentKitContext]],
               from_agent: Agent[...], to_agent: Agent[...]) -> None             # async
on_agent_end  (self, context: AgentHookContext[AgentContext[AgentKitContext]],
               agent: Agent[AgentContext[AgentKitContext]],
               output: Any) -> None                                              # async
```

Cross-checked against the source at `services/backend/app/agents/hooks.py` L196-432.

**Runner-internal context assumption:** None of the hooks read a Python contextvar
besides the project's own `app.obs.logging.turn_id_var` (Phase 3 / D-20). That contextvar
is **set by the hooks themselves**, not consumed from a Runner-managed context. The hooks
also touch `self._ctx.db_session`, `self._ctx.bus`, `self._ctx.user_session.conversation_id`,
`self._ctx.crm` — all carried on the `AgentKitContext` we pass at construction time.

The `RunHooks[T]` base class (`agents.RunHooks`) declares the methods as no-op coroutines;
subclasses override them. Calling them by name from arbitrary code (not the SDK's internal
runner loop) is the documented extension contract.

**Implication for Plan 03:** Plan 03's mock streamer invokes the hooks in this order
for a scripted `MockScenario` with one assistant turn and N tool calls:

```python
# services/backend/app/mock_llm/streamer.py (Plan 03 sketch)
async def mock_run_streamed(agent, input_items, *, context, hooks, ...):
    # 1. Open the assistant turn.
    await hooks.on_agent_start(hook_ctx, agent)
    for tool_call in scenario.tool_calls:
        await hooks.on_tool_start(hook_ctx, agent, tool_call.tool)
        # ... emit RawResponsesStreamEvent + the matching ResponseOutputItemDoneEvent ...
        await hooks.on_tool_end(hook_ctx, agent, tool_call.tool, tool_call.result_str)
    # 2. Stream the assistant text.
    # ... emit a synthetic ResponseCompletedEvent so stream_agent_response finalises ...
    await hooks.on_llm_end(hook_ctx, agent, ModelResponse(usage=Usage(input_tokens=0, ...)))
    await hooks.on_agent_end(hook_ctx, agent, output=scenario.final_text)
    return MockRunResultStreaming(new_items=[...], context_wrapper=..., _events=[...])
```

`hook_ctx` is a `RunContextWrapper(context=agent_context)` or `AgentHookContext` analogue
(both are dataclasses on `agents.run_context`). Plan 03 builds these with the same
`agent_context` the production `chatkit/server.py:respond()` already constructs and
passes via `context=...`.

`on_handoff` is invoked only for multi-agent scenarios; the mono-agent demo skip it.
`on_llm_start` is optional for the Phase 8 mock — `PersistRunHooks` does not implement
it (inherited no-op from the base class) and consuming code does not depend on it.

### Decisions for Plans 03 and 06

| Decision | Value | Locked at |
|----------|-------|-----------|
| **Playwright streaming-completion selector** | `[data-msg-status="complete"]` | Plan 06 sets via `onResponseEnd` callback in `ChatKitPanel.tsx`. |
| **ChatKit-React event consumed** | `onResponseEnd` (camelCase prop on `useChatKit({...})`); maps to `'chatkit.response.end'` DOM CustomEvent. | Plan 06 Task 1. |
| **MockRunResultStreaming required surface** | `new_items: list[RunItem]`, `context_wrapper: RunContextWrapper[...]` with at least `.usage.input_tokens`, `stream_events() -> AsyncIterator[StreamEvent]`, `is_complete: bool`. No subclassing — structural duck-type only. | Plan 03 Task 1. |
| **MOCK_LLM streamer hook invocation order** | `on_agent_start` → (per tool call: `on_tool_start` → emit events → `on_tool_end`) → emit assistant deltas → `on_llm_end` → `on_agent_end`. Skip `on_handoff` (mono-agent). `on_llm_start` is optional (no-op on PersistRunHooks). | Plan 03 Task 2. |
| **Hook context object types** | `on_agent_*` callbacks get `AgentHookContext[AgentContext[AgentKitContext]]`; `on_tool_*` / `on_llm_*` / `on_handoff` get `RunContextWrapper[AgentContext[AgentKitContext]]`. Both are `agents.run_context` dataclasses constructable directly. | Plan 03 Task 1. |
| **Delta pacing** | `DELTA_INTERVAL_S = 0.05` (50 ms). Long enough for Playwright auto-wait to observe streaming-in-progress; short enough that the seed pipeline finishes 50 conversations in <30s. | Plan 03 Task 1; Plan 06 Task 2. |

These contracts are now stable. Plans 03 and 06 can be written and reviewed without
re-running the probes.
