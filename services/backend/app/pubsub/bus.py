"""ConversationBus — in-process pub/sub primitive (D-21 + D-25).

Single-worker uvicorn dependency (BEND-07 / Pitfall #3); swappable to Redis
pub/sub via the same interface for commercial forks (ARCHITECTURE §11 Pattern 4).
maxsize=256 per subscriber queue; drop-on-full publish per D-21 (slow subscribers
catch up via Phase 6's snapshot-on-WS-connect pattern).

Lossy-by-design semantics (WR-07): events published to a conversation with NO
subscribers are dropped silently — Phase 6 admin WS reviewers must NOT assume
at-least-once delivery. The ``bus_events_dropped_total{reason="no_subscriber"}``
counter exposes this so a missing live event is diagnosable from /metrics
rather than "vanishing into the ether". Slow-consumer drops are tagged
``reason="queue_full"`` for the same reason.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from collections import defaultdict
from typing import Protocol, runtime_checkable

from app.obs.metrics import bus_events_dropped_total
from app.pubsub.events import ConversationEvent

logger = logging.getLogger(__name__)


class ConversationBus:
    """In-process pub/sub keyed by conversation_id."""

    def __init__(self) -> None:
        self._subs: dict[uuid.UUID, set[asyncio.Queue[ConversationEvent]]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def subscribe(self, conv_id: uuid.UUID) -> asyncio.Queue[ConversationEvent]:
        q: asyncio.Queue[ConversationEvent] = asyncio.Queue(maxsize=256)
        async with self._lock:
            self._subs[conv_id].add(q)
        return q

    async def unsubscribe(
        self, conv_id: uuid.UUID, q: asyncio.Queue[ConversationEvent],
    ) -> None:
        # WR-02: read via .get() so a never-subscribed conv_id doesn't trigger
        # the defaultdict factory (which would create + immediately delete an
        # empty set under the lock). Idempotent on never-subscribed input AND
        # robust against future Protocol impls (e.g. RedisConversationBus)
        # that don't carry a defaultdict fingerprint.
        async with self._lock:
            queues = self._subs.get(conv_id)
            if queues is None:
                return
            queues.discard(q)
            if not queues:
                del self._subs[conv_id]

    async def publish(self, event: ConversationEvent) -> None:
        conv_id = event.conversation_id      # D-12: every event carries this field
        async with self._lock:
            queues = list(self._subs.get(conv_id, ()))
        if not queues:
            # WR-07: no subscriber — Phase 6 admin WS may connect after a
            # conversation already produced events. Surface this as a
            # diagnostic counter rather than silently dropping.
            bus_events_dropped_total.labels(
                reason="no_subscriber", event_type=event.type,
            ).inc()
            return
        for q in queues:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                bus_events_dropped_total.labels(
                    reason="queue_full", event_type=event.type,
                ).inc()
                logger.warning(
                    "ConversationBus drop-on-full",
                    extra={
                        "conversation_id": str(conv_id),
                        "event_type": event.type,
                    },
                )


# ============================================================================
# Phase 6 D-39: ConversationBusProtocol — swap-ready interface for SC #5.
# ============================================================================
#
# Single-worker uvicorn dependency (BEND-07 / Pitfall #3): the in-process
# asyncio.Queue impl above only fans out within ONE process. ROADMAP Phase 6
# success criterion #5 reads:
#
#   "Running the backend with --workers 2 and opening two admin clients still
#    results in both clients seeing every event for a watched conversation
#    (i.e. either single-worker is pinned with a documented comment or the bus
#    has a swappable Redis pub/sub interface verified by test)"
#
# Phase 6 satisfies via the OR clause:
#   - --workers 1 is pinned in services/backend/Dockerfile + compose (Phase 5 D-25)
#   - This Protocol declaration asserts the swap surface
#   - tests/test_pubsub_bus_protocol.py asserts ConversationBus conforms
#   - app/api/admin/ws.py module docstring (Plan 06-06) explains the dependency
#
# A commercial fork swapping to Redis pub/sub builds a class implementing
# ConversationBusProtocol (e.g., RedisConversationBus); the WS handler stays
# unchanged because it only depends on this Protocol shape, not the concrete
# class. See ARCHITECTURE.md §11 Pattern 4.
# ============================================================================


@runtime_checkable
class ConversationBusProtocol(Protocol):
    """Swap-ready ConversationBus surface (D-39 / SC #5 / Pitfall #3 mitigation).

    Future Redis-backed implementations conform to this Protocol so the WS
    handler in app/api/admin/ws.py swaps without code changes. The
    runtime-checkable decorator above enables ``isinstance(bus,
    ConversationBusProtocol)`` at test time.

    Note: Protocols are structural — a class is considered a subtype if it
    implements all three async methods with matching signatures. ConversationBus
    above already does, so `isinstance(ConversationBus(), ConversationBusProtocol)`
    returns True without any explicit inheritance.
    """

    async def subscribe(self, conv_id: uuid.UUID) -> asyncio.Queue[ConversationEvent]:
        """Subscribe to events for a conversation. Returns a fresh Queue."""
        ...

    async def unsubscribe(
        self,
        conv_id: uuid.UUID,
        q: asyncio.Queue[ConversationEvent],
    ) -> None:
        """Stop fanning out events to this queue. Safe to call multiple times."""
        ...

    async def publish(self, event: ConversationEvent) -> None:
        """Fan out event to all subscribers of event.conversation_id."""
        ...
