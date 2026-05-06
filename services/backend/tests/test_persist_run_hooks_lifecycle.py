"""Phase 7.1 Gap 5 — full Runner.run_streamed lifecycle integration test.

Drives a REAL ``Runner.run_streamed`` against a stub Agent with a fake Model
so PersistRunHooks lifecycle methods (``on_agent_start`` / ``on_llm_end`` /
``on_agent_end`` / ``close_open_turn_with_error``) actually fire end-to-end.

Asserts the hook chain completes without raising ``ValueError`` — would have
caught the cross-Context Token bug at the Phase 5 source had this test
existed in plans 05-05 / 05-08. The Phase 5 unit tests in
``test_persist_run_hooks.py`` drive the hook methods synchronously inside a
single asyncio Context, masking the cross-Context defect that the Agents
SDK's ``final_output_hooks`` ``asyncio.gather(...)`` reveals at runtime.

Test rig (CONTEXT.md D-5 — Claude's discretion):

The original ``real_runner_with_fake_llm`` fixture + ``_FakeModel`` class
live in ``tests/test_chatkit_endpoint_smoke.py``. Per plan 07.1-04 Task 2,
we COPY the helpers inline rather than promoting them to ``conftest.py``:

- Smaller blast radius (no churn to test_chatkit_endpoint_smoke.py's
  established suite-shape regression coverage).
- Locality (each test file's helpers self-contained — the existing
  test_persist_run_hooks.py also keeps its own SimpleNamespace shim
  rather than sharing).

The success-path test would have FAILED with the pre-fix Token-based code
(cross-Context ValueError surfaced as a stream error / Turn left open).
Post-fix, on_agent_end's ``turn_id_var.set(None)`` works in any Context.
"""
from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from agents.models.interface import Model as _SDKModel
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.persistence.models.turn import Turn
from app.pubsub.bus import ConversationBus  # noqa: F401 — Phase 7.2 item 19 layer C grep gate (test references app.state.bus instance)

# ---------------------------------------------------------------------------
# Helpers — copied from tests/test_chatkit_endpoint_smoke.py (CONTEXT.md D-5
# allows either inline copy or conftest extraction; we pick inline copy for
# the smaller blast radius rationale documented in the module docstring).
# ---------------------------------------------------------------------------


def _build_threads_create_payload(text_value: str) -> bytes:
    """Build a ``threads.create`` ChatKit-protocol envelope.

    Mirrors the payload shape used by
    ``test_chatkit_endpoint_smoke.test_post_chatkit_persists_thread_and_item_exactly_once``.
    The shape is locked by chatkit-python's request parser — any deviation
    would short-circuit the Runner.run_streamed call we want to exercise.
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


class _FakeModel(_SDKModel):
    """Minimal ``agents.models.interface.Model`` impl that drives a clean
    success-path lifecycle: ResponseOutputItemDone followed by
    ResponseCompleted with usage.

    Copied from tests/test_chatkit_endpoint_smoke.py per CONTEXT.md D-5.
    """

    def __init__(self, *, assistant_text: str = "ok") -> None:
        self._assistant_text = assistant_text

    async def get_response(  # type: ignore[no-untyped-def]
        self, *args: Any, **kwargs: Any,
    ) -> Any:
        # Not used by Runner.run_streamed (which calls stream_response).
        raise NotImplementedError(
            "Phase 7.1 lifecycle fake only supports stream_response",
        )

    async def stream_response(  # type: ignore[no-untyped-def]
        self, *args: Any, **kwargs: Any,
    ) -> AsyncIterator[Any]:
        from openai.types.responses import (
            Response,
            ResponseCompletedEvent,
            ResponseOutputItemDoneEvent,
            ResponseOutputMessage,
            ResponseOutputText,
            ResponseUsage,
        )
        from openai.types.responses.response_usage import (
            InputTokensDetails,
            OutputTokensDetails,
        )

        msg = ResponseOutputMessage(
            id="msg_07_1_04_assistant_1",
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
        yield ResponseOutputItemDoneEvent(
            type="response.output_item.done",
            output_index=0,
            sequence_number=1,
            item=msg,
        )
        usage = ResponseUsage(
            input_tokens=5,
            output_tokens=1,
            total_tokens=6,
            input_tokens_details=InputTokensDetails(cached_tokens=0),
            output_tokens_details=OutputTokensDetails(reasoning_tokens=0),
        )
        response = Response(
            id="resp_07_1_04_1",
            object="response",
            created_at=1700000000.0,
            status="completed",
            model="gpt-5.4",
            output=[msg],
            usage=usage,
            parallel_tool_calls=False,
            tool_choice="auto",
            tools=[],
            error=None,
            incomplete_details=None,
            instructions=None,
            metadata=None,
            temperature=0.0,
            top_p=1.0,
        )
        yield ResponseCompletedEvent(
            type="response.completed",
            sequence_number=2,
            response=response,
        )


class _RaisingModel(_SDKModel):
    """``Model`` impl that raises mid-stream to exercise the D-10 error path.

    Yields one ResponseOutputItemDone (so the assistant item is partly
    streamed; ``on_agent_start`` already fired and opened a Turn row) and
    then raises ``RuntimeError`` BEFORE emitting ResponseCompleted. This
    triggers ``respond()``'s ``except BaseException`` block, which calls
    ``hooks.close_open_turn_with_error(exc)`` — the second Token-reset site
    that Plan 07.1-04 Task 1 fixed.

    Inherits from ``_SDKModel`` (abc.ABC) per the plan-checker note (W-2/W-3):
    a duck-typed class without inheritance would fail Agent's ``isinstance``
    check at construction time. Both abstract methods are stubbed.
    """

    async def get_response(  # type: ignore[no-untyped-def]
        self, *args: Any, **kwargs: Any,
    ) -> Any:
        raise NotImplementedError(
            "Phase 7.1 raising fake only supports stream_response",
        )

    async def stream_response(  # type: ignore[no-untyped-def]
        self, *args: Any, **kwargs: Any,
    ) -> AsyncIterator[Any]:
        from openai.types.responses import (
            ResponseOutputItemDoneEvent,
            ResponseOutputMessage,
            ResponseOutputText,
        )

        msg = ResponseOutputMessage(
            id="msg_07_1_04_partial",
            type="message",
            status="completed",
            role="assistant",
            content=[
                ResponseOutputText(
                    type="output_text",
                    text="partial",
                    annotations=[],
                ),
            ],
        )
        yield ResponseOutputItemDoneEvent(
            type="response.output_item.done",
            output_index=0,
            sequence_number=1,
            item=msg,
        )
        # This is the synthetic mid-stream failure that exercises
        # close_open_turn_with_error (D-10) + the second turn_id_var.set(None)
        # site fixed in Plan 07.1-04 Task 1.
        raise RuntimeError("synthetic stream failure (Phase 7.1 Gap 5 error path)")


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_runner_lifecycle_no_value_error_on_success(
    client: AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Phase 7.1 Gap 5 (SC-3): full Runner.run_streamed lifecycle through
    PersistRunHooks emits no ValueError on the success path.

    Asserts:
    1. The HTTP response is 200 (no exception bubbled up to FastAPI).
    2. The Turn row was closed cleanly: ``completed_at IS NOT NULL`` and
       ``error IS NULL`` (success-path semantics — the on_agent_end path
       took us through ``turn_id_var.set(None)`` without raising).

    Pre-fix (Plan 07.1-04 Task 1 NOT applied), this test would have:
    - Either: surfaced a ValueError from the streaming generator that
      FastAPI returned as a 5xx, OR
    - Continued the SSE stream but left the Turn row open (completed_at
      NULL) because on_agent_end aborted before the UPDATE Turn.

    Post-fix, on_agent_end uses ``turn_id_var.set(None)`` which works in
    any Context — the lifecycle completes deterministically.
    """
    from agents import Agent
    from chatkit.agents import AgentContext as _SDKAgentContext

    from app.chatkit.context import AgentKitContext as _AgentKitContext

    fake_model = _FakeModel()

    async def _fake_build_triage(
        self: Any,
    ) -> Agent[_SDKAgentContext[_AgentKitContext]]:
        return Agent[_SDKAgentContext[_AgentKitContext]](
            name="Phase71Gap5Stub",
            model=fake_model,
            instructions="(test stub)",
            tools=[],
        )

    monkeypatch.setattr(
        "app.agents.factory.AgentFactory.build_triage",
        _fake_build_triage,
    )

    # 1. Mint session cookie (cookie auto-forwarded by httpx jar).
    sess_resp = await client.post(
        "/api/chatkit/session", json={"user_name": "Alice"},
    )
    assert sess_resp.status_code == 200

    # 2. Send ChatKit-protocol message — the threads.create envelope drives
    #    the full Runner.run_streamed lifecycle inside respond().
    payload = _build_threads_create_payload("hi")
    headers = {"content-type": "application/json"}
    resp = await client.post("/api/chatkit", content=payload, headers=headers)

    assert resp.status_code == 200, (
        f"ChatKit post failed: {resp.status_code} {resp.text[:200]}"
    )

    # 3. Drain SSE body so server-side writes complete before we query.
    async for _ in resp.aiter_bytes():
        pass

    # 4. IN-05 session-isolation bridge — see test_chatkit_endpoint_smoke.py
    #    for the full rationale. Required so the test session sees the
    #    request-side commits.
    await session.commit()

    # 5. Turn row must be closed cleanly: completed_at set, error NULL.
    #    Pre-fix, either the row would be missing OR completed_at would
    #    be NULL (lifecycle aborted before UPDATE Turn fired).
    rows = (await session.execute(select(Turn))).scalars().all()
    assert len(rows) >= 1, (
        "expected at least one Turn row from the lifecycle "
        "(pre-fix Gap 5 regression: hook aborted before opening Turn)"
    )
    latest = max(rows, key=lambda r: r.started_at)
    assert latest.completed_at is not None, (
        "Turn was not closed — on_agent_end did not fire cleanly "
        "(likely Phase 7.1 Gap 5 regression: cross-Context Token reset "
        "raised ValueError before the UPDATE Turn ran)"
    )
    assert latest.error is None, (
        "Turn closed with error tag on the success path — "
        "unexpected; on_agent_end leaves error NULL (Plan 05-05 RESEARCH "
        "Open Q#1 RECOMMENDATION A)"
    )


@pytest.mark.asyncio
async def test_runner_lifecycle_error_path_no_value_error(
    client: AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Phase 7.1 Gap 5 (SC-3, error path): close_open_turn_with_error
    clears turn_id_var without raising ValueError.

    Drives a Runner whose ``stream_response`` raises mid-stream after
    yielding one ResponseOutputItemDone. The ``respond()`` ``finally``
    block in app/chatkit/server.py calls
    ``hooks.close_open_turn_with_error(exc)``, which exercises the SECOND
    Token-reset site fixed by Plan 07.1-04 Task 1.

    Asserts:
    1. The Turn row is closed (completed_at IS NOT NULL).
    2. The Turn row has an error tag (error column is non-NULL — the
       D-10 contract: type(exc).__name__ written via WR-09 truncation).

    Pre-fix, ``close_open_turn_with_error`` would have raised ValueError
    when trying to ``Token.reset()`` cross-Context, which the WR-08 outer
    try/except in respond() would have caught and logged — but the Turn
    row would be left without its error tag (error column NULL even
    though the run failed). Post-fix, both close paths complete
    deterministically.
    """
    from agents import Agent
    from chatkit.agents import AgentContext as _SDKAgentContext

    from app.chatkit.context import AgentKitContext as _AgentKitContext

    raising_model = _RaisingModel()

    async def _fake_build_triage(
        self: Any,
    ) -> Agent[_SDKAgentContext[_AgentKitContext]]:
        return Agent[_SDKAgentContext[_AgentKitContext]](
            name="Phase71Gap5ErrorStub",
            model=raising_model,
            instructions="(test stub — raises mid-stream)",
            tools=[],
        )

    monkeypatch.setattr(
        "app.agents.factory.AgentFactory.build_triage",
        _fake_build_triage,
    )

    # 1. Mint session.
    sess_resp = await client.post(
        "/api/chatkit/session", json={"user_name": "Bob"},
    )
    assert sess_resp.status_code == 200

    # 2. Fire the chatkit POST. The Runner will raise mid-stream; respond()
    #    catches at except BaseException, calls close_open_turn_with_error,
    #    re-raises. ChatKit's stream wrapper surfaces this in the SSE body
    #    (status 200 + an error envelope, NOT a 5xx — chatkit-python's
    #    streaming contract).
    payload = _build_threads_create_payload("explode")
    headers = {"content-type": "application/json"}
    resp = await client.post("/api/chatkit", content=payload, headers=headers)

    # The ChatKit server returns 200 even on stream errors (chatkit-python's
    # convention: errors become SSE error events, not HTTP error codes).
    # What matters is that no ValueError surfaced from the hook chain
    # (which would have crashed the response or left the Turn unclosed).
    assert resp.status_code in (200, 500, 502), (
        f"unexpected status: {resp.status_code} body={resp.text[:200]}"
    )

    # 3. Drain SSE body so server-side writes complete.
    async for _ in resp.aiter_bytes():
        pass

    # 4. IN-05 session-isolation bridge.
    await session.commit()

    # 5. Verify the Turn row was closed AND has the error tag set —
    #    proves close_open_turn_with_error fired and reached the
    #    UPDATE Turn statement WITHOUT being aborted by a ValueError
    #    from turn_id_var.reset().
    rows = (await session.execute(select(Turn))).scalars().all()
    assert len(rows) >= 1, (
        "expected at least one Turn row from the error-path lifecycle "
        "(on_agent_start opens the Turn before the LLM call; should "
        "exist even if LLM raised mid-stream)"
    )
    latest = max(rows, key=lambda r: r.started_at)
    assert latest.completed_at is not None, (
        "error-path Turn not closed (close_open_turn_with_error did not "
        "fire OR was aborted by a ValueError from the second turn_id_var "
        "reset site — Phase 7.1 Gap 5 regression)"
    )
    assert latest.error is not None, (
        "error-path Turn missing error tag (close_open_turn_with_error "
        "semantics broken — D-10 + WR-09 contract: error column should "
        "carry type(exc).__name__ truncated to 64 chars)"
    )


# ============================================================================
# Phase 7.2 item 19 layer C — PersistRunHooks publishes to ConversationBus
# ============================================================================
#
# Layered diagnostic: subscribe to ConversationBus BEFORE driving a real
# Runner.run_streamed lifecycle, then assert TurnStarted + TurnCompleted are
# published. If THIS test passes but the FE still doesn't see updates, the bug
# is in WS handler / Vite proxy / FE — NOT in publish.
#
# Plan-spec drift guard (Phase 7.1 carry-over): real Runner.run_streamed via
# _FakeModel; no mocked PersistRunHooks; events flow through the actual
# bus.publish() call sites in hooks.py (lines 223 / 270 / 325 / 386 / 449 / 535).
# ============================================================================


async def _setup_runner_lifecycle(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    *,
    user_name: str = "Alice",
) -> uuid.UUID:
    """Phase 7.2 item 19 setup: monkeypatch _FakeModel + mint a session cookie.

    Returns the conversation_id minted by POST /api/chatkit/session so the
    caller can subscribe to bus / open WS to that exact id BEFORE the
    chatkit POST drives the lifecycle.

    Splitting setup from the chatkit POST is what makes the layered
    diagnostic test possible: the bus subscriber must exist BEFORE the
    publish() calls fire (per bus.py drop-on-no-subscriber WR-07 semantics
    — events to a never-subscribed conv_id increment
    ``bus_events_dropped_total{reason="no_subscriber"}`` and vanish).
    """
    from agents import Agent
    from chatkit.agents import AgentContext as _SDKAgentContext

    from app.chatkit.context import AgentKitContext as _AgentKitContext

    fake_model = _FakeModel()

    async def _fake_build_triage(
        self: Any,
    ) -> Agent[_SDKAgentContext[_AgentKitContext]]:
        return Agent[_SDKAgentContext[_AgentKitContext]](
            name="Phase72Item19Stub",
            model=fake_model,
            instructions="(test stub)",
            tools=[],
        )

    monkeypatch.setattr(
        "app.agents.factory.AgentFactory.build_triage",
        _fake_build_triage,
    )

    # Mint session cookie. The cookie is auto-stored on the client jar and
    # forwarded with the subsequent /api/chatkit POST; the response carries
    # the conversation_id so the test (or _drive_runner_lifecycle's caller)
    # can subscribe to the bus for that exact id.
    sess_resp = await client.post(
        "/api/chatkit/session", json={"user_name": user_name},
    )
    assert sess_resp.status_code == 200, (
        f"session mint failed: {sess_resp.status_code} {sess_resp.text[:200]}"
    )
    body = sess_resp.json()
    return uuid.UUID(body["conversation_id"])


async def _drive_runner_lifecycle(
    client: AsyncClient,
    session: AsyncSession,
    *,
    text: str = "hi",
) -> None:
    """Phase 7.2 item 19 drive-phase: fire one /api/chatkit POST, drain SSE,
    commit the test session.

    Caller MUST have already invoked ``_setup_runner_lifecycle(client, ...)``
    on the same client (cookie auto-forwarded by the httpx jar) AND, if the
    test wants to observe the bus events, subscribed to the conversation_id
    that ``_setup_runner_lifecycle`` returned.

    Mirrors the success-path body of
    ``test_runner_lifecycle_no_value_error_on_success`` (Phase 7.1 plan 04
    SC-3) but factored out so multiple Phase 7.2 layered tests can reuse it
    without duplicating the SSE-drain + IN-05 commit dance.
    """
    payload = _build_threads_create_payload(text)
    headers = {"content-type": "application/json"}
    resp = await client.post("/api/chatkit", content=payload, headers=headers)
    assert resp.status_code == 200, (
        f"ChatKit post failed: {resp.status_code} {resp.text[:200]}"
    )
    # Drain SSE body so server-side writes complete before the caller queries.
    async for _ in resp.aiter_bytes():
        pass
    # IN-05 session-isolation bridge — see test_chatkit_endpoint_smoke.py for
    # the full rationale. Required so the test session sees the request-side
    # commits (Turn rows, ToolCall rows). Bus events are in-memory and do not
    # depend on this commit.
    await session.commit()


@pytest.mark.asyncio
async def test_persist_run_hooks_publishes_to_conversation_bus(
    client: AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Phase 7.2 item 19 layer C: PersistRunHooks publishes TurnStarted +
    TurnCompleted to ConversationBus during a real Runner.run_streamed lifecycle.

    Drives the same _FakeModel pattern from
    test_runner_lifecycle_no_value_error_on_success (Phase 7.1 SC-3);
    subscribes to the bus BEFORE firing the chatkit POST; reads events
    from the queue AFTER. If this test passes but the FE still doesn't see
    updates, the bug is in WS handler / Vite proxy / FE — NOT in publish.

    Plan-spec drift guard (Phase 7.1 carry-over): real Runner.run_streamed;
    no mocking of PersistRunHooks itself; events come from real
    ``self._ctx.bus.publish(...)`` calls at hooks.py lines 223 + 325 (and
    270 / 386 / 449 / 535 for the other 4 event types this test does not
    exercise — clean success path emits exactly 2 events per turn).

    Why subscribe BEFORE the chatkit POST: events published while no
    subscribers exist increment
    ``bus_events_dropped_total{reason="no_subscriber"}`` and are dropped
    (bus.py:62-69 / WR-07 lossy-by-design). The split-helper pattern
    ``_setup_runner_lifecycle`` -> subscribe -> ``_drive_runner_lifecycle``
    keeps the ordering correct.
    """
    # 1. Monkeypatch fake model + mint session → get the conv_id under which
    #    the lifecycle will run.
    conv_id = await _setup_runner_lifecycle(client, monkeypatch)

    # 2. Subscribe to the conv_id BEFORE driving the lifecycle. The client
    #    fixture binds ``app.state.bus`` to a fresh ConversationBus per test;
    #    the chatkit POST inside _drive_runner_lifecycle calls into respond()
    #    which builds AgentKitContext with bus=app.state.bus, so events flow
    #    to this exact bus instance.
    bus = app.state.bus
    queue = await bus.subscribe(conv_id)
    try:
        # 3. Fire the chatkit POST → drives PersistRunHooks publish chain.
        await _drive_runner_lifecycle(client, session)

        # 4. Drain queue with a short timeout. Events are published synchronously
        #    from on_agent_start / on_agent_end so they should already be queued
        #    by the time _drive_runner_lifecycle returns (it has already drained
        #    the SSE body).
        events: list[Any] = []
        try:
            while True:
                event = await asyncio.wait_for(queue.get(), timeout=0.5)
                events.append(event)
        except TimeoutError:
            pass

        # 5. Assert TurnStarted + TurnCompleted were published. Other event
        #    types (Handoff, ToolCallStarted, ToolCallCompleted) won't appear
        #    on this clean single-agent success path — the _FakeModel doesn't
        #    invoke any tools and there's no handoff target.
        event_types = [type(e).__name__ for e in events]
        assert "TurnStarted" in event_types, (
            f"missing TurnStarted; got {event_types} (publish layer broken — "
            "check bus.publish call at hooks.py on_agent_start)"
        )
        assert "TurnCompleted" in event_types, (
            f"missing TurnCompleted; got {event_types} (publish layer broken — "
            "check bus.publish call at hooks.py on_agent_end)"
        )
    finally:
        await bus.unsubscribe(conv_id, queue)
