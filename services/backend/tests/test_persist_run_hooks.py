"""PersistRunHooks tests — covers OBS-01, OBS-02, OBS-03.

Populated in plan 05-05 (Wave 2). Drives the hook methods directly without
the SDK Runner — unit-level tests that PersistRunHooks writes the right rows.

Test fixture strategy: build a ``types.SimpleNamespace`` shim instead of a real
``AgentKitContext`` dataclass, because the real dataclass won't have ``bus``
and ``crm`` fields until Plan 05-08 (Wave 3) lands. PersistRunHooks accesses
fields by attribute name (duck-typed); a SimpleNamespace with the same five
attribute names satisfies the contract without preempting Plan 05-08's
ownership of the dataclass extension (D-19).

OBS-01 grep gate (``test_persist_run_hooks_is_only_turn_writer``) reads each
``.py`` file under ``services/backend/app/`` as text, strips comment-only lines
BEFORE grepping, and asserts that ``session.add(Turn(`` / ``session.add(ToolCall(``
appear ONLY in ``app/agents/hooks.py``. The strip-comments step prevents the
test itself or any docstring/comment that mentions the literal pattern from
becoming a self-invalidating gate (Phase 5 PROMPT critical_rules).
"""
from __future__ import annotations

import pathlib
import types
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.hooks import PersistRunHooks
from app.auth.user_session import UserSession
from app.persistence.models.conversation import Conversation
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn
from app.pubsub.bus import ConversationBus


def _make_user_session(conversation_id: uuid.UUID) -> UserSession:
    return UserSession(
        conversation_id=conversation_id,
        user_name="Alice",
        iat=0,
        exp=2_000_000_000,
    )


def _make_context(session: AsyncSession, conversation: Conversation) -> types.SimpleNamespace:
    # AgentKitContext.bus/crm land in Plan 05-08 (Wave 3); use shim until then.
    # PersistRunHooks accesses fields by attribute name (duck-typed); a
    # SimpleNamespace with the same five attribute names satisfies the contract
    # without preempting Plan 05-08's ownership of the AgentKitContext dataclass
    # extension (D-19).
    request = types.SimpleNamespace()
    crm = types.SimpleNamespace()
    bus = ConversationBus()
    return types.SimpleNamespace(
        request=request,
        db_session=session,
        user_session=_make_user_session(conversation.id),
        bus=bus,
        crm=crm,
    )


def _make_fake_agent(*, name: str, model: str) -> types.SimpleNamespace:
    return types.SimpleNamespace(name=name, model=model, tools=[])


def _make_fake_hook_context() -> types.SimpleNamespace:
    # Minimal AgentHookContext / RunContextWrapper / ToolContext shape — hook
    # methods only access ``.tool_call_id`` (optional, falls back to tool.name)
    # and don't otherwise inspect this object.
    return types.SimpleNamespace(tool_call_id="t-fake-1")


def _make_fake_tool(*, name: str) -> types.SimpleNamespace:
    return types.SimpleNamespace(name=name)


@pytest_asyncio.fixture
async def conversation(session: AsyncSession) -> Conversation:
    conv = Conversation(user_name="Alice", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    session.add(conv)
    await session.commit()
    await session.refresh(conv)
    return conv


def test_persist_run_hooks_is_only_turn_writer() -> None:
    """OBS-01: app/agents/hooks.py is the ONLY file that issues
    ``session.add(Turn(`` / ``session.add(ToolCall(``."""
    backend_app = pathlib.Path(__file__).resolve().parents[1] / "app"
    offenders: list[str] = []
    for py_file in backend_app.rglob("*.py"):
        if py_file.name == "hooks.py":
            continue
        text = py_file.read_text()
        # Strip comment-only lines to avoid a self-invalidating grep gate
        # (a docstring or comment elsewhere mentioning the literal pattern
        # would otherwise trip this test against an innocent file).
        clean = "\n".join(
            line for line in text.splitlines() if not line.strip().startswith("#")
        )
        if "session.add(Turn(" in clean or "session.add(ToolCall(" in clean:
            offenders.append(str(py_file))
    assert not offenders, (
        f"OBS-01 violation: Turn / ToolCall written outside hooks.py: {offenders}"
    )


@pytest.mark.asyncio
async def test_on_agent_end_writes_turn_with_tokens(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """OBS-02: PersistRunHooks.on_agent_end writes a Turn row with token totals."""
    ctx = _make_context(session, conversation)
    hooks = PersistRunHooks(ctx)  # type: ignore[arg-type]  # SimpleNamespace shim until Plan 05-08
    agent = _make_fake_agent(name="OrderLookupAgent", model="gpt-5.4-mini")
    hook_ctx = _make_fake_hook_context()

    await hooks.on_agent_start(hook_ctx, agent)
    # Simulate on_llm_end accumulating tokens (bypass the LLM call)
    assert hooks._open is not None
    hooks._open.input_tokens = 50
    hooks._open.output_tokens = 30
    hooks._open.total_tokens = 80
    await hooks.on_agent_end(hook_ctx, agent, output="hello world")
    await session.commit()

    rows = (
        await session.execute(
            select(Turn).where(Turn.conversation_id == conversation.id),
        )
    ).scalars().all()
    assert len(rows) == 1
    row = rows[0]
    assert row.agent_name == "OrderLookupAgent"
    assert row.role == "assistant"
    assert row.input_tokens == 50
    assert row.output_tokens == 30
    assert row.completed_at is not None
    assert row.duration_ms is not None
    assert row.error is None  # success path; D-08/D-10 only set error on crash
    assert row.content == "hello world"


@pytest.mark.asyncio
async def test_on_tool_end_writes_tool_call(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """OBS-03: every tool call writes a ToolCall row (success path)."""
    ctx = _make_context(session, conversation)
    hooks = PersistRunHooks(ctx)  # type: ignore[arg-type]  # SimpleNamespace shim until Plan 05-08
    agent = _make_fake_agent(name="OrderLookupAgent", model="gpt-5.4-mini")
    hook_ctx = _make_fake_hook_context()

    await hooks.on_agent_start(hook_ctx, agent)
    fake_tool = _make_fake_tool(name="get_order_status")
    await hooks.on_tool_start(hook_ctx, agent, fake_tool)
    await hooks.on_tool_end(
        hook_ctx,
        agent,
        fake_tool,
        result='{"id":"abc","status":"shipped"}',
    )
    await hooks.on_agent_end(hook_ctx, agent, output="...")
    await session.commit()

    rows = (
        await session.execute(
            select(ToolCall).where(ToolCall.tool_name == "get_order_status"),
        )
    ).scalars().all()
    assert len(rows) == 1
    assert rows[0].error is None
    assert rows[0].result_json == {"id": "abc", "status": "shipped"}


# ---------------------------------------------------------------------------
# Bug A regression (quick task 260507-0hl) — Conversation.last_activity_at must
# be bumped on every persisted activity so the Phase 7.2 lazy idle-promotion
# (_persist_idle_status_if_needed) does not collapse ended_at onto created_at
# for healthy in-progress conversations.
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_on_agent_end_bumps_conversation_last_activity_at(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """Bug A (260507-0hl): on_agent_end UPDATEs Conversation.last_activity_at."""
    ctx = _make_context(session, conversation)
    hooks = PersistRunHooks(ctx)  # type: ignore[arg-type]
    agent = _make_fake_agent(name="OrderLookupAgent", model="gpt-5.4-mini")
    hook_ctx = _make_fake_hook_context()

    before = conversation.last_activity_at
    await hooks.on_agent_start(hook_ctx, agent)
    await hooks.on_agent_end(hook_ctx, agent, output="ok")
    await session.commit()
    await session.refresh(conversation)

    assert conversation.last_activity_at > before


@pytest.mark.asyncio
async def test_on_tool_end_bumps_conversation_last_activity_at(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """Bug A (260507-0hl): on_tool_end UPDATEs Conversation.last_activity_at."""
    ctx = _make_context(session, conversation)
    hooks = PersistRunHooks(ctx)  # type: ignore[arg-type]
    agent = _make_fake_agent(name="OrderLookupAgent", model="gpt-5.4-mini")
    hook_ctx = _make_fake_hook_context()

    await hooks.on_agent_start(hook_ctx, agent)
    fake_tool = _make_fake_tool(name="get_order_status")
    await hooks.on_tool_start(hook_ctx, agent, fake_tool)

    # Snapshot last_activity_at AFTER on_agent_start (which already bumps via
    # downstream commit) so we're asserting the on_tool_end bump specifically.
    await session.commit()
    await session.refresh(conversation)
    before = conversation.last_activity_at

    await hooks.on_tool_end(hook_ctx, agent, fake_tool, result='{"ok": true}')
    await session.commit()
    await session.refresh(conversation)

    assert conversation.last_activity_at > before


@pytest.mark.asyncio
async def test_close_open_turn_with_error_bumps_conversation_last_activity_at(
    session: AsyncSession,
    conversation: Conversation,
) -> None:
    """Bug A (260507-0hl): error-close path UPDATEs Conversation.last_activity_at."""
    ctx = _make_context(session, conversation)
    hooks = PersistRunHooks(ctx)  # type: ignore[arg-type]
    agent = _make_fake_agent(name="OrderLookupAgent", model="gpt-5.4-mini")
    hook_ctx = _make_fake_hook_context()

    await hooks.on_agent_start(hook_ctx, agent)
    await session.commit()
    await session.refresh(conversation)
    before = conversation.last_activity_at

    await hooks.close_open_turn_with_error(RuntimeError("boom"))
    await session.commit()
    await session.refresh(conversation)

    assert conversation.last_activity_at > before
