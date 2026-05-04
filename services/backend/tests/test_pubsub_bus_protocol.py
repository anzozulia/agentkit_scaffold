"""Unit tests for ConversationBusProtocol — Phase 6 Plan 06-02 contract.

Asserts D-39 SC #5 OR-clause: ConversationBus conforms to ConversationBusProtocol.
A future Redis-backed swap (commercial fork) MUST also conform; this test
guards the Protocol surface against accidental drift.

Two tests:
1. test_bus_conforms_to_protocol — isinstance check with @runtime_checkable
2. test_subscribe_publish_unsubscribe_round_trip — all 5 event types round-trip
   through subscribe -> publish -> queue.get -> unsubscribe.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime

import pytest

from app.pubsub.bus import ConversationBus, ConversationBusProtocol
from app.pubsub.events import (
    ConversationEvent,
    Handoff,
    ToolCallCompleted,
    ToolCallStarted,
    TurnCompleted,
    TurnStarted,
)


def test_bus_conforms_to_protocol() -> None:
    """D-39: ConversationBus is a structural subtype of ConversationBusProtocol.

    @runtime_checkable on the Protocol enables isinstance at runtime.
    A future Redis-backed RedisConversationBus must also pass this assertion.
    """
    bus = ConversationBus()
    assert isinstance(bus, ConversationBusProtocol), (
        "ConversationBus must conform to ConversationBusProtocol "
        "(D-39 / SC #5 / Pitfall #3 mitigation). If this test fails, the "
        "Protocol surface drifted from the concrete impl — review bus.py."
    )


@pytest.mark.asyncio
async def test_subscribe_publish_unsubscribe_round_trip() -> None:
    """All 5 ConversationEvent types round-trip through the bus.

    Order: subscribe (get queue) -> publish 5 events -> drain queue -> unsubscribe.
    Asserts no event types are dropped + the discriminator field round-trips.
    """
    bus = ConversationBus()
    conv_id = uuid.uuid4()
    queue = await bus.subscribe(conv_id)

    now = datetime.now(UTC)
    turn_id_1 = uuid.uuid4()
    turn_id_2 = uuid.uuid4()
    # NOTE: list[ConversationEvent] (the discriminated-union alias) — mypy
    # otherwise infers list[_BaseEvent] from the heterogeneous literal and
    # rejects bus.publish(ev) which expects the union shape.
    events: list[ConversationEvent] = [
        TurnStarted(
            conversation_id=conv_id,
            turn_id=turn_id_1,
            agent_name="TriageAgent",
            model="gpt-5.4",
            started_at=now,
        ),
        ToolCallStarted(
            conversation_id=conv_id,
            turn_id=turn_id_1,
            tool_call_id="call_abc",
            tool_name="get_order_status",
            started_at=now,
        ),
        ToolCallCompleted(
            conversation_id=conv_id,
            turn_id=turn_id_1,
            tool_call_id="call_abc",
            tool_name="get_order_status",
            completed_at=now,
            duration_ms=42,
        ),
        Handoff(
            conversation_id=conv_id,
            from_agent="TriageAgent",
            to_agent="OrderLookupAgent",
            at=now,
        ),
        TurnCompleted(
            conversation_id=conv_id,
            turn_id=turn_id_2,
            agent_name="OrderLookupAgent",
            completed_at=now,
            duration_ms=2300,
        ),
    ]
    for ev in events:
        await bus.publish(ev)

    received: list[ConversationEvent] = []
    while not queue.empty():
        received.append(queue.get_nowait())
    assert len(received) == 5, f"expected 5 events, got {len(received)}"
    assert {e.type for e in received} == {
        "turn_started",
        "tool_call_started",
        "tool_call_completed",
        "handoff",
        "turn_completed",
    }

    # Unsubscribe; subsequent publish must NOT enqueue.
    await bus.unsubscribe(conv_id, queue)
    await bus.publish(
        TurnStarted(
            conversation_id=conv_id,
            turn_id=uuid.uuid4(),
            agent_name="TriageAgent",
            model="gpt-5.4",
            started_at=now,
        )
    )
    # The queue is now detached; a non-blocking get should raise.
    with pytest.raises(asyncio.QueueEmpty):
        queue.get_nowait()
