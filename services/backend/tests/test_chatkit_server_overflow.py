"""Phase 7.4 integration tests for the reactive context_length_exceeded cap path
(Plan 03 output).

Covers:
- D-06: fail-loud Prometheus counter increments
- D-07: reactive catch via openai.BadRequestError + code filter
- D-08: verbatim CONTEXT_OVERFLOW_CAP_MESSAGE wording yielded as ThreadItemDoneEvent
- D-01 D-02: cap-aborted runs persist NO new run_items rows

Pattern: mirrors tests/test_persist_run_hooks_lifecycle.py:162-200 (_RaisingModel
integration test) with the raised exception swapped to
openai.BadRequestError(code="context_length_exceeded").
"""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import Mock

import openai
import pytest
from agents.models.interface import Model as _SDKModel
from httpx import AsyncClient
from prometheus_client import REGISTRY
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.chatkit.server import CONTEXT_OVERFLOW_CAP_MESSAGE
from app.persistence.models.run_item import RunItem
from app.persistence.models.turn import Turn


class _ContextOverflowModel(_SDKModel):
    """Model impl that immediately raises openai.BadRequestError(code='context_length_exceeded')
    — simulates the Responses API rejecting the request body before any output."""

    def __init__(self, code: str = "context_length_exceeded") -> None:
        self._code = code

    async def get_response(  # type: ignore[no-untyped-def]
        self, *args: Any, **kwargs: Any,
    ) -> Any:
        raise NotImplementedError("Phase 7.4 overflow fake only supports stream_response")

    async def stream_response(  # type: ignore[no-untyped-def]
        self, *args: Any, **kwargs: Any,
    ) -> AsyncIterator[Any]:
        # BLOCKER #3 fix: `if False: yield` makes this a generator without
        # actually yielding before the raise. The previous `yield  # unreachable`
        # pattern caused the FIRST __anext__() call to receive None instead of
        # raising — respond()'s async-for loop would crash on type-mismatch
        # BEFORE the BadRequestError propagated. The pattern below ensures the
        # raise fires on the FIRST __anext__() call, not the second.
        if False:
            yield  # pragma: no cover — generator-shape sentinel only
        # NOTE: openai.BadRequestError reads `code` from `body.get("code")`
        # directly (not `body["error"]["code"]`) — verified against
        # openai-python 1.x in services/backend/.venv. Plan 03's except arm
        # checks `if exc.code != "context_length_exceeded": raise` which
        # depends on this top-level `code` key in the body.
        raise openai.BadRequestError(
            message="This model's maximum context length is 200000 tokens.",
            response=Mock(),
            body={
                "code": self._code,
                "type": "invalid_request_error",
                "message": "This model's maximum context length is 200000 tokens.",
            },
        )


def _read_metric_sample(name: str, **labels: str) -> float:
    """Read the current value of a labelled Prometheus Counter."""
    value = REGISTRY.get_sample_value(name, labels)
    return float(value) if value is not None else 0.0


def _build_threads_create_payload(text_value: str) -> bytes:
    """Build a ``threads.create`` ChatKit-protocol envelope.

    Mirrors tests/test_chatkit_endpoint_smoke.py:_build_threads_create_payload —
    the canonical ChatKit POST shape that drives respond() through the full
    streaming pipeline.
    """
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


@pytest.fixture
def fake_overflow_runner(monkeypatch: pytest.MonkeyPatch) -> None:
    """Wire the _ContextOverflowModel into AgentFactory.build_triage."""
    from agents import Agent
    from chatkit.agents import AgentContext as _SDKAgentContext

    from app.chatkit.context import AgentKitContext as _AgentKitContext

    fake_model = _ContextOverflowModel()

    async def _fake_build_triage(self: Any) -> Agent[_SDKAgentContext[_AgentKitContext]]:
        return Agent[_SDKAgentContext[_AgentKitContext]](
            name="OverflowTriageStub",
            model=fake_model,
            instructions="(test stub for context_length_exceeded)",
            tools=[],
        )

    monkeypatch.setattr(
        "app.agents.factory.AgentFactory.build_triage",
        _fake_build_triage,
    )


@pytest.fixture
def fake_other_400_runner(monkeypatch: pytest.MonkeyPatch) -> None:
    """Wire a _ContextOverflowModel with a different code to verify re-raise."""
    from agents import Agent
    from chatkit.agents import AgentContext as _SDKAgentContext

    from app.chatkit.context import AgentKitContext as _AgentKitContext

    fake_model = _ContextOverflowModel(code="some_other_error")

    async def _fake_build_triage(self: Any) -> Agent[_SDKAgentContext[_AgentKitContext]]:
        return Agent[_SDKAgentContext[_AgentKitContext]](
            name="OtherErrorTriageStub",
            model=fake_model,
            instructions="(test stub for non-cap 400)",
            tools=[],
        )

    monkeypatch.setattr(
        "app.agents.factory.AgentFactory.build_triage",
        _fake_build_triage,
    )


@pytest.mark.asyncio
async def test_context_length_exceeded_yields_cap_message_and_drops_run_items(
    client: AsyncClient,
    session: AsyncSession,
    fake_overflow_runner: None,
) -> None:
    """The full D-06 / D-07 / D-08 + D-01/D-02 happy(-cap) path."""
    # Establish a user-session cookie via the session endpoint
    sess_resp = await client.post(
        "/api/chatkit/session",
        json={"user_name": "OverflowTester"},
    )
    assert sess_resp.status_code == 200, sess_resp.text

    # Snapshot metric BEFORE
    before = _read_metric_sample(
        "phase74_input_shape_violations_total",
        reason="context_length_exceeded",
    )

    # Drive a user message — respond() catches the cap, yields the message,
    # closes the Turn with the shim, increments the counter.
    payload = _build_threads_create_payload("First message that overflows")
    headers = {"content-type": "application/json"}
    msg_resp = await client.post("/api/chatkit", content=payload, headers=headers)
    assert msg_resp.status_code == 200, msg_resp.text

    # Drain the SSE stream so the server completes its writes.
    async for _ in msg_resp.aiter_bytes():
        pass

    # IN-05 session-isolation bridge — same pattern as test_chatkit_endpoint_smoke.py.
    await session.commit()

    # 1. Cap-message yielded as ThreadItemDoneEvent — search the SSE body.
    body = msg_resp.text
    assert CONTEXT_OVERFLOW_CAP_MESSAGE in body, (
        f"D-08 cap message not yielded; body excerpt: {body[:500]}"
    )

    # 2. Turn closed with error="ContextLengthExceeded".
    turn_rows = (await session.execute(select(Turn))).scalars().all()
    assert len(turn_rows) >= 1, "no Turn row created"
    cap_turn = next(
        (t for t in turn_rows if t.error == "ContextLengthExceeded"),
        None,
    )
    assert cap_turn is not None, (
        f"no Turn closed with error='ContextLengthExceeded'; "
        f"Turn rows have errors: {[t.error for t in turn_rows]}"
    )

    # 3. Prometheus counter incremented by 1.
    after = _read_metric_sample(
        "phase74_input_shape_violations_total",
        reason="context_length_exceeded",
    )
    assert after == before + 1, (
        f"counter did not increment by exactly 1; before={before}, after={after}"
    )

    # 4. NO new run_items row created (D-01 D-02 enforced).
    run_item_count = (await session.execute(
        select(func.count()).select_from(RunItem)
    )).scalar_one()
    assert run_item_count == 0, (
        f"D-01 D-02 violation: cap-aborted run wrote {run_item_count} run_items rows"
    )


@pytest.mark.asyncio
async def test_other_400_re_raises(
    client: AsyncClient,
    fake_other_400_runner: None,
) -> None:
    """The new arm catches ONLY code=='context_length_exceeded' — other 400s re-raise."""
    sess_resp = await client.post(
        "/api/chatkit/session",
        json={"user_name": "OtherErrorTester"},
    )
    assert sess_resp.status_code == 200

    # The other-code 400 should propagate through respond() → SSE error frame.
    # Implementation: the respond() generator's existing `except BaseException`
    # arm catches it, closes the Turn, and re-raises. The HTTP layer (chatkit
    # endpoint mount) surfaces this as a 500 OR a stream-aborted SSE — either
    # is acceptable; the assertion is "the cap-message was NOT yielded".
    payload = _build_threads_create_payload("Some other 400 error path")
    headers = {"content-type": "application/json"}
    try:
        msg_resp = await client.post("/api/chatkit", content=payload, headers=headers)
        # If we got here, status will be either 200 (with error in SSE body)
        # or 500 (the upstream raised cleanly). Either way, no cap-message.
        body = msg_resp.text if msg_resp.status_code == 200 else ""
        assert CONTEXT_OVERFLOW_CAP_MESSAGE not in body, (
            "non-cap 400 incorrectly yielded the cap message"
        )
    except openai.BadRequestError:
        # The exception bubbled all the way out — also acceptable; the cap
        # arm's `if exc.code != "context_length_exceeded": raise` worked.
        pass
