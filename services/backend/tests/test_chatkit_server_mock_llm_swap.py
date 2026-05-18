"""Phase 8 plan 03 — verify the MOCK_LLM=1 swap at app/chatkit/server.py.

These tests assert that the single ``if settings.mock_llm:`` conditional at the
``Runner.run_streamed`` call site toggles between the real Agents-SDK Runner
and the deterministic-pacing fake ``mock_run_streamed`` — without changing any
other kwargs.

Test strategy (mirror of ``tests/test_chatkit_endpoint_smoke.py``):

- Monkeypatch ``agents.Runner.run_streamed`` to a sentinel that records the
  call and returns a tiny stream-events stand-in (so chatkit-python's
  ``stream_agent_response`` can iterate without raising).
- Monkeypatch ``app.mock_llm.streamer.mock_run_streamed`` to a parallel sentinel.
- Flip ``settings.mock_llm`` via ``monkeypatch.setattr``.
- Drive a single POST /api/chatkit (cookie minted via /api/chatkit/session) and
  assert exactly one of the two sentinels was invoked.

The third test asserts the swap preserves the kwarg surface (context, hooks,
max_turns, run_config) between the two branches — proving the swap is a
shape-preserving toggle, not a behavioural divergence in disguise.

Plan 04-09 lockstep: respond() builds the triage agent via
``AgentFactory(context.db_session).build_triage()`` BEFORE the Runner call;
both swap branches must follow the same factory. We monkeypatch
``AgentFactory.build_triage`` to a stub Agent so the call collection focuses
on the swap point itself.

Phase 5 swap-point invariant: ``tests/test_chatkit_server.py::
test_phase_5_swap_point_is_two_lines`` already enforces that
``Runner.run_streamed(`` appears exactly once in chatkit/server.py source.
Plan 03's edit wraps that single call in an ``if/else`` — the ``else`` branch
keeps the call literal, so the existing grep gate stays green.
"""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession


# ---------------------------------------------------------------------------
# Helpers — minimal fake result objects for swap-collection (no DB writes)
# ---------------------------------------------------------------------------


class _StubStreamingResult:
    """Minimal stand-in returned by both sentinels.

    chatkit.agents.stream_agent_response iterates ``result.stream_events()``
    and (on the success path) reads ``result.new_items`` /
    ``result.context_wrapper.usage`` after the stream finishes. Returning an
    empty stream keeps the request path short — the swap tests only care
    which sentinel was invoked, not what the stream emitted.
    """

    def __init__(self) -> None:
        self.new_items: list[Any] = []

        class _Usage:
            input_tokens = 0
            output_tokens = 0
            total_tokens = 0

        class _Wrapper:
            usage = _Usage()

        self.context_wrapper = _Wrapper()
        self.last_response_id: str | None = None

    async def stream_events(self) -> AsyncIterator[Any]:
        if False:  # empty async generator
            yield None  # pragma: no cover


def _build_threads_create_payload(text_value: str) -> bytes:
    """ChatKit threads.create envelope (mirror of test_chatkit_endpoint_smoke.py)."""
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


def _install_stub_triage(monkeypatch: pytest.MonkeyPatch) -> None:
    """Replace AgentFactory.build_triage with a no-DB stub Agent."""
    from agents import Agent
    from chatkit.agents import AgentContext as _SDKAgentContext

    from app.chatkit.context import AgentKitContext as _AgentKitContext

    async def _fake_build_triage(self: Any) -> Agent[_SDKAgentContext[_AgentKitContext]]:
        return Agent[_SDKAgentContext[_AgentKitContext]](
            name="MockLlmSwapStub",
            model="gpt-5.4",
            instructions="(swap test stub)",
            tools=[],
        )

    monkeypatch.setattr(
        "app.agents.factory.AgentFactory.build_triage",
        _fake_build_triage,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_real_runner_used_when_mock_llm_false(
    client: AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Production path: settings.mock_llm=False → agents.Runner.run_streamed is called.

    With both call sites monkeypatched, drive a single chatkit POST. The real
    Runner sentinel must fire exactly once; the mock_run_streamed sentinel must
    not be touched.
    """
    from app.settings import settings

    monkeypatch.setattr(settings, "mock_llm", False)
    _install_stub_triage(monkeypatch)

    real_runner_calls: list[dict[str, Any]] = []
    mock_streamer_calls: list[dict[str, Any]] = []

    def _real_runner_sentinel(*args: Any, **kwargs: Any) -> _StubStreamingResult:
        real_runner_calls.append({"args": args, "kwargs": kwargs})
        return _StubStreamingResult()

    def _mock_streamer_sentinel(*args: Any, **kwargs: Any) -> _StubStreamingResult:
        mock_streamer_calls.append({"args": args, "kwargs": kwargs})
        return _StubStreamingResult()

    monkeypatch.setattr("agents.Runner.run_streamed", _real_runner_sentinel)
    monkeypatch.setattr(
        "app.mock_llm.streamer.mock_run_streamed",
        _mock_streamer_sentinel,
    )

    sess_resp = await client.post("/api/chatkit/session", json={"user_name": "Alice"})
    assert sess_resp.status_code == 200

    payload = _build_threads_create_payload("hi")
    headers = {"content-type": "application/json"}
    resp = await client.post("/api/chatkit", content=payload, headers=headers)
    assert resp.status_code == 200, (
        f"unexpected: {resp.status_code} body={resp.text[:200]}"
    )
    async for _ in resp.aiter_bytes():
        pass

    assert len(real_runner_calls) == 1, (
        f"expected 1 real Runner.run_streamed call, got {len(real_runner_calls)}"
    )
    assert len(mock_streamer_calls) == 0, (
        f"expected 0 mock_run_streamed calls when mock_llm=False, "
        f"got {len(mock_streamer_calls)}"
    )


@pytest.mark.asyncio
async def test_mock_streamer_used_when_mock_llm_true(
    client: AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """MOCK_LLM=1: settings.mock_llm=True → mock_run_streamed is called.

    Symmetric to the production-path test above; assertions flip.
    """
    from app.settings import settings

    monkeypatch.setattr(settings, "mock_llm", True)
    _install_stub_triage(monkeypatch)

    real_runner_calls: list[dict[str, Any]] = []
    mock_streamer_calls: list[dict[str, Any]] = []

    def _real_runner_sentinel(*args: Any, **kwargs: Any) -> _StubStreamingResult:
        real_runner_calls.append({"args": args, "kwargs": kwargs})
        return _StubStreamingResult()

    def _mock_streamer_sentinel(*args: Any, **kwargs: Any) -> _StubStreamingResult:
        mock_streamer_calls.append({"args": args, "kwargs": kwargs})
        return _StubStreamingResult()

    monkeypatch.setattr("agents.Runner.run_streamed", _real_runner_sentinel)
    monkeypatch.setattr(
        "app.mock_llm.streamer.mock_run_streamed",
        _mock_streamer_sentinel,
    )

    sess_resp = await client.post("/api/chatkit/session", json={"user_name": "Bob"})
    assert sess_resp.status_code == 200

    payload = _build_threads_create_payload("hi")
    headers = {"content-type": "application/json"}
    resp = await client.post("/api/chatkit", content=payload, headers=headers)
    assert resp.status_code == 200, (
        f"unexpected: {resp.status_code} body={resp.text[:200]}"
    )
    async for _ in resp.aiter_bytes():
        pass

    assert len(real_runner_calls) == 0, (
        f"expected 0 real Runner.run_streamed calls when mock_llm=True, "
        f"got {len(real_runner_calls)}"
    )
    assert len(mock_streamer_calls) == 1, (
        f"expected 1 mock_run_streamed call, got {len(mock_streamer_calls)}"
    )


@pytest.mark.asyncio
async def test_swap_preserves_run_config_kwargs(
    client: AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Both branches pass the same kwarg surface — ``context``, ``hooks``,
    ``max_turns``, ``run_config`` — so the swap is a shape-preserving toggle.

    Captures the kwargs on each branch, then compares structural keys + the
    scalar max_turns value. We do NOT compare object identity between branches
    (the two requests build distinct AgentContext / PersistRunHooks instances)
    — the assertion is that the SAME KEYS are present on both calls with the
    same shape, demonstrating the swap is the only delta.
    """
    from app.settings import settings

    _install_stub_triage(monkeypatch)

    captured: list[dict[str, Any]] = []

    def _sentinel(*args: Any, **kwargs: Any) -> _StubStreamingResult:
        captured.append({"args": args, "kwargs": kwargs})
        return _StubStreamingResult()

    monkeypatch.setattr("agents.Runner.run_streamed", _sentinel)
    monkeypatch.setattr("app.mock_llm.streamer.mock_run_streamed", _sentinel)

    # Run once with mock_llm=False (real Runner path).
    monkeypatch.setattr(settings, "mock_llm", False)
    sess1 = await client.post("/api/chatkit/session", json={"user_name": "Cara"})
    assert sess1.status_code == 200
    payload1 = _build_threads_create_payload("hi-a")
    headers = {"content-type": "application/json"}
    resp1 = await client.post("/api/chatkit", content=payload1, headers=headers)
    assert resp1.status_code == 200
    async for _ in resp1.aiter_bytes():
        pass
    # Drop cookie so the next /session call mints a fresh conversation —
    # avoids the Phase 7.3 idempotency path that would skip session-create
    # and short-circuit our second swap call.
    client.cookies.clear()

    # Run once with mock_llm=True (mock streamer path).
    monkeypatch.setattr(settings, "mock_llm", True)
    sess2 = await client.post("/api/chatkit/session", json={"user_name": "Dan"})
    assert sess2.status_code == 200
    payload2 = _build_threads_create_payload("hi-b")
    resp2 = await client.post("/api/chatkit", content=payload2, headers=headers)
    assert resp2.status_code == 200
    async for _ in resp2.aiter_bytes():
        pass

    assert len(captured) == 2, f"expected 2 captures, got {len(captured)}"
    call_a, call_b = captured[0], captured[1]

    # Same kwarg keys present on both calls (the kwarg surface is invariant
    # across the swap; only the call target differs).
    expected_keys = {"context", "hooks", "max_turns", "run_config"}
    assert expected_keys.issubset(call_a["kwargs"].keys()), (
        f"branch A missing kwargs; got keys={sorted(call_a['kwargs'])}"
    )
    assert expected_keys.issubset(call_b["kwargs"].keys()), (
        f"branch B missing kwargs; got keys={sorted(call_b['kwargs'])}"
    )

    # max_turns is a scalar constant (MAX_TURNS_PER_RUN) — equal across both.
    assert call_a["kwargs"]["max_turns"] == call_b["kwargs"]["max_turns"], (
        f"max_turns differs across branches: "
        f"{call_a['kwargs']['max_turns']} vs {call_b['kwargs']['max_turns']}"
    )
