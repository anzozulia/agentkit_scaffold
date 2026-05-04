"""ConversationBus — in-process pub/sub primitive (D-21 + D-25).

Single-worker uvicorn dependency (BEND-07 / Pitfall #3); swappable to Redis
pub/sub via the same interface for commercial forks (ARCHITECTURE §11 Pattern 4).
maxsize=256 per subscriber queue; drop-on-full publish per D-21 (slow subscribers
catch up via Phase 6's snapshot-on-WS-connect pattern).
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from collections import defaultdict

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
        async with self._lock:
            self._subs[conv_id].discard(q)
            if not self._subs[conv_id]:
                del self._subs[conv_id]

    async def publish(self, event: ConversationEvent) -> None:
        conv_id = event.conversation_id      # D-12: every event carries this field
        async with self._lock:
            queues = list(self._subs.get(conv_id, ()))
        for q in queues:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                logger.warning(
                    "ConversationBus drop-on-full",
                    extra={
                        "conversation_id": str(conv_id),
                        "event_type": event.type,
                    },
                )
