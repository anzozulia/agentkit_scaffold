"""MOCK_LLM=1 — deterministic-pacing Runner.run_streamed fake (Phase 8 TEST-04 + POL-01).

Dual-purpose:

1. Playwright streaming tests (TEST-04) — fixed delta intervals make the
   "Sending..." indicator transition deterministic. Plan 06 asserts on the
   completion-signal DOM attribute (see docs/testing/llm-mocking.md
   §"Phase 8 Wave 0 Probes" Probe 1).
2. Demo conversation seed (POL-01) — runs through the full PersistRunHooks
   + ConversationBus pipeline so seeded conversations have realistic turn
   shapes (turns + tool_calls rows populated, bus events fanned out).

CLAUDE.md compliance: this module is NOT a wrapper class. It exposes a free
function ``mock_run_streamed`` returning a ``MockRunResultStreaming`` object
that supplies the same attributes downstream code touches on
``RunResultStreaming`` (``stream_events()``, ``new_items``,
``context_wrapper.usage``). The swap is a single ``if/else`` at
``services/backend/app/chatkit/server.py`` — forks setting MOCK_LLM=0
(the default) get production behaviour with zero churn.

Hook invariant (RESEARCH §"Pitfall #3" — empty-turns-table failure mode):
the fake MUST invoke ``hooks.on_agent_start`` / ``on_tool_start`` /
``on_tool_end`` / ``on_agent_end`` at the right moments so PersistRunHooks
writes the normalised Turn + ToolCall rows. The integration test in
``tests/integration/test_mock_llm_streamer.py`` enforces this contract.

Probe 2 results from Plan 01 (docs/testing/llm-mocking.md §"Phase 8 Wave 0
Probes"): the four attributes ``stream_events``, ``new_items``,
``context_wrapper.usage``, ``is_complete`` are sufficient — subclassing
``RunResultStreaming`` would couple this module to the SDK's ~30 private
fields and break across minor versions.
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

# Deterministic pacing constants. Values land inside the TURN_BUCKETS /
# TOOL_BUCKETS histogram bounds in app/obs/metrics.py so latency panels
# in the Grafana dashboard light up with realistic-shape data.
DELTA_INTERVAL_S = 0.05   # 50 ms per assistant-text delta (visible to Playwright auto-wait)
TOOL_LATENCY_S = 0.2      # 200 ms per tool call — lands inside TOOL_BUCKETS


@dataclass(frozen=True, slots=True)
class MockScenario:
    """A scripted conversation scenario for seed + Playwright.

    Fields:

    - ``name``: scenario identifier consumed by ``conversations.py`` + tests.
    - ``user_text``: synthetic user message (Ukrainian for demo persona).
    - ``tool_calls``: tuple of ``(tool_name, args_dict, result_dict)`` emitted in order.
    - ``assistant_text``: final assistant message (word-streamed at DELTA_INTERVAL_S).
    - ``duration_jitter_ms``: optional extra delay (RESEARCH Pitfall #17 slow-outlier
      mitigation — feeds the latency-histogram tail panel in Grafana).
    """

    name: str
    user_text: str
    tool_calls: tuple[tuple[str, dict[str, Any], dict[str, Any]], ...]
    assistant_text: str
    duration_jitter_ms: int = 0


@dataclass(slots=True)
class _UsageStub:
    """Token-count stand-in matching the surface PersistRunHooks reads."""

    input_tokens: int = 30
    output_tokens: int = 40
    total_tokens: int = 70


@dataclass(slots=True)
class _ContextWrapperStub:
    """Stand-in for ``RunResultStreaming.context_wrapper`` — exposes ``.usage``."""

    usage: _UsageStub = field(default_factory=_UsageStub)


@dataclass(frozen=True, slots=True)
class _StubTool:
    """Minimal tool stub — PersistRunHooks reads only ``.name`` off the tool object.

    The hook also reads ``context.tool_arguments`` for IN-01 argument capture; the
    streamer threads the tool's args through the SDK-style ``ToolContext`` shim
    built inline below (``_make_tool_context``).
    """

    name: str


def _make_tool_context(outer_context: Any, tool_call_id: str, tool_arguments: str) -> Any:
    """Build a SDK-style ToolContext-shim for ``on_tool_start`` / ``on_tool_end``.

    PersistRunHooks reads ``context.tool_call_id`` (key for ``_open_tools`` dict)
    and ``context.tool_arguments`` (JSON-string arguments). The real SDK passes a
    ``ToolContext`` (subclass of ``RunContextWrapper``) carrying these as required
    fields; here we synthesise a SimpleNamespace with the same two attributes.

    The outer ``context`` field of the namespace is preserved so any future hook
    that walks ``.context`` (e.g. to read ``request_context``) still works.
    """
    return SimpleNamespace(
        tool_call_id=tool_call_id,
        tool_arguments=tool_arguments,
        context=outer_context,
    )


class MockRunResultStreaming:
    """Stand-in for ``agents.run.RunResultStreaming`` (Probe 2 surface).

    Implements only the four attributes ``chatkit.agents.stream_agent_response``
    and ``services/backend/app/chatkit/server.py::respond()`` touch:

    - ``.stream_events()`` async iter
    - ``.new_items`` list (populated as the stream advances)
    - ``.context_wrapper.usage`` (token counts for M5 metric / PersistRunHooks)
    - ``.is_complete`` bool (flipped True at end of stream — RunResultStreaming surface)

    The streamer also exposes ``.last_response_id`` (Phase 4 echo path
    forward-compat) so callers reading it after ``stream_events`` exhausts
    do not AttributeError.
    """

    def __init__(
        self,
        scenario: MockScenario,
        hooks: Any,
        agent_context: Any,
        agent: Any,
    ) -> None:
        self._scenario = scenario
        self._hooks = hooks
        self._agent_context = agent_context
        self._agent = agent
        self.new_items: list[Any] = []
        self.context_wrapper = _ContextWrapperStub()
        self.is_complete = False
        self.last_response_id: str | None = None

    async def stream_events(self) -> AsyncIterator[Any]:
        """Yield the minimal event sequence + fire the four hook callbacks.

        Hook callback sequence (RESEARCH Pitfall #3 contract):

        1. ``on_agent_start`` — opens a Turn row via PersistRunHooks.
        2. For each scenario tool call: ``on_tool_start`` → sleep TOOL_LATENCY_S
           → ``on_tool_end`` → yield a tool-event SimpleNamespace.
        3. For each word in ``assistant_text``: yield a delta-event SimpleNamespace
           and sleep DELTA_INTERVAL_S.
        4. Optional ``duration_jitter_ms`` extra sleep (outlier panel data).
        5. Yield a completed-event SimpleNamespace.
        6. ``on_agent_end`` — closes the Turn row.

        The yielded events are intentionally SimpleNamespace stand-ins, NOT the
        full ``RawResponsesStreamEvent`` shape — the swap tests in
        ``tests/test_chatkit_server_mock_llm_swap.py`` exercise the call-site
        toggle, the integration test in ``tests/integration/test_mock_llm_streamer.py``
        exercises the hook contract, and Plan 04's seeder + Plan 06's Playwright
        consume the events through their own paths. No path requires the full
        Agents-SDK event-shape today; if a downstream consumer ever requires the
        real shape, build it here from openai.types.responses primitives.
        """
        import json

        agent = self._agent
        await self._hooks.on_agent_start(self._agent_context, agent=agent)

        for idx, (tool_name, tool_args, tool_result) in enumerate(self._scenario.tool_calls):
            tool_stub = _StubTool(name=tool_name)
            tool_call_id = f"mock-tool-{idx}-{tool_name}"
            tool_arguments_json = json.dumps(tool_args)
            tool_context = _make_tool_context(
                self._agent_context, tool_call_id, tool_arguments_json,
            )
            await self._hooks.on_tool_start(tool_context, agent=agent, tool=tool_stub)
            await asyncio.sleep(TOOL_LATENCY_S)
            # PersistRunHooks.on_tool_end expects ``result`` to be a str (the SDK
            # serialises tool outputs to str before invoking the hook).
            tool_result_str = json.dumps(tool_result)
            await self._hooks.on_tool_end(
                tool_context, agent=agent, tool=tool_stub, result=tool_result_str,
            )
            yield _build_tool_event(tool_name, tool_args, tool_result)

        for word in self._scenario.assistant_text.split():
            yield _build_delta_event(word + " ")
            await asyncio.sleep(DELTA_INTERVAL_S)

        if self._scenario.duration_jitter_ms:
            await asyncio.sleep(self._scenario.duration_jitter_ms / 1000.0)

        yield _build_completed_event(self._scenario.assistant_text)
        await self._hooks.on_agent_end(
            self._agent_context, agent=agent, output=self._scenario.assistant_text,
        )
        self.is_complete = True


def _build_tool_event(name: str, args: dict[str, Any], result: dict[str, Any]) -> Any:
    """Build the minimal tool-event stand-in. Duck-typed SimpleNamespace.

    Plan 04 seeder reads ``event.type`` / ``event.name`` / ``event.args`` /
    ``event.result`` off these (mirror of the Agents-SDK
    ``RunItemStreamEvent`` shape sans full event-class coupling).
    """
    return SimpleNamespace(type="tool_event", name=name, args=args, result=result)


def _build_delta_event(text: str) -> Any:
    """Build the minimal assistant-text-delta event stand-in."""
    return SimpleNamespace(type="delta_event", text=text)


def _build_completed_event(full_text: str) -> Any:
    """Build the minimal run-completed event stand-in."""
    return SimpleNamespace(type="completed_event", text=full_text)


def _infer_scenario(input_items: list[Any]) -> MockScenario:
    """Pick a default scenario by user-message keyword.

    Used by Plan 06's Playwright path (no explicit scenario passed). Keyword
    routing — Ukrainian first, English second so the demo persona's locale wins:

    - ``повернення`` / ``return``     → SCENARIO_RETURN_INITIATE
    - ``скасув`` / ``cancel``        → SCENARIO_CANCEL_NONEXISTENT
    - ``знайти`` / ``search`` / ``продукт`` → SCENARIO_SEARCH_PRODUCT
    - default                        → SCENARIO_ORDER_STATUS
    """
    from app.mock_llm.scenarios import (
        SCENARIO_CANCEL_NONEXISTENT,
        SCENARIO_ORDER_STATUS,
        SCENARIO_RETURN_INITIATE,
        SCENARIO_SEARCH_PRODUCT,
    )

    text_parts: list[str] = []
    for item in input_items:
        content = getattr(item, "content", None)
        if isinstance(content, str):
            text_parts.append(content)
        elif isinstance(item, dict):
            text_parts.append(str(item.get("content", "")))
        else:
            text_parts.append(str(item))
    text = " ".join(text_parts).lower()

    if "повернення" in text or "return" in text:
        return SCENARIO_RETURN_INITIATE
    if "скасув" in text or "cancel" in text:
        return SCENARIO_CANCEL_NONEXISTENT
    if "знайти" in text or "search" in text or "продукт" in text:
        return SCENARIO_SEARCH_PRODUCT
    return SCENARIO_ORDER_STATUS


def mock_run_streamed(
    agent: Any,
    input_items: list[Any],
    *,
    context: Any,
    run_config: Any,
    hooks: Any,
    max_turns: int,
    scenario: MockScenario | None = None,
) -> MockRunResultStreaming:
    """Drop-in replacement for ``agents.Runner.run_streamed`` (Probe 2 surface).

    Same kwarg surface as the real Runner.run_streamed call site
    (``services/backend/app/chatkit/server.py::respond``). The ``scenario`` kwarg
    is Phase-8-specific: Plan 04's seeder passes a scenario explicitly; Plan 06's
    Playwright lets it default to ``None`` and relies on ``_infer_scenario``.

    CLAUDE.md compliance: free function, NOT a wrapper class.
    """
    if scenario is None:
        scenario = _infer_scenario(input_items)
    return MockRunResultStreaming(scenario, hooks, context, agent)
