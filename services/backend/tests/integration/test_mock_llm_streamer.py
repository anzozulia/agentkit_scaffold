"""Phase 8 plan 03 — verify mock_run_streamed invokes PersistRunHooks correctly.

RESEARCH §"Pitfall #3" empty-turns-table failure mode is the canonical bug:
a naive fake yields events but skips the hook callbacks → seeded conversations
have no normalised turn / tool_call rows → admin sees rows in Conversations
list but empty Conversation Detail.

These tests enforce the contract that Plan 04 (POL-01 seeder) and Plan 06
(Playwright) both depend on.

Two scenarios:

1. ``SCENARIO_ORDER_STATUS`` (1 tool call) — assert all four hook callbacks
   fire AND ≥ 1 ``turns`` row + ≥ 1 ``tool_calls`` row are persisted with the
   expected ``conversation_id``.
2. ``SCENARIO_ATTACHMENT`` (zero tool calls) — assert ``on_agent_start`` +
   ``on_agent_end`` fire but ``on_tool_start`` / ``on_tool_end`` do NOT, and
   the persisted state matches (≥ 1 ``turns`` row, exactly 0 ``tool_calls``).

Fixture strategy: reuse the parent ``tests/conftest.py`` ``session`` and
``seed_conversation`` fixtures (auto-discovered via nested-conftest). Build
a synthetic ``AgentKitContext`` whose ``db_session`` is the test session
and whose ``bus`` is a fresh in-process ``ConversationBus`` — PersistRunHooks
only touches ``db_session`` + ``user_session.conversation_id`` + ``bus``, so
the unused fields are populated with safe stubs.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from types import SimpleNamespace

import pytest
from agents import Agent
from chatkit.agents import AgentContext as _SDKAgentContext
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.hooks import PersistRunHooks
from app.auth.user_session import UserSession
from app.chatkit.context import AgentKitContext
from app.mock_llm.scenarios import (
    SCENARIO_ATTACHMENT,
    SCENARIO_ORDER_STATUS,
)
from app.mock_llm.streamer import mock_run_streamed
from app.persistence.models.conversation import Conversation
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn
from app.pubsub.bus import ConversationBus


# ---------------------------------------------------------------------------
# Spy hook wrapper — records every callback while delegating to real PersistRunHooks
# ---------------------------------------------------------------------------


@dataclass
class SpyHooks:
    """Wraps a real PersistRunHooks and records every callback name.

    The wrapper preserves the exact callback signatures PersistRunHooks
    consumes (verified against ``app/agents/hooks.py`` L197-L289). On every
    invocation the call log gains an entry like ``on_agent_start`` or
    ``on_tool_start:<tool_name>`` so tests can assert order + multiplicity.
    """

    inner: PersistRunHooks
    call_log: list[str] = field(default_factory=list)

    async def on_agent_start(self, context, agent):
        self.call_log.append("on_agent_start")
        await self.inner.on_agent_start(context, agent=agent)

    async def on_tool_start(self, context, agent, tool):
        self.call_log.append(f"on_tool_start:{tool.name}")
        await self.inner.on_tool_start(context, agent=agent, tool=tool)

    async def on_tool_end(self, context, agent, tool, result):
        self.call_log.append(f"on_tool_end:{tool.name}")
        await self.inner.on_tool_end(context, agent=agent, tool=tool, result=result)

    async def on_agent_end(self, context, agent, output):
        self.call_log.append("on_agent_end")
        await self.inner.on_agent_end(context, agent=agent, output=output)


# ---------------------------------------------------------------------------
# Helpers — synthesise the AgentKitContext the hook constructor expects
# ---------------------------------------------------------------------------


def _build_user_session(conversation_id: uuid.UUID) -> UserSession:
    """Build a minimal UserSession with the four required JWT claims."""
    now = int(time.time())
    return UserSession(
        conversation_id=conversation_id,
        user_name="MockLlmTestUser",
        iat=now,
        exp=now + 3600,
    )


def _build_agent_kit_context(
    db_session: AsyncSession,
    conversation_id: uuid.UUID,
) -> AgentKitContext:
    """Build an AgentKitContext that PersistRunHooks can operate on.

    PersistRunHooks reads (per ``app/agents/hooks.py``):
      - ``ctx.db_session`` — the AsyncSession to INSERT/UPDATE Turn + ToolCall rows.
      - ``ctx.user_session.conversation_id`` — FK target for Turn.conversation_id.
      - ``ctx.bus`` — ConversationBus for fan-out events.

    Other fields (``request``, ``customer_id``, ``crm``) are populated with
    safe stubs so the dataclass constructs but no hook path touches them.
    """
    return AgentKitContext(
        request=SimpleNamespace(),  # not read by hooks
        db_session=db_session,
        user_session=_build_user_session(conversation_id),
        customer_id=uuid.UUID("00000000-0000-0000-0000-000000000999"),
        bus=ConversationBus(),
        crm=SimpleNamespace(),  # not read by hooks
    )


def _build_stub_agent() -> Agent:
    """Build a no-tools Agent stub for the streamer + hooks to read ``.name`` / ``.model``."""
    return Agent[_SDKAgentContext[AgentKitContext]](
        name="MockLlmIntegrationStub",
        model="gpt-5.4",
        instructions="(integration test stub)",
        tools=[],
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_mock_run_streamed_invokes_all_hooks(
    session: AsyncSession,
    seed_conversation: Conversation,
) -> None:
    """Pitfall #3 contract: a scenario with one tool call produces ≥ 1 ``turns``
    row + ≥ 1 ``tool_calls`` row AND fires all four hook callbacks in order.

    Without this enforcement, a future regression that silently dropped the
    hook invocations (the Pitfall #3 failure mode) would let seeded
    conversations appear in the admin list with empty Conversation Detail.
    """
    conversation_id = seed_conversation.id

    agent_kit_context = _build_agent_kit_context(session, conversation_id)
    real_hooks = PersistRunHooks(agent_kit_context)
    spy = SpyHooks(inner=real_hooks)

    agent_stub = _build_stub_agent()
    run_config_stub = SimpleNamespace()  # fake doesn't introspect run_config

    result = mock_run_streamed(
        agent_stub,
        [],
        context=agent_kit_context,
        run_config=run_config_stub,
        hooks=spy,
        max_turns=10,
        scenario=SCENARIO_ORDER_STATUS,
    )
    async for _ in result.stream_events():
        pass

    # The result must report completion via the documented surface attribute.
    assert result.is_complete is True, (
        "MockRunResultStreaming.is_complete must flip to True after stream_events drains"
    )

    # Callback order: agent_start → tool_start → tool_end → agent_end.
    assert "on_agent_start" in spy.call_log, (
        f"on_agent_start missing from {spy.call_log}"
    )
    assert any(s.startswith("on_tool_start:") for s in spy.call_log), (
        f"no on_tool_start:* in {spy.call_log}"
    )
    assert any(s.startswith("on_tool_end:") for s in spy.call_log), (
        f"no on_tool_end:* in {spy.call_log}"
    )
    assert "on_agent_end" in spy.call_log, (
        f"on_agent_end missing from {spy.call_log}"
    )
    # Strict order: on_agent_start comes before any tool callback, and
    # on_agent_end comes after every tool callback.
    start_idx = spy.call_log.index("on_agent_start")
    end_idx = spy.call_log.index("on_agent_end")
    tool_indices = [
        i for i, s in enumerate(spy.call_log)
        if s.startswith("on_tool_start:") or s.startswith("on_tool_end:")
    ]
    assert all(start_idx < ti < end_idx for ti in tool_indices), (
        f"hook order broken — start={start_idx} end={end_idx} tools={tool_indices} "
        f"log={spy.call_log}"
    )

    # Flush so the SELECT below sees the rows the hooks INSERTed.
    await session.flush()

    # Pitfall #3 contract — empty-turns-table failure mode.
    turn_count = await session.scalar(
        select(func.count(Turn.id)).where(Turn.conversation_id == conversation_id)
    )
    assert turn_count is not None and turn_count >= 1, (
        f"Pitfall #3 — empty turns table; hook integration broken (count={turn_count})"
    )

    # SCENARIO_ORDER_STATUS has exactly 1 tool call; assert ≥ 1 row.
    tool_call_count = await session.scalar(
        select(func.count(ToolCall.id))
        .join(Turn, ToolCall.turn_id == Turn.id)
        .where(Turn.conversation_id == conversation_id)
    )
    assert tool_call_count is not None and tool_call_count >= 1, (
        f"SCENARIO_ORDER_STATUS has 1 tool call; expected ≥ 1 row (got {tool_call_count})"
    )


@pytest.mark.asyncio
async def test_mock_run_streamed_no_tool_call_scenario(
    session: AsyncSession,
    seed_conversation: Conversation,
) -> None:
    """A scenario with an empty ``tool_calls`` tuple fires ONLY the agent hooks.

    ``on_tool_start`` / ``on_tool_end`` must NOT be invoked when a scenario
    has zero tool calls. The persisted state mirrors: ≥ 1 ``turns`` row
    (still the assistant Turn), exactly 0 ``tool_calls`` rows.
    """
    conversation_id = seed_conversation.id

    agent_kit_context = _build_agent_kit_context(session, conversation_id)
    real_hooks = PersistRunHooks(agent_kit_context)
    spy = SpyHooks(inner=real_hooks)

    agent_stub = _build_stub_agent()
    run_config_stub = SimpleNamespace()

    result = mock_run_streamed(
        agent_stub,
        [],
        context=agent_kit_context,
        run_config=run_config_stub,
        hooks=spy,
        max_turns=10,
        scenario=SCENARIO_ATTACHMENT,
    )
    async for _ in result.stream_events():
        pass

    assert "on_agent_start" in spy.call_log, (
        f"on_agent_start missing from {spy.call_log}"
    )
    assert "on_agent_end" in spy.call_log, (
        f"on_agent_end missing from {spy.call_log}"
    )
    assert not any(s.startswith("on_tool_start") for s in spy.call_log), (
        f"on_tool_start unexpectedly fired on zero-tool scenario: {spy.call_log}"
    )
    assert not any(s.startswith("on_tool_end") for s in spy.call_log), (
        f"on_tool_end unexpectedly fired on zero-tool scenario: {spy.call_log}"
    )

    await session.flush()

    turn_count = await session.scalar(
        select(func.count(Turn.id)).where(Turn.conversation_id == conversation_id)
    )
    assert turn_count is not None and turn_count >= 1, (
        f"expected ≥ 1 turn row; got {turn_count}"
    )

    tool_call_count = await session.scalar(
        select(func.count(ToolCall.id))
        .join(Turn, ToolCall.turn_id == Turn.id)
        .where(Turn.conversation_id == conversation_id)
    )
    assert tool_call_count == 0, (
        f"SCENARIO_ATTACHMENT has zero tool calls; expected 0 rows (got {tool_call_count})"
    )
