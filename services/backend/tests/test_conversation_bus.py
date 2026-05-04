"""ConversationBus tests — covers OBS-05 (subscribe / unsubscribe / publish + drop-on-full).

Populated in plan 05-02 (Wave 1).
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime

import pytest

from app.pubsub.bus import ConversationBus
from app.pubsub.events import TurnStarted


def _make_event(conv_id: uuid.UUID) -> TurnStarted:
    return TurnStarted(
        conversation_id=conv_id,
        turn_id=uuid.uuid4(),
        agent_name="TriageAgent",
        model="gpt-5.4",
        started_at=datetime.now(UTC),
    )


@pytest.mark.asyncio
async def test_subscribe_returns_queue() -> None:
    bus = ConversationBus()
    conv_id = uuid.uuid4()
    q = await bus.subscribe(conv_id)
    assert isinstance(q, asyncio.Queue)
    assert q.maxsize == 256        # D-21


@pytest.mark.asyncio
async def test_publish_delivers_to_subscribers() -> None:
    bus = ConversationBus()
    conv_id = uuid.uuid4()
    q1 = await bus.subscribe(conv_id)
    q2 = await bus.subscribe(conv_id)
    event = _make_event(conv_id)
    await bus.publish(event)
    assert (await asyncio.wait_for(q1.get(), timeout=0.1)).turn_id == event.turn_id
    assert (await asyncio.wait_for(q2.get(), timeout=0.1)).turn_id == event.turn_id


@pytest.mark.asyncio
async def test_drop_on_full_does_not_block(caplog: pytest.LogCaptureFixture) -> None:
    bus = ConversationBus()
    conv_id = uuid.uuid4()
    q = await bus.subscribe(conv_id)
    for _ in range(256):
        q.put_nowait(_make_event(conv_id))
    with caplog.at_level("WARNING", logger="app.pubsub.bus"):
        await bus.publish(_make_event(conv_id))
    assert any("drop-on-full" in rec.message for rec in caplog.records), (
        f"Expected 'drop-on-full' warning; got: {[r.message for r in caplog.records]}"
    )


@pytest.mark.asyncio
async def test_unsubscribe_removes_queue() -> None:
    bus = ConversationBus()
    conv_id = uuid.uuid4()
    q = await bus.subscribe(conv_id)
    await bus.unsubscribe(conv_id, q)
    await bus.publish(_make_event(conv_id))
    assert q.empty()
