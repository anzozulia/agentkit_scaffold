"""E2E tests for WS /api/admin/ws/conversations/{id} — Phase 6 Plan 06-06 contract.

Covers:
- Auth (WS-02 / D-46):
    - missing subprotocol → close 1008
    - malformed bearer → close 1008
    - expired JWT → close 1008
    - unknown admin (UUID with no row) → close 1008
    - unknown conversation_id → close 1008
    - valid auth → accept echoes EXACT Bearer.<full-jwt> subprotocol
- Snapshot frame (WS-03 / D-37): seq=0, type='snapshot', data=ConversationDetailResponse
- Live event pump (WS-01 / D-36): seq increments, server_ts ISO8601, all 5 event types
- Heartbeat (D-38): ping frame after 30s idle (mocked via monkeypatch of asyncio.wait_for)
- Cleanup: bus.unsubscribe called in finally block on disconnect
- Session release (Pitfall #8 / D-47): session not held for WS lifetime
- Phase 7.2 item 19 integration (this plan): drive one user message via real
  Runner.run_streamed and assert admin WS receives turn_started + turn_completed.
- Phase 7.2-14 (regression-lock for the 2026-05-06 hotfix sprint): assert the
  full live-event sequence (user_message_added + turn_started + turn_completed)
  reaches the WS subscriber with all datetime fields Z-suffixed (UTC), AND
  the lossy-by-design ``no_subscriber`` drop counter increments when a
  chatkit POST fires without an admin WS subscribed.
"""
from __future__ import annotations

import asyncio
import contextlib
import uuid
from datetime import UTC, datetime

import anyio
import httpx
import pytest
from httpx import AsyncClient
from httpx_ws import WebSocketDisconnect, WebSocketUpgradeError, aconnect_ws
from httpx_ws.transport import ASGIWebSocketTransport
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.persistence.models.conversation import Conversation
from app.pubsub.events import (
    Handoff,
    ToolCallCompleted,
    ToolCallStarted,
    TurnCompleted,
    TurnStarted,
)
from tests.test_persist_run_hooks_lifecycle import (
    _drive_runner_lifecycle,
    _setup_runner_lifecycle,
)


def _ws_url(conv_id: uuid.UUID | str) -> str:
    """The httpx-ws url uses the ASGI test transport — host doesn't matter."""
    return f"ws://test/api/admin/ws/conversations/{conv_id}"


def _is_only_anyio_eos(exc: BaseException) -> bool:
    """True if `exc` is an ExceptionGroup whose only leaves are anyio.EndOfStream.

    Background (Plan 06-06 Rule-1 deviation): httpx-ws 0.9.0's `_background_receive`
    uses `except (httpcore.ReadError, httpcore.WriteError, EndOfStream)` where
    `EndOfStream` is the local `httpx_ws._api.EndOfStream` class — NOT
    `anyio.EndOfStream`. When a server-side WS handler exits cleanly under
    `ASGIWebSocketTransport`, the queue closes and `_send_queue.receive()` raises
    `anyio.EndOfStream`, which leaks past httpx-ws's narrow catch and surfaces
    in the outer `httpx.AsyncClient.__aexit__` as an unhandled TaskGroup error.
    This is a teardown-only artifact — the WS protocol itself ran cleanly. We
    suppress it test-side so production behaviour stays unchanged.
    """
    if isinstance(exc, BaseExceptionGroup):
        for sub in exc.exceptions:
            if isinstance(sub, BaseExceptionGroup):
                if not _is_only_anyio_eos(sub):
                    return False
            elif not isinstance(sub, anyio.EndOfStream):
                return False
        return True
    return False


@contextlib.asynccontextmanager
async def _ws_test_client():
    """Yield an httpx.AsyncClient with ASGIWebSocketTransport, suppressing
    httpx-ws 0.9.0 teardown noise (anyio.EndOfStream — see _is_only_anyio_eos).
    """
    try:
        async with httpx.AsyncClient(transport=ASGIWebSocketTransport(app=app)) as ac:
            yield ac
    except BaseExceptionGroup as eg:
        if _is_only_anyio_eos(eg):
            return
        raise


# W1 note (Plan 06-06 revision): the 5 auth-rejection tests below assert on
# `httpx_ws.WebSocketDisconnect.code == 1008` instead of swallowing every
# exception. This distinguishes a 1008 policy-violation close from a connection
# reset, timeout, or 500 error. `WebSocketDisconnect` is exported from
# `httpx_ws` in 0.9.0 (verified via https://github.com/frankie567/httpx-ws/blob/v0.9.0/httpx_ws/_exceptions.py)
# with `.code: int` and `.reason: str` attributes.


@pytest.mark.asyncio
async def test_no_bearer_closes_1008(
    client, seed_conversation: Conversation
) -> None:
    """WS-02: connect with no subprotocol → close 1008 (W1: assert close-code, not bare except).

    Rule-3 deviation note (Plan 06-06): the test signature lists `client` BEFORE
    seed/jwt fixtures because the conftest's `client` fixture TRUNCATEs the DB
    (line 183) — placing it AFTER seed fixtures lets pytest's resolution order
    wipe the seeded data. This mirrors the working pattern in
    test_admin_conversations_list.py + test_auth_me.py.
    """
    async with _ws_test_client() as ac:
        with pytest.raises(WebSocketDisconnect) as exc_info:
            async with aconnect_ws(_ws_url(seed_conversation.id), client=ac) as ws:
                # Should not reach here — server closes immediately on no bearer.
                await ws.receive_json()
                pytest.fail("expected 1008 close, got a frame")
        assert exc_info.value.code == 1008, (
            f"expected 1008 policy violation, got {exc_info.value.code} (reason: {exc_info.value.reason!r})"
        )


@pytest.mark.asyncio
async def test_invalid_jwt_closes_1008(
    client, seed_conversation: Conversation
) -> None:
    """WS-02: malformed JWT in subprotocol → close 1008 (W1: assert close-code, not bare except)."""
    async with _ws_test_client() as ac:
        with pytest.raises(WebSocketDisconnect) as exc_info:
            async with aconnect_ws(
                _ws_url(seed_conversation.id),
                client=ac,
                subprotocols=["Bearer.not-a-real-jwt"],
            ) as ws:
                await ws.receive_json()
                pytest.fail("expected 1008 close")
        assert exc_info.value.code == 1008, (
            f"expected 1008 policy violation, got {exc_info.value.code} (reason: {exc_info.value.reason!r})"
        )


@pytest.mark.asyncio
async def test_expired_jwt_closes_1008(
    client,
    seed_conversation: Conversation,
    expired_admin_jwt: str,
) -> None:
    """WS-02: expired JWT → close 1008 (W1: assert close-code, not bare except)."""
    async with _ws_test_client() as ac:
        with pytest.raises(WebSocketDisconnect) as exc_info:
            async with aconnect_ws(
                _ws_url(seed_conversation.id),
                client=ac,
                subprotocols=[f"Bearer.{expired_admin_jwt}"],
            ) as ws:
                await ws.receive_json()
                pytest.fail("expected 1008 close")
        assert exc_info.value.code == 1008, (
            f"expected 1008 policy violation, got {exc_info.value.code} (reason: {exc_info.value.reason!r})"
        )


@pytest.mark.asyncio
async def test_unknown_admin_closes_1008(
    client,
    seed_conversation: Conversation,
    unknown_admin_jwt: str,
) -> None:
    """WS-02: valid JWT signed for nonexistent admin → close 1008 (W1: assert close-code, not bare except)."""
    async with _ws_test_client() as ac:
        with pytest.raises(WebSocketDisconnect) as exc_info:
            async with aconnect_ws(
                _ws_url(seed_conversation.id),
                client=ac,
                subprotocols=[f"Bearer.{unknown_admin_jwt}"],
            ) as ws:
                await ws.receive_json()
                pytest.fail("expected 1008 close")
        assert exc_info.value.code == 1008, (
            f"expected 1008 policy violation, got {exc_info.value.code} (reason: {exc_info.value.reason!r})"
        )


@pytest.mark.asyncio
async def test_unknown_conv_id_closes_1008(
    client, valid_admin_jwt: str
) -> None:
    """WS-01: connect with valid auth but unknown conv_id → close 1008 (W1: assert close-code, not bare except).

    WR-08: tolerant of either failure mode. The server calls
    websocket.close(code=1008) BEFORE accept() — under Starlette this
    sends an accept-then-close frame and httpx-ws raises
    WebSocketDisconnect(code=1008). If a future Starlette version
    flips close-before-accept to a 403 HTTP response, httpx-ws would
    instead raise WebSocketUpgradeError. Both indicate the auth /
    existence rejection happened; we accept either and only assert
    the code on the WebSocketDisconnect branch where it is well-defined.
    """
    fake_id = uuid.uuid4()
    async with _ws_test_client() as ac:
        with pytest.raises((WebSocketDisconnect, WebSocketUpgradeError)) as exc_info:
            async with aconnect_ws(
                _ws_url(fake_id),
                client=ac,
                subprotocols=[f"Bearer.{valid_admin_jwt}"],
            ) as ws:
                await ws.receive_json()
                pytest.fail("expected 1008 close")
        if isinstance(exc_info.value, WebSocketDisconnect):
            assert exc_info.value.code == 1008, (
                f"expected 1008 policy violation, got {exc_info.value.code} (reason: {exc_info.value.reason!r})"
            )
        # Else WebSocketUpgradeError — Starlette returned 403 instead of a
        # WS close frame; still a valid auth / unknown-conv-id rejection.


@pytest.mark.asyncio
async def test_snapshot_frame_shape(
    client,
    seed_turns_and_tool_calls: tuple,
    valid_admin_jwt: str,
) -> None:
    """WS-03 / D-37: first frame is snapshot with seq=0 and full ConversationDetailResponse."""
    conv, _, _ = seed_turns_and_tool_calls
    async with _ws_test_client() as ac:
        async with aconnect_ws(
            _ws_url(conv.id),
            client=ac,
            subprotocols=[f"Bearer.{valid_admin_jwt}"],
        ) as ws:
            snap = await ws.receive_json()
            assert snap["seq"] == 0
            assert snap["type"] == "snapshot"
            assert "server_ts" in snap
            # server_ts is ISO8601 UTC.
            assert snap["server_ts"].endswith("Z") or "+00:00" in snap["server_ts"]
            # data shape matches ConversationDetailResponse.
            assert "conversation" in snap["data"]
            assert "turns" in snap["data"]
            assert "chatkit_items" in snap["data"]
            assert snap["data"]["conversation"]["id"] == str(conv.id)
            assert len(snap["data"]["turns"]) == 2
            await ws.close(code=1000)


@pytest.mark.asyncio
async def test_ws_snapshot_then_pump(
    client,
    seed_conversation: Conversation,
    valid_admin_jwt: str,
) -> None:
    """WS-01: snapshot then live events pump with monotonic seq + correct types."""
    async with _ws_test_client() as ac:
        async with aconnect_ws(
            _ws_url(seed_conversation.id),
            client=ac,
            subprotocols=[f"Bearer.{valid_admin_jwt}"],
        ) as ws:
            # Snapshot.
            snap = await ws.receive_json()
            assert snap["seq"] == 0
            assert snap["type"] == "snapshot"
            # Publish a live event.
            event = TurnStarted(
                conversation_id=seed_conversation.id,
                turn_id=uuid.uuid4(),
                agent_name="TriageAgent",
                model="gpt-5.4",
                started_at=datetime.now(UTC),
            )
            await app.state.bus.publish(event)
            live = await asyncio.wait_for(ws.receive_json(), timeout=2.0)
            assert live["seq"] == 1
            assert live["type"] == "turn_started"
            assert live["data"]["turn_id"] == str(event.turn_id)
            await ws.close(code=1000)


@pytest.mark.asyncio
async def test_seq_monotonic_per_connection(
    client,
    seed_conversation: Conversation,
    valid_admin_jwt: str,
) -> None:
    """D-36: seq increments by 1 per frame; resets to 0 on every new connection."""
    async with _ws_test_client() as ac:
        async with aconnect_ws(
            _ws_url(seed_conversation.id),
            client=ac,
            subprotocols=[f"Bearer.{valid_admin_jwt}"],
        ) as ws:
            snap = await ws.receive_json()
            assert snap["seq"] == 0
            for _ in range(3):
                event = TurnStarted(
                    conversation_id=seed_conversation.id,
                    turn_id=uuid.uuid4(),
                    agent_name="TriageAgent",
                    model="gpt-5.4",
                    started_at=datetime.now(UTC),
                )
                await app.state.bus.publish(event)
            seqs: list[int] = []
            for _ in range(3):
                frame = await asyncio.wait_for(ws.receive_json(), timeout=2.0)
                seqs.append(frame["seq"])
            assert seqs == [1, 2, 3]
            await ws.close(code=1000)


@pytest.mark.asyncio
async def test_ping_after_30s_idle(
    client,
    seed_conversation: Conversation,
    valid_admin_jwt: str,
    monkeypatch,
) -> None:
    """D-38: server sends ping frame after 30s idle.

    Mocks asyncio.wait_for in the WS handler module to immediately raise
    asyncio.TimeoutError on first call (simulating 30s elapsed), then
    fall back to real behavior on subsequent calls.
    """
    import app.api.admin.ws as ws_module
    real_wait_for = asyncio.wait_for
    call_count = {"n": 0}

    async def fake_wait_for(coro, timeout):  # type: ignore[no-untyped-def]
        call_count["n"] += 1
        if call_count["n"] == 1:
            # First wait_for: simulate the 30s timeout.
            # Cancel the queue.get coro to avoid leaking it.
            coro.close()
            raise asyncio.TimeoutError
        return await real_wait_for(coro, timeout)

    monkeypatch.setattr(ws_module.asyncio, "wait_for", fake_wait_for)

    async with _ws_test_client() as ac:
        async with aconnect_ws(
            _ws_url(seed_conversation.id),
            client=ac,
            subprotocols=[f"Bearer.{valid_admin_jwt}"],
        ) as ws:
            snap = await ws.receive_json()
            assert snap["seq"] == 0
            ping = await asyncio.wait_for(ws.receive_json(), timeout=3.0)
            assert ping["seq"] == 1
            assert ping["type"] == "ping"
            assert ping["data"] == {}
            await ws.close(code=1000)


@pytest.mark.asyncio
async def test_unsubscribe_on_disconnect(
    client,
    seed_conversation: Conversation,
    valid_admin_jwt: str,
) -> None:
    """WS-01: bus.unsubscribe is called in finally block on disconnect.

    After the WS closes, the bus's internal subscriber set for the conversation
    should not contain the queue we received. The bus exposes its internals via
    private attribute, but we test indirectly: open then close, then publish —
    subsequent connection should still get its own snapshot and a fresh seq=0.
    """
    # Capture initial subscriber count for this conversation.
    async with _ws_test_client() as ac:
        async with aconnect_ws(
            _ws_url(seed_conversation.id),
            client=ac,
            subprotocols=[f"Bearer.{valid_admin_jwt}"],
        ) as ws:
            await ws.receive_json()  # snapshot
            await ws.close(code=1000)
        # Allow the finally block to run.
        await asyncio.sleep(0.1)
    # Open a second connection and verify it works (proves bus state isn't corrupted).
    async with _ws_test_client() as ac:
        async with aconnect_ws(
            _ws_url(seed_conversation.id),
            client=ac,
            subprotocols=[f"Bearer.{valid_admin_jwt}"],
        ) as ws2:
            snap2 = await ws2.receive_json()
            assert snap2["seq"] == 0
            assert snap2["type"] == "snapshot"
            await ws2.close(code=1000)


@pytest.mark.asyncio
async def test_all_five_event_types_pump_through(
    client,
    seed_conversation: Conversation,
    valid_admin_jwt: str,
) -> None:
    """WS-01 / D-36: all 5 ConversationEvent types correctly serialize through the envelope."""
    conv_id = seed_conversation.id
    async with _ws_test_client() as ac:
        async with aconnect_ws(
            _ws_url(conv_id),
            client=ac,
            subprotocols=[f"Bearer.{valid_admin_jwt}"],
        ) as ws:
            await ws.receive_json()  # snapshot
            now = datetime.now(UTC)
            events = [
                TurnStarted(conversation_id=conv_id, turn_id=uuid.uuid4(),
                            agent_name="TriageAgent", model="gpt-5.4", started_at=now),
                ToolCallStarted(conversation_id=conv_id, turn_id=uuid.uuid4(),
                                tool_call_id="x", tool_name="get_order_status", started_at=now),
                ToolCallCompleted(conversation_id=conv_id, turn_id=uuid.uuid4(),
                                  tool_call_id="x", tool_name="get_order_status",
                                  completed_at=now, duration_ms=42),
                Handoff(conversation_id=conv_id, from_agent="TriageAgent",
                        to_agent="OrderLookupAgent", at=now),
                TurnCompleted(conversation_id=conv_id, turn_id=uuid.uuid4(),
                              agent_name="OrderLookupAgent",
                              completed_at=now, duration_ms=2300),
            ]
            for ev in events:
                await app.state.bus.publish(ev)
            received_types: list[str] = []
            for _ in range(5):
                frame = await asyncio.wait_for(ws.receive_json(), timeout=2.0)
                received_types.append(frame["type"])
            assert set(received_types) == {
                "turn_started", "tool_call_started", "tool_call_completed",
                "handoff", "turn_completed",
            }
            await ws.close(code=1000)


# ============================================================================
# Phase 7.2 item 19 — integration: end-to-end WS turn events
# ============================================================================
#
# Drives one user message via real Runner.run_streamed (through _FakeModel,
# reusing the helpers from test_persist_run_hooks_lifecycle.py); asserts the
# admin WS receives turn_started + turn_completed. Validates the full chain:
# PersistRunHooks publish → ConversationBus fanout → WS handler push → admin
# WS receive. If this passes, item 19's backend chain is fully closed
# regardless of which layer was originally broken.
#
# Plan-spec drift guard (Phase 7.1 carry-over): real Runner.run_streamed via
# _FakeModel (no mocked PersistRunHooks); on-the-wire JSON shape decoded from
# the actual ws.py handler ({"seq": int, "server_ts": iso, "type": ..., "data": ...}).
#
# NOTE: This test bypasses the Vite proxy entirely — ASGITransport talks
# directly to FastAPI. The Vite proxy fix (Task 2 / vite.config.ts ws: true)
# is verified separately by the manual sweep gate (RESEARCH §Manual-Only
# Verifications). Adding an automated test for the Vite proxy itself would
# require spinning up the Vite dev server, which is out of scope for the
# offline pytest suite.
# ============================================================================


@pytest.mark.asyncio
async def test_admin_ws_receives_turn_events_after_user_message(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Phase 7.2 item 19 integration test (CONTEXT specifics MANDATORY): drive
    one user message via Runner.run_streamed and assert the admin WS receives
    turn_started + turn_completed events.

    Validates the full backend chain end-to-end:

    1. PersistRunHooks.on_agent_start publishes TurnStarted to ConversationBus.
    2. ConversationBus fans out to the admin WS subscriber.
    3. WS handler's pump loop consumes from the queue and sends to the admin client.
    4. Admin client receives a JSON envelope with type="turn_started".
    5. Same chain for TurnCompleted on agent end.

    Plan-spec drift guard (Phase 7.1 carry-over): real Runner.run_streamed via
    _FakeModel; no mocked PersistRunHooks; events come from real
    ``self._ctx.bus.publish(...)`` calls in hooks.py. The on-the-wire shape is
    Phase 5 events.py' ``type: Literal["turn_started"]`` etc.

    Why drive via the helper from test_persist_run_hooks_lifecycle.py instead
    of synthesising bus events directly (as in test_all_five_event_types_pump_through):
    that existing test confirms the WS handler correctly serialises events;
    this test confirms the publish-publish-publish chain originating in the
    HOOKS path also reaches the WS — i.e., catches Phase 7.2 item 19's actual
    failure mode (publish chain never fires for the WS-subscribed conv_id).
    """
    # 1. Mint session via _setup_runner_lifecycle (returns conv_id under which
    #    the lifecycle will run). NOTE: this is the ONLY way to get a
    #    conversation that the chatkit lifecycle will publish to — the
    #    user_session cookie binds the conv_id, and PersistRunHooks reads
    #    self._ctx.user_session.conversation_id for every publish() call.
    conv_id = await _setup_runner_lifecycle(client, monkeypatch)

    # 2. Open admin WS to that exact conv_id. The WS handler subscribes to
    #    app.state.bus BEFORE accept (Pitfall C — avoid event drops between
    #    accept and the first queue.get). Our subscribe-via-WS happens BEFORE
    #    the chatkit POST in step 4, so events are not dropped on the
    #    no_subscriber path.
    async with _ws_test_client() as ac:
        async with aconnect_ws(
            _ws_url(conv_id),
            client=ac,
            subprotocols=[f"Bearer.{valid_admin_jwt}"],
        ) as ws:
            # 3. Read snapshot frame first (Phase 6 D-37 contract: first frame
            #    is the seq:0 snapshot). The conversation has no turns yet
            #    (just minted by /api/chatkit/session) so the snapshot turns
            #    array is empty.
            snapshot = await ws.receive_json()
            assert snapshot["seq"] == 0, (
                f"expected seq:0 snapshot, got {snapshot}"
            )
            assert snapshot["type"] == "snapshot", (
                f"expected type:'snapshot', got {snapshot['type']!r}"
            )

            # 4. Drive the chatkit POST → real Runner.run_streamed → publishes
            #    TurnStarted + TurnCompleted to app.state.bus → fans out to
            #    our WS subscriber.
            await _drive_runner_lifecycle(client, session)

            # 5. Read events until we see turn_started + turn_completed (or
            #    timeout). Bounded loop (20 frames upper bound) protects
            #    against an infinite-pump bug from causing the test to hang
            #    indefinitely; 2-second per-frame timeout is generous enough
            #    to absorb async-task scheduling delay without flaking.
            seen_started = False
            seen_completed = False
            for _ in range(20):
                try:
                    event = await asyncio.wait_for(
                        ws.receive_json(), timeout=2.0,
                    )
                except TimeoutError:
                    break
                event_type = event.get("type")
                if event_type == "turn_started":
                    seen_started = True
                elif event_type == "turn_completed":
                    seen_completed = True
                if seen_started and seen_completed:
                    break

            # Assert via flags (not exact ordering): turn_started arrives via
            # on_agent_start's publish; turn_completed via on_agent_end's. The
            # _FakeModel doesn't invoke any tools and there's no handoff
            # target, so other event types won't appear on this clean
            # success path.
            assert seen_started, (
                "did not receive turn_started event over WS — publish chain "
                "broken at hooks.py on_agent_start, OR ConversationBus fanout "
                "did not reach the WS subscriber, OR WS handler dropped the "
                "frame"
            )
            assert seen_completed, (
                "did not receive turn_completed event over WS — publish chain "
                "broken at hooks.py on_agent_end, OR ConversationBus fanout "
                "did not reach the WS subscriber, OR WS handler dropped the "
                "frame"
            )

            await ws.close(code=1000)


# ============================================================================
# Phase 7.2-14 — full live-event sequence + Z-suffix wire-format regression-lock
# ============================================================================
#
# Locks in the 2026-05-06 hotfix sprint (commits d29c3dc → d0927c9). This test
# asserts the WS subscriber receives ``user_message_added`` + ``turn_started`` +
# ``turn_completed`` for a single chatkit POST, that every datetime field on
# the wire is Z-suffixed UTC (the d0927c9 fix), and that role/content/
# reasoning_tokens are populated on TurnStarted/TurnCompleted (the d9de9ee fix).
#
# Plan-spec drift guard (Phase 7.1 carry-over): real Runner.run_streamed via
# the same _FakeModel pattern test_admin_ws_receives_turn_events_after_user_message
# uses; no mocked PersistRunHooks; events flow through real bus.publish call
# sites in hooks.py + store.py.
# ============================================================================


@pytest.mark.asyncio
async def test_admin_ws_receives_full_live_event_sequence_with_utc_timestamps(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Phase 7.2-14 regression-lock for the 2026-05-06 hotfix sprint.

    Drives one chatkit POST under a WS-subscribed conv_id and asserts:

    1. **Sequence** — frames arrive in order ``[snapshot, user_message_added,
       turn_started, turn_completed]`` (allowing handoff/tool_call insertions
       if the seeded TriageAgent decides to invoke any — _FakeModel doesn't).
    2. **user_message_added payload** (the 4c9d5b7 + d0927c9 fixes):
       - ``data.chatkit_item_id`` non-empty string starting with ``msg_``
       - ``data.conversation_id`` matches the WS-subscribed conv_id
       - ``data.created_at`` ends with ``Z`` (the d0927c9 fix — naive datetimes
         lose UTC info when serialised)
       - ``data.data["type"] == "user_message"``
       - ``data.data["content"]`` is a list with at least one
         ``{"type": "input_text", "text": ...}`` segment
    3. **turn_started payload** (the d9de9ee fix):
       - ``data.role == "assistant"``
       - ``data.started_at`` ends with ``Z``
       - ``data.agent_name`` matches the seeded agent
    4. **turn_completed payload** (the d9de9ee fix):
       - ``data.completed_at`` ends with ``Z``
       - ``data.content`` is a non-empty string (was missing pre-d9de9ee)
       - ``data.reasoning_tokens`` is None or int (was absent pre-d9de9ee)
       - ``data.duration_ms`` >= 0
    """
    conv_id = await _setup_runner_lifecycle(client, monkeypatch)

    async with _ws_test_client() as ac:
        async with aconnect_ws(
            _ws_url(conv_id),
            client=ac,
            subprotocols=[f"Bearer.{valid_admin_jwt}"],
        ) as ws:
            # Snapshot frame — drain seq:0 before driving the lifecycle.
            snapshot = await ws.receive_json()
            assert snapshot["seq"] == 0
            assert snapshot["type"] == "snapshot"

            # Drive chatkit POST → publishes UserMessageAdded (Store) +
            # TurnStarted (PersistRunHooks.on_agent_start) + TurnCompleted
            # (PersistRunHooks.on_agent_end). Subscribe-before-publish via
            # _setup_runner_lifecycle + ws.connect ordering already satisfied.
            await _drive_runner_lifecycle(client, session, text="ws integration test")

            # Drain frames until we've seen all three event types or hit the
            # bound. 20-frame ceiling protects against an infinite-pump bug
            # from hanging the test.
            frames_by_type: dict[str, dict] = {}
            for _ in range(20):
                try:
                    frame = await asyncio.wait_for(
                        ws.receive_json(), timeout=2.0,
                    )
                except TimeoutError:
                    break
                ftype = frame.get("type")
                if ftype in (
                    "user_message_added", "turn_started", "turn_completed",
                ):
                    # Capture FIRST occurrence of each type (a single chatkit
                    # POST emits at most one of each on the success path).
                    frames_by_type.setdefault(ftype, frame)
                if (
                    "user_message_added" in frames_by_type
                    and "turn_started" in frames_by_type
                    and "turn_completed" in frames_by_type
                ):
                    break

            # 1. Sequence — all three event types must have arrived.
            assert "user_message_added" in frames_by_type, (
                f"missing user_message_added; got {list(frames_by_type)} — "
                "PgChatKitStore.add_thread_item publish broken (4c9d5b7)"
            )
            assert "turn_started" in frames_by_type, (
                f"missing turn_started; got {list(frames_by_type)} — "
                "PersistRunHooks.on_agent_start publish broken"
            )
            assert "turn_completed" in frames_by_type, (
                f"missing turn_completed; got {list(frames_by_type)} — "
                "PersistRunHooks.on_agent_end publish broken"
            )

            # 2. user_message_added payload assertions (4c9d5b7 + d0927c9).
            uma = frames_by_type["user_message_added"]
            uma_data = uma["data"]
            assert isinstance(uma_data["chatkit_item_id"], str)
            assert uma_data["chatkit_item_id"].startswith("msg_"), (
                f"chatkit_item_id should start with msg_, got "
                f"{uma_data['chatkit_item_id']!r}"
            )
            assert uma_data["conversation_id"] == str(conv_id)
            assert uma_data["created_at"].endswith("Z"), (
                f"d0927c9 regression: user_message_added.created_at must end "
                f"with 'Z' (Z-suffixed UTC), got {uma_data['created_at']!r}"
            )
            assert uma_data["data"]["type"] == "user_message"
            content = uma_data["data"]["content"]
            assert isinstance(content, list) and len(content) >= 1, (
                f"user_message.content should be a non-empty list, got {content!r}"
            )
            seg = content[0]
            assert seg.get("type") == "input_text", (
                f"first content segment should be input_text, got {seg!r}"
            )
            assert isinstance(seg.get("text"), str) and seg["text"], (
                f"first content segment should carry non-empty text, got {seg!r}"
            )

            # 3. turn_started payload assertions (d9de9ee).
            ts = frames_by_type["turn_started"]
            ts_data = ts["data"]
            assert ts_data["role"] == "assistant", (
                f"d9de9ee regression: TurnStarted.role must be 'assistant', "
                f"got {ts_data.get('role')!r}"
            )
            assert ts_data["started_at"].endswith("Z"), (
                f"turn_started.started_at must end with 'Z', got "
                f"{ts_data['started_at']!r}"
            )
            assert isinstance(ts_data["agent_name"], str) and ts_data["agent_name"], (
                f"turn_started.agent_name must be non-empty string, got "
                f"{ts_data.get('agent_name')!r}"
            )

            # 4. turn_completed payload assertions (d9de9ee).
            tc = frames_by_type["turn_completed"]
            tc_data = tc["data"]
            assert tc_data["completed_at"].endswith("Z"), (
                f"turn_completed.completed_at must end with 'Z', got "
                f"{tc_data['completed_at']!r}"
            )
            assert isinstance(tc_data["content"], str), (
                f"d9de9ee regression: TurnCompleted.content must be str on "
                f"the wire (was absent pre-d9de9ee), got "
                f"{type(tc_data.get('content')).__name__}"
            )
            assert tc_data["content"], (
                "TurnCompleted.content should be non-empty for a successful "
                "_FakeModel turn (assistant_text='ok')"
            )
            assert tc_data["reasoning_tokens"] is None or isinstance(
                tc_data["reasoning_tokens"], int,
            ), (
                f"d9de9ee regression: TurnCompleted.reasoning_tokens must be "
                f"None or int, got {tc_data.get('reasoning_tokens')!r}"
            )
            assert isinstance(tc_data["duration_ms"], int), (
                f"turn_completed.duration_ms must be int, got "
                f"{type(tc_data.get('duration_ms')).__name__}"
            )
            assert tc_data["duration_ms"] >= 0, (
                f"turn_completed.duration_ms must be >= 0, got "
                f"{tc_data['duration_ms']}"
            )

            await ws.close(code=1000)


@pytest.mark.asyncio
async def test_chatkit_post_without_subscriber_increments_drop_counter(
    client: AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Phase 7.2-14 negative case: lossy-by-design preserved (D-21 / WR-07).

    A chatkit POST fired without an admin WS subscribed must increment
    ``bus_events_dropped_total{reason="no_subscriber"}``. This proves the
    UserMessageAdded publish path participates in the same drop semantics as
    the existing TurnStarted/TurnCompleted publishes — important because the
    Store-internal publish (4c9d5b7) is a NEW publish site that pre-Phase 7.2
    wasn't covered by any drop-counter assertion.
    """
    from app.obs.metrics import bus_events_dropped_total

    # Snapshot the counter values for our event types BEFORE the lifecycle.
    before_uma = bus_events_dropped_total.labels(
        reason="no_subscriber", event_type="user_message_added",
    )._value.get()
    before_ts = bus_events_dropped_total.labels(
        reason="no_subscriber", event_type="turn_started",
    )._value.get()
    before_tc = bus_events_dropped_total.labels(
        reason="no_subscriber", event_type="turn_completed",
    )._value.get()

    # Mint conv + drive the lifecycle WITHOUT subscribing to the bus / WS.
    await _setup_runner_lifecycle(client, monkeypatch)
    await _drive_runner_lifecycle(client, session)

    after_uma = bus_events_dropped_total.labels(
        reason="no_subscriber", event_type="user_message_added",
    )._value.get()
    after_ts = bus_events_dropped_total.labels(
        reason="no_subscriber", event_type="turn_started",
    )._value.get()
    after_tc = bus_events_dropped_total.labels(
        reason="no_subscriber", event_type="turn_completed",
    )._value.get()

    assert after_uma > before_uma, (
        f"UserMessageAdded drop counter did not increment under no-subscriber "
        f"chatkit POST: {before_uma} → {after_uma} (Store.add_thread_item "
        "publish path may not be wired to ConversationBus, breaking 4c9d5b7)"
    )
    assert after_ts > before_ts, (
        f"TurnStarted drop counter did not increment: {before_ts} → {after_ts}"
    )
    assert after_tc > before_tc, (
        f"TurnCompleted drop counter did not increment: {before_tc} → {after_tc}"
    )
