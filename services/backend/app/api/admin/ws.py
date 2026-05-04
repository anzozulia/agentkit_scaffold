"""Admin live-conversation WebSocket — Phase 6 WS-01..WS-04 / AUTH-05.

Single endpoint:
    WS /api/admin/ws/conversations/{conv_id}

Single-worker uvicorn dependency (BEND-07 / Pitfall #3): the in-process
ConversationBus only fans out within ONE process. ROADMAP SC #5 satisfied via
the OR clause (D-39):
- --workers 1 pinned in services/backend/Dockerfile (Phase 5 D-25)
- This module's docstring (you are reading it)
- ConversationBusProtocol declared in app/pubsub/bus.py (Plan 06-02)
- tests/test_pubsub_bus_protocol.py asserts the Protocol surface (Plan 06-02)

A commercial fork swapping to Redis pub/sub builds a class implementing
ConversationBusProtocol; this WS handler stays unchanged.

Lifecycle (D-46 / D-47):
1. Auth via Sec-WebSocket-Protocol: Bearer.<jwt> subprotocol — close 1008 on fail
2. Conversation existence pre-check via ConversationRepo.get_by_id (org_id-filtered; B2 mitigation) — close 1008 on unknown conv_id
3. Snapshot read via ConversationRepo.get_full_detail (same data as REST detail; D-37; org_id-filtered)
4. Subscribe to bus BEFORE accept (Pitfall C — avoid event drops)
5. Accept with EXACT bearer subprotocol echo (RFC 6455 §4.2.2 / Pitfall A)
6. Send snapshot frame {seq:0, server_ts, type:'snapshot', data:...}
7. Pump loop with 30s heartbeat ping (D-38)
8. Cleanup: bus.unsubscribe in finally block

Pitfall #8 mitigation (D-47): session is acquired via `async with
websocket.app.state.sessionmaker() as session:` for the auth+snapshot block
ONLY; the pump loop does NOT use the session. The snapshot read happens INSIDE
the async-with block; the session is released BEFORE accept() and the pump
loop starts.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.auth.ws import WSAuthError, authenticate_ws
from app.persistence.repos.conversation import ConversationRepo

logger = logging.getLogger(__name__)
ws_router = APIRouter(prefix="/ws")  # mounted under /api/admin


def _utcnow_iso() -> str:
    """ISO8601 UTC string for envelope server_ts (D-36).

    Format: '2026-05-04T14:30:00Z' (Z suffix, NOT '+00:00').
    """
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _event_ts(event) -> str:  # type: ignore[no-untyped-def]
    """Extract intrinsic timestamp from a ConversationEvent.

    Phase 5 events.py: TurnStarted.started_at, TurnCompleted.completed_at,
    ToolCallStarted.started_at, ToolCallCompleted.completed_at, Handoff.at.

    Returns ISO8601 UTC string with a 'Z' suffix (D-36). Fallback to
    _utcnow_iso() should never fire in v1 (all 5 event types have an
    intrinsic timestamp); kept defensive.

    WR-03: coerce naive datetimes to UTC before isoformat so the wire shape
    is invariant. PersistRunHooks always passes datetime.now(UTC) (Phase 5
    D-09), but the events.py Pydantic types accept naive datetimes silently;
    explicit coercion here means a future code path that drops tzinfo still
    produces a well-formed 'Z'-suffixed string instead of a naive
    'YYYY-MM-DDTHH:MM:SS' that the FE would see ambiguously.
    """
    for attr in ("started_at", "completed_at", "at"):
        ts = getattr(event, attr, None)
        if ts is not None:
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=UTC)
            else:
                ts = ts.astimezone(UTC)
            return ts.isoformat().replace("+00:00", "Z")
    return _utcnow_iso()


@ws_router.websocket("/conversations/{conv_id}")
async def admin_conversation_ws(
    websocket: WebSocket,
    conv_id: uuid.UUID,
) -> None:
    """Admin live conversation WebSocket (D-47 lifecycle).

    Auth via subprotocol JWT; snapshot-on-connect (D-35); pump live events with
    seq+server_ts envelope (D-36); 30s ping heartbeat (D-38).

    Server-only after accept (D-53): NO websocket.receive_*() calls in the
    pump loop. If the FE accidentally sends a frame, it's dropped silently.
    """
    bus = websocket.app.state.bus

    # ---- Auth + snapshot block — session lifetime scoped to async with ----
    # Pitfall #8 / D-47: SessionDep would hold the session for the WS lifetime;
    # explicit `async with sessionmaker()` releases the session BEFORE the pump
    # loop starts.
    async with websocket.app.state.sessionmaker() as session:
        try:
            admin, bearer = await authenticate_ws(websocket, session)
        except WSAuthError as e:
            await websocket.close(code=1008, reason=str(e))
            return

        # Existence pre-check + snapshot — BOTH go through ConversationRepo so the
        # ADR 0001 org_id filter is applied uniformly. A raw SELECT here would
        # leak cross-org existence to authenticated admins (B2 mitigation, Plan
        # 06-06 revision). The pre-check uses the lightweight get_by_id added in
        # Plan 06-03; the snapshot uses the existing get_full_detail.
        repo = ConversationRepo(session)
        conv = await repo.get_by_id(conv_id)
        if conv is None:
            await websocket.close(code=1008, reason="unknown conversation")
            return
        snapshot = await repo.get_full_detail(conv_id)
        # Defensive: get_by_id returned a row, so get_full_detail should too.
        # None here means a race (concurrent delete) — treat like unknown.
        if snapshot is None:
            await websocket.close(code=1008, reason="unknown conversation")
            return
    # session is now closed. Pump loop below uses no DB.

    # ---- Subscribe BEFORE accept (Pitfall C) ----
    # Subscribing before accept ensures we don't drop events fired between
    # accept and our first queue.get(). Phase 5 D-21 lossy-by-design + this
    # plan's snapshot-on-connect (D-35) cover the small race window.
    queue = await bus.subscribe(conv_id)

    # ---- Accept with exact bearer echo (RFC 6455 / Pitfall A) ----
    await websocket.accept(subprotocol=bearer)
    seq = 0
    try:
        # Snapshot frame (seq=0; D-36).
        await websocket.send_json(
            {
                "seq": seq,
                "server_ts": _utcnow_iso(),
                "type": "snapshot",
                "data": snapshot.model_dump(mode="json"),
            }
        )

        # Pump loop with 30s heartbeat (D-38).
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
            except asyncio.TimeoutError:
                seq += 1
                await websocket.send_json(
                    {
                        "seq": seq,
                        "server_ts": _utcnow_iso(),
                        "type": "ping",
                        "data": {},
                    }
                )
                continue
            seq += 1
            await websocket.send_json(
                {
                    "seq": seq,
                    "server_ts": _event_ts(event),
                    "type": event.type,
                    "data": event.model_dump(mode="json"),
                }
            )
    except WebSocketDisconnect:
        # Normal client close — no logging noise.
        pass
    except asyncio.CancelledError:
        # Rule 1 (Plan 06-06 deviation): re-raise CancelledError so asyncio's
        # task-cancellation contract is honoured. The defensive `except Exception`
        # below MUST NOT swallow cancellation — that breaks shutdown on the
        # ASGIWebSocketTransport test path (and on production when uvicorn
        # signals shutdown). The finally block below still runs and unsubscribes
        # cleanly because Python guarantees finally execution on raise.
        raise
    except Exception:  # noqa: BLE001 — defensive catch for non-cancel errors only
        # WR-01: log with structured context so production triage of repeated
        # 1011s can correlate seq + subscriber count rather than chasing a
        # generic "pump error". `contextlib.suppress(RuntimeError)` replaces
        # the bare try/except — same idempotency, no swallowed traceback.
        logger.exception(
            "admin_conversation_ws pump unexpected error",
            extra={
                "conv_id": str(conv_id),
                "seq": seq,
                "subscriber_count": len(bus._subs.get(conv_id, ())),
            },
        )
        with contextlib.suppress(RuntimeError):
            # Already closed by Starlette — idempotent.
            await websocket.close(code=1011, reason="internal error")
    finally:
        await bus.unsubscribe(conv_id, queue)
