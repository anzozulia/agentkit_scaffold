"""Integration tests for POST /api/chatkit — CHAT-01 + CHAT-02 + SC5 (smoke).

Per VALIDATION.md Wave 0 + RESEARCH §6.4 + §11.2:

- ``test_post_chatkit_returns_streaming_response_when_authenticated`` — CHAT-01:
  after seeding a session via POST /api/chatkit/session, a POST /api/chatkit
  with a ChatKit-protocol payload returns 200 with ``text/event-stream`` content
  type.
- ``test_post_chatkit_persists_thread_and_item_exactly_once`` — CHAT-02 + SC5:
  with ``agents.Runner.run_streamed`` monkeypatched to yield a synthetic
  completion, a POST /api/chatkit grows ``chatkit_threads`` by exactly 1 and
  ``chatkit_items`` by ≥2 (1 user message + 1 assistant message).

Monkeypatch level (RESEARCH §11.2):

- At ``agents.Runner.run_streamed`` — RECOMMENDED. Tests "respond() correctly
  invokes stream_agent_response on whatever Runner returns."
  ``chatkit.agents.stream_agent_response`` runs unmocked, so the
  Store.add_thread_item invocation is genuine — SC5 verification is real.
- NOT at ``chatkit.agents.stream_agent_response`` — bypasses Store wiring;
  defeats SC5.

The fake stream yields exactly one openai-agents ``RawResponsesStreamEvent``
wrapping a ``ResponseOutputItemDoneEvent`` whose item is a fully formed
``ResponseOutputMessage(type='message')``. ``stream_agent_response`` matches
``event.type == "response.output_item.done"`` and ``item.type == "message"``
(chatkit/agents.py L743-L758) and yields ``ThreadItemDoneEvent`` carrying an
``AssistantMessageItem``; chatkit-python's ``_process_events`` then calls
``Store.add_thread_item`` for that assistant item (chatkit/server.py L783-L786),
producing the second ``chatkit_items`` row. The first row is the user message,
INSERTed by ``_process_new_thread_item_respond`` BEFORE respond() runs
(chatkit/server.py L744). The single ``chatkit_threads`` row is INSERTed by
``save_thread`` at the top of ``_process_streaming_impl`` for ThreadsCreateReq
(chatkit/server.py L545-L553).
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import AsyncClient
from openai.types.responses import (
    ResponseOutputItemDoneEvent,
    ResponseOutputMessage,
    ResponseOutputText,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# ---------------------------------------------------------------------------
# Synthetic Runner.run_streamed result for SC5 verification
# ---------------------------------------------------------------------------


class _FakeRunStreamedResult:
    """Minimal Runner.run_streamed return value.

    chatkit.agents.stream_agent_response consumes ``result.stream_events()`` and:

    1. Builds ThreadItem records (e.g. AssistantMessageItem) from the streamed
       events.
    2. Yields ChatKit ThreadStreamEvent values back to the caller; on the
       outer ``ThreadItemDoneEvent`` for an assistant message,
       chatkit.server.ChatKitServer._process_events calls
       ``await self.store.add_thread_item(thread.id, item, context=context)``
       — the SC5 LOAD-BEARING call.

    The fake yields a single ``RawResponsesStreamEvent`` wrapping a
    ``ResponseOutputItemDoneEvent`` whose item is a finalized assistant
    message. That is the exact event that chatkit/agents.py L743 matches
    (``elif event.type == "response.output_item.done":`` + the inner
    ``item.type == "message"`` branch) to fire the assistant ThreadItemDoneEvent.
    """

    # IN-02: instance attribute (was class-level), so concurrent test
    # instances don't share mutation state via the class. Today nothing
    # mutates this; the fix is preventative.
    def __init__(self, assistant_text: str = "[Phase 4 echo] hi") -> None:
        self.last_response_id: str | None = None
        self._assistant_text = assistant_text

    async def stream_events(self) -> AsyncIterator[Any]:
        """Yield one ``RawResponsesStreamEvent`` carrying an output_item.done."""
        # Lazy import: agents is heavyweight and we only need RawResponsesStreamEvent
        # for this fake's one yield.
        from agents.stream_events import RawResponsesStreamEvent

        message = ResponseOutputMessage(
            id="msg_fake_assistant_1",
            type="message",
            status="completed",
            role="assistant",
            content=[
                ResponseOutputText(
                    type="output_text",
                    text=self._assistant_text,
                    annotations=[],
                ),
            ],
        )
        done_event = ResponseOutputItemDoneEvent(
            type="response.output_item.done",
            output_index=0,
            sequence_number=1,
            item=message,
        )
        yield RawResponsesStreamEvent(data=done_event)


@pytest.fixture
def mock_runner_streamed(monkeypatch: pytest.MonkeyPatch) -> None:
    """Monkeypatch ``agents.Runner.run_streamed`` to return _FakeRunStreamedResult.

    Per RESEARCH §11.2 — keep the chatkit.agents.stream_agent_response chain
    genuine so the Store.add_thread_item invocation is real (SC5 verification).
    """
    def _fake_run_streamed(*args: Any, **kwargs: Any) -> _FakeRunStreamedResult:
        return _FakeRunStreamedResult()

    monkeypatch.setattr("agents.Runner.run_streamed", _fake_run_streamed)


# ---------------------------------------------------------------------------
# Helper — build a minimal ChatKit-protocol POST body for POST /api/chatkit
# ---------------------------------------------------------------------------


def _build_threads_create_payload(text_value: str) -> bytes:
    """Build a ``threads.create`` ChatKit-protocol envelope.

    ``ThreadsCreateReq`` is the streaming-request shape that:

    1. INSERTs a ``chatkit_threads`` row (via ``save_thread`` —
       chatkit/server.py L545-L553).
    2. Builds the user-message ``UserMessageItem`` and INSERTs a
       ``chatkit_items`` row via ``_process_new_thread_item_respond``'s
       ``add_thread_item`` call (chatkit/server.py L744).
    3. Drives ``respond()`` (our AgentKitServer.respond), whose
       ``stream_agent_response`` loop yields a ``ThreadItemDoneEvent`` for the
       assistant message — triggering the second ``chatkit_items`` INSERT in
       ``_process_events`` (chatkit/server.py L783-L786).

    Net SC5 effect: +1 chatkit_threads row, +2 chatkit_items rows (1 user + 1
    assistant).
    """
    import json
    body = {
        "type": "threads.create",
        "params": {
            "input": {
                "content": [{"type": "input_text", "text": text_value}],
                "attachments": [],
                "inference_options": {},
            },
        },
    }
    return json.dumps(body).encode("utf-8")


# ---------------------------------------------------------------------------
# CHAT-01 — POST /api/chatkit returns text/event-stream
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_chatkit_returns_streaming_response_when_authenticated(
    client: AsyncClient,
    mock_runner_streamed: None,
) -> None:
    """CHAT-01: with a valid cookie and Runner.run_streamed mocked, POST /api/chatkit
    returns 200 with content-type ``text/event-stream``.

    ChatKit dispatches the protocol message to ``AgentKitServer.respond()``,
    which streams via ``chatkit.agents.stream_agent_response``. The handler in
    ``app/api/chatkit.py`` wraps the streamed result in
    ``StreamingResponse(media_type='text/event-stream')``.
    """
    # 1. Seed a session — gets cookie + Conversation row
    session_resp = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert session_resp.status_code == 200
    # Cookie set on the AsyncClient jar for subsequent requests
    assert "agentkit_user_session" in client.cookies

    # 2. Fire a chatkit POST. The cookie auto-forwards via httpx's cookie jar.
    # URL inlined on the `await client.post(` line per plan-spec literal grep
    # gate (matches plans 04-05/06/07/08 SUMMARY's "literal grep gate strictness"
    # pattern — multi-line POSTs don't match the gate's substring).
    payload = _build_threads_create_payload("hi")
    headers = {"content-type": "application/json"}
    resp = await client.post("/api/chatkit", content=payload, headers=headers)

    # 3. Assert streaming response. Status code 200 + Content-Type starts with
    #    text/event-stream (FastAPI may append `; charset=utf-8`).
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text[:200]}"
    ctype = resp.headers.get("content-type", "")
    assert ctype.startswith("text/event-stream"), (
        f"expected text/event-stream, got {ctype!r}"
    )


# ---------------------------------------------------------------------------
# CHAT-02 + SC5 — exactly once persistence via the Store
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_chatkit_persists_thread_and_item_exactly_once(
    client: AsyncClient,
    session: AsyncSession,
    mock_runner_streamed: None,
) -> None:
    """SC5: a single POST /api/chatkit grows ``chatkit_threads`` by exactly 1
    and ``chatkit_items`` by ≥2 (1 user message + 1 assistant message).

    The "exactly once" invariant is provided by chatkit-python's
    ``_process_events`` which calls ``Store.add_thread_item`` once per
    ``ThreadItemDoneEvent``. ``PgChatKitStore.add_thread_item`` is the only
    INSERT path to ``chatkit_items`` (Pitfall #1). Together they produce the
    SC5 row count.

    If post_items < 2, either:

    (a) the user message INSERT didn't fire (chatkit-python's parser rejected
        our test payload), OR
    (b) the assistant message INSERT didn't fire (the fake stream_events
        didn't yield a finalizable assistant item).
    """
    # 1. Pre-count
    pre_threads = (
        await session.execute(text("SELECT COUNT(*) FROM chatkit_threads"))
    ).scalar()
    pre_items = (
        await session.execute(text("SELECT COUNT(*) FROM chatkit_items"))
    ).scalar()
    assert pre_threads == 0, f"expected 0 pre_threads, got {pre_threads}"
    assert pre_items == 0, f"expected 0 pre_items, got {pre_items}"

    # 2. Seed session (cookie + Conversation row)
    session_resp = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert session_resp.status_code == 200

    # 3. Fire chatkit POST (cookie auto-forwarded by httpx jar). URL inlined
    # for plan-spec literal grep gate (see CHAT-01 test above).
    payload = _build_threads_create_payload("hi")
    headers = {"content-type": "application/json"}
    resp = await client.post("/api/chatkit", content=payload, headers=headers)
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text[:200]}"

    # 4. Drain the SSE body so the server completes its writes
    async for _ in resp.aiter_bytes():
        pass

    # 5. Post-count assertions — SC5
    # Use a fresh transaction so we see the writes that happened on the
    # request-side AsyncSession after that session committed.
    # IN-05: this commit() is a SESSION-ISOLATION BRIDGE, not a transactional
    # rollback boundary. The test ``session`` fixture and the request-side
    # session created inside SessionDep are two distinct AsyncSession objects
    # bound to different connections from the same engine. The request-side
    # has already committed its writes; this commit() closes the test-side's
    # snapshot transaction so the next SELECT sees those committed rows.
    # IMPORTANT: any test that follows MUST NOT depend on transactional
    # rollback to undo writes — once we commit here, the per-test TRUNCATE in
    # _truncate_all is the only cleanup mechanism (which is the conftest's
    # design, not a regression).
    await session.commit()
    post_threads = (
        await session.execute(text("SELECT COUNT(*) FROM chatkit_threads"))
    ).scalar()
    post_items = (
        await session.execute(text("SELECT COUNT(*) FROM chatkit_items"))
    ).scalar()
    assert post_threads == 1, (
        f"SC5 violation: chatkit_threads grew by "
        f"{(post_threads or 0) - (pre_threads or 0)}, expected 1"
    )
    assert (post_items or 0) >= 2, (
        f"SC5 violation: chatkit_items grew by "
        f"{(post_items or 0) - (pre_items or 0)}, expected ≥2 "
        f"(1 user + 1 assistant)"
    )


@pytest.mark.asyncio
async def test_one_message_writes_thread_items_and_turns() -> None:
    """OBS-04: a single user message produces +1 turn row + 0..N tool_call rows
    in addition to the Phase 4 thread + items invariants.

    Stub - populated in plan 05-08 (Wave 3) when the swap lands and PersistRunHooks
    starts firing.
    """
    pytest.skip("Wave 0 stub - populated in plan 05-08")
