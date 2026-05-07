"""Phase 7.4 multi-turn integration test (ROADMAP success criteria 2 + 3).

Drives a 2-turn conversation through respond() with a tool-emitting _FakeModel
variant. Asserts that turn 2's input array (passed as input= to Runner.run_streamed)
contains the function_call_item + function_call_output_item from turn 1.

This is the literal motivating bug fix verification: before Phase 7.4, only
user/assistant text round-tripped between runs; after Phase 7.4, the FULL
RunItem sequence is preserved.

Pattern: extends the canonical _FakeModel + real_runner_with_fake_llm fixture
from tests/test_chatkit_endpoint_smoke.py:319-453 with tool_call_item emission.

Drift guard (CONTEXT): drives the real respond() pipeline with the real SDK
Runner + real PersistRunHooks + real RunItemRepo (no monkeypatch on the
persistence seam). The only fake is the LLM model itself (_FakeModelWithToolCall)
and a stub `search_products` function_tool that returns a fixed JSON shape.

DEFERRED-PHASE-8: nest_handoff_history two-stage interaction.
AI-SPEC §3 Pitfall #3 / RESEARCH Open Question 1 — verifying that
`nest_handoff_history=True` does not double-collapse handoff items already
in the input list — requires multi-agent fixture work (mock the order_agent
Runner, emit handoff_call_item + handoff_output_item events through the SDK
pipeline). Out of Phase 7.4 harness scope. The current search_products test
verifies the LITERAL motivating bug; handoff verification lands in Phase 8.
"""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import pytest
from agents import function_tool
from agents.models.interface import Model as _SDKModel
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.models.run_item import RunItem


@function_tool
def search_products(max_results: int) -> str:
    """Search products. Stub for Phase 7.4 multi-turn replay test.

    Returns a fixed JSON string so the SDK's tool-execution loop has a
    deterministic function_call_output to record on turn 1's run_items.
    """
    _ = max_results  # parameter ignored for stub
    return json.dumps({
        "results": [
            {"id": "prod_1", "name": "LED Lamp A"},
            {"id": "prod_2", "name": "LED Lamp B"},
            {"id": "prod_3", "name": "LED Lamp C"},
        ],
    })


class _FakeModelWithToolCall(_SDKModel):
    """Multi-turn fake model. Behavior is keyed on the number of completed
    Runner.run_streamed turns the test has driven, NOT on raw stream_response
    call counts (the SDK invokes stream_response MULTIPLE times per turn:
    once to emit a tool_call_item, again after the tool runs to emit the
    final assistant message).

    Turn-level orchestration (set by the test via :meth:`begin_turn`):
    - Turn 1, call 1: emit a function_call_item (search_products).
    - Turn 1, call 2 (post-tool): emit the assistant text + complete.
    - Turn 2, call 1: capture the input= arg + emit assistant text + complete.
    """

    def __init__(self) -> None:
        # Number of times the test has explicitly started a turn — the model
        # uses this to pick which event sequence to emit. Distinct from
        # `_calls_in_turn` which counts stream_response invocations within
        # the current turn.
        self.turn_index = 0
        self._calls_in_turn = 0
        self.captured_turn_2_input: list[Any] | None = None

    def begin_turn(self) -> None:
        """Mark the start of a new logical turn. Called by the test before
        each client.post('/api/chatkit', ...) — the model resets its
        per-turn counter so 'call 1 of this turn' is unambiguous regardless
        of how many times stream_response fired in earlier turns."""
        self.turn_index += 1
        self._calls_in_turn = 0

    async def get_response(  # type: ignore[no-untyped-def]
        self, *args: Any, **kwargs: Any,
    ) -> Any:
        raise NotImplementedError(
            "Phase 7.4 multi-turn fake only supports stream_response",
        )

    async def stream_response(  # type: ignore[no-untyped-def]
        self, *args: Any, **kwargs: Any,
    ) -> AsyncIterator[Any]:
        from openai.types.responses import (
            Response,
            ResponseCompletedEvent,
            ResponseFunctionToolCall,
            ResponseOutputItemDoneEvent,
            ResponseOutputMessage,
            ResponseOutputText,
            ResponseUsage,
        )
        from openai.types.responses.response_usage import (
            InputTokensDetails,
            OutputTokensDetails,
        )

        self._calls_in_turn += 1
        # On the FIRST stream_response call of turn 2, capture the input arg.
        # This is the load-bearing assertion for ROADMAP-7.4-2/3: turn 2's
        # input= must contain the function_call + function_call_output items
        # from turn 1. The SDK calls Model.stream_response with positional
        # args (instructions, input, model_settings, all_tools, ...) — see
        # /app/.venv/lib/python3.13/site-packages/agents/run_internal/run_loop.py.
        # input is at args[1]; we also fall back to kwargs for portability.
        if self.turn_index == 2 and self._calls_in_turn == 1:
            self.captured_turn_2_input = (
                kwargs.get("input")
                or (args[1] if len(args) > 1 else None)
            )

        usage = ResponseUsage(
            input_tokens=10,
            output_tokens=10,
            total_tokens=20,
            input_tokens_details=InputTokensDetails(cached_tokens=0),
            output_tokens_details=OutputTokensDetails(reasoning_tokens=0),
        )

        if self.turn_index == 1 and self._calls_in_turn == 1:
            # Turn 1 first call: emit a function_call_item.
            tool_call = ResponseFunctionToolCall(
                id="fc_search_1",
                type="function_call",
                call_id="call_search_1",
                name="search_products",
                arguments='{"max_results": 3}',
                status="completed",
            )
            yield ResponseOutputItemDoneEvent(
                type="response.output_item.done",
                output_index=0,
                sequence_number=1,
                item=tool_call,
            )
        else:
            # Turn 1 second call (post-tool) AND turn 2 first call: emit a
            # final assistant text. Use a turn-scoped id so the chatkit_items
            # PK doesn't collide between turns (Postgres unique constraint).
            msg = ResponseOutputMessage(
                id=f"msg_turn{self.turn_index}_call{self._calls_in_turn}_assistant",
                type="message",
                status="completed",
                role="assistant",
                content=[
                    ResponseOutputText(
                        type="output_text",
                        text=(
                            "Here are 3 products you might like."
                            if self.turn_index == 1
                            else "The second product is LED Lamp B."
                        ),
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

        # Common ResponseCompletedEvent.
        response = Response(
            id=f"resp_turn{self.turn_index}_call{self._calls_in_turn}",
            object="response",
            created_at=0.0,
            status="completed",
            model="gpt-test",
            output=[],
            usage=usage,
            parallel_tool_calls=True,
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
            sequence_number=99,
            response=response,
        )


@pytest.fixture
def fake_runner_with_tool_call(monkeypatch: pytest.MonkeyPatch) -> _FakeModelWithToolCall:
    """Wire _FakeModelWithToolCall into AgentFactory.build_triage; return the
    instance so the test can read captured_turn_2_input."""
    from agents import Agent
    from chatkit.agents import AgentContext as _SDKAgentContext

    from app.chatkit.context import AgentKitContext as _AgentKitContext

    fake_model = _FakeModelWithToolCall()

    async def _fake_build_triage(self: Any) -> Agent[_SDKAgentContext[_AgentKitContext]]:
        return Agent[_SDKAgentContext[_AgentKitContext]](
            name="ReplayTriageStub",
            model=fake_model,
            instructions="(test stub for criterion-3 multi-turn replay)",
            tools=[search_products],  # Real function_tool — SDK auto-invokes
                                       # it on turn 1's tool_call event and
                                       # records function_call_output in run_items.
        )

    monkeypatch.setattr(
        "app.agents.factory.AgentFactory.build_triage",
        _fake_build_triage,
    )
    return fake_model


def _build_threads_create_payload(text_value: str) -> bytes:
    """Build a ``threads.create`` ChatKit-protocol envelope (turn 1)."""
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


def _build_threads_add_user_message_payload(thread_id: str, text_value: str) -> bytes:
    """Build a ``threads.add_user_message`` ChatKit-protocol envelope (turn 2+)."""
    body = {
        "type": "threads.add_user_message",
        "params": {
            "thread_id": thread_id,
            "input": {
                "content": [{"type": "input_text", "text": text_value}],
                "attachments": [],
                "inference_options": {},
            },
        },
    }
    return json.dumps(body).encode("utf-8")


def _extract_thread_id_from_sse(body: str) -> str:
    """Parse the SSE body to find the thread_id from the first event.

    ChatKit SSE events have shape `data: {...}\\n\\n`. The thread.created
    event payload is `{"type":"thread.created","thread":{"id":"<uuid>",...}}`.
    The id is the conversation UUID per ARCHITECTURE.md §3.5
    (thread_id == str(conversation.id)).
    """
    for line in body.splitlines():
        if not line.startswith("data: "):
            continue
        try:
            payload = json.loads(line[len("data: "):])
        except ValueError:
            continue
        if payload.get("type") == "thread.created":
            thread = payload.get("thread") or {}
            tid = thread.get("id")
            if isinstance(tid, str) and tid:
                return tid
    raise AssertionError(
        f"could not extract thread_id from SSE body: {body[:500]}"
    )


@pytest.mark.asyncio
async def test_turn_two_input_contains_turn_one_function_call_items(
    client: AsyncClient,
    session: AsyncSession,
    fake_runner_with_tool_call: _FakeModelWithToolCall,
) -> None:
    """ROADMAP-7.4-2 + ROADMAP-7.4-3: turn 2's input array contains turn 1's
    function_call + function_call_output items."""
    # Establish a user-session cookie + thread.
    sess_resp = await client.post(
        "/api/chatkit/session",
        json={"user_name": "ReplayTester"},
    )
    assert sess_resp.status_code == 200, sess_resp.text

    # Turn 1: drive the search query.
    headers = {"content-type": "application/json"}
    fake_runner_with_tool_call.begin_turn()
    turn1_payload = _build_threads_create_payload("Find me LED desk lamps")
    turn1_resp = await client.post(
        "/api/chatkit", content=turn1_payload, headers=headers,
    )
    assert turn1_resp.status_code == 200, turn1_resp.text
    # Drain the SSE body so the server completes its writes.
    async for _ in turn1_resp.aiter_bytes():
        pass

    # IN-05 session-isolation bridge.
    await session.commit()

    # W3 fix: explicit SSE-shape sanity-check. Confirms respond() was actually
    # invoked (not rejected at the envelope layer). If the ChatKit body envelope
    # changes between minor versions, this is the test's first failure point.
    body = turn1_resp.text
    assert (
        "thread.created" in body or "thread.item.added" in body
    ), (
        f"turn 1 SSE body did not include a thread.created or thread.item.added "
        f"event — respond() may not have been invoked. SSE body head: {body[:500]}"
    )

    # Locate the thread_id from the SSE body for the follow-up turn.
    thread_id = _extract_thread_id_from_sse(turn1_resp.text)

    # After turn 1, run_items should contain at least the function_call + the
    # function_call_output + the assistant message_output (>= 2 rows).
    run_item_count_after_t1 = (await session.execute(
        select(RunItem)
    )).scalars().all()
    assert len(run_item_count_after_t1) >= 2, (
        f"D-01: turn 1 should persist >=2 run_items; got {len(run_item_count_after_t1)}"
    )

    # Turn 2: ask the follow-up.
    fake_runner_with_tool_call.begin_turn()
    turn2_payload = _build_threads_add_user_message_payload(
        thread_id, "tell me about the second one",
    )
    turn2_resp = await client.post(
        "/api/chatkit", content=turn2_payload, headers=headers,
    )
    assert turn2_resp.status_code == 200, turn2_resp.text
    # Drain the SSE body.
    async for _ in turn2_resp.aiter_bytes():
        pass

    # IN-05 session-isolation bridge.
    await session.commit()

    # Criterion 3 verification: the captured turn-2 input must contain
    # turn-1's function_call AND function_call_output.
    captured = fake_runner_with_tool_call.captured_turn_2_input
    assert captured is not None, "turn 2 stream_response was not invoked"
    assert isinstance(captured, list), f"captured input not a list: {type(captured)}"

    # Encode the entire input as bytes for substring sweep — the function_call
    # items are dicts so the SDK accepts dicts directly per AI-SPEC §3 Pitfall §5.
    captured_bytes = json.dumps(captured, default=str).encode()
    assert b"function_call" in captured_bytes, (
        "turn 2 input missing function_call from turn 1 — Phase 7.4 BUG REGRESSION"
    )
    assert b"call_search_1" in captured_bytes, (
        "turn 2 input missing call_id from turn 1's function_call_item"
    )
    assert b"function_call_output" in captured_bytes, (
        "turn 2 input missing function_call_output from turn 1"
    )
    # Turn 2's user message must also be present.
    assert b"tell me about the second one" in captured_bytes, (
        "turn 2 input missing the actual turn-2 user message text"
    )


@pytest.mark.asyncio
async def test_turn_two_input_contains_turn_one_user_message_text(
    client: AsyncClient,
    session: AsyncSession,
    fake_runner_with_tool_call: _FakeModelWithToolCall,
) -> None:
    """Debug session phase74-replay-drops-user-msgs regression guard.

    The original test_turn_two_input_contains_turn_one_function_call_items
    only asserted assistant/tool-call/tool-output bytes survived between turns.
    It did NOT assert turn 1's USER message text was also present in turn 2's
    input — and indeed it was not, because the SDK's `result.new_items` only
    contains items the model PRODUCES, never the input that triggered the run.
    `bulk_insert(result.new_items)` therefore persisted assistant + tool calls
    + tool outputs but ZERO user messages, and `build_input_for_run`'s
    `load_for_replay` returned no user messages, so prior user prompts were
    silently dropped between turns. Reproduced live against conversation
    255aefc0-b8e5-42c9-bb73-bf5bcb16ea76 (3 user_message rows in chatkit_items
    but 0 user_message rows in run_items).

    This test drives a 2-turn conversation and asserts that turn 1's user
    message text "Find me LED desk lamps" appears in turn 2's captured
    Runner.run_streamed input= argument. Before the fix this assertion fails;
    after the fix (persist user_message to run_items post-stream alongside
    result.new_items) it passes.
    """
    # Establish a user-session cookie + thread.
    sess_resp = await client.post(
        "/api/chatkit/session",
        json={"user_name": "ReplayUserMsgGuard"},
    )
    assert sess_resp.status_code == 200, sess_resp.text

    # Turn 1: drive the search query.
    headers = {"content-type": "application/json"}
    fake_runner_with_tool_call.begin_turn()
    turn1_text = "Find me LED desk lamps"
    turn1_payload = _build_threads_create_payload(turn1_text)
    turn1_resp = await client.post(
        "/api/chatkit", content=turn1_payload, headers=headers,
    )
    assert turn1_resp.status_code == 200, turn1_resp.text
    async for _ in turn1_resp.aiter_bytes():
        pass

    # IN-05 session-isolation bridge.
    await session.commit()

    # The fix persists the user_message into run_items post-stream alongside
    # result.new_items, so the run_items table for this conversation should
    # contain at least one row whose item_type marks it as a user message.
    rows = (await session.execute(select(RunItem))).scalars().all()
    user_msg_rows = [r for r in rows if r.item_type == "user_message_item"]
    assert len(user_msg_rows) >= 1, (
        "Bug repro: post-stream bulk_insert did not persist the turn-1 "
        "user_message_item. Without this row, build_input_for_run's "
        "load_for_replay returns no user messages and turn N+1's input "
        "drops prior user prompts. Got run_items types: "
        f"{[r.item_type for r in rows]}"
    )

    # Locate the thread_id from the SSE body for the follow-up turn.
    thread_id = _extract_thread_id_from_sse(turn1_resp.text)

    # Turn 2: ask the follow-up.
    fake_runner_with_tool_call.begin_turn()
    turn2_payload = _build_threads_add_user_message_payload(
        thread_id, "tell me about the second one",
    )
    turn2_resp = await client.post(
        "/api/chatkit", content=turn2_payload, headers=headers,
    )
    assert turn2_resp.status_code == 200, turn2_resp.text
    async for _ in turn2_resp.aiter_bytes():
        pass

    await session.commit()

    # Load-bearing assertion: turn 1's user message text must appear in
    # turn 2's captured input bytes. Before the fix: assertion fails (only
    # the current turn's user message is appended; turn-1's user msg is gone).
    # After the fix: prior user_message_item is loaded by load_for_replay,
    # projected back to a Message dict by run_items_to_input_items, and
    # passed to Runner.run_streamed as part of input=.
    captured = fake_runner_with_tool_call.captured_turn_2_input
    assert captured is not None, "turn 2 stream_response was not invoked"
    assert isinstance(captured, list), f"captured input not a list: {type(captured)}"

    captured_bytes = json.dumps(captured, default=str).encode()
    assert turn1_text.encode() in captured_bytes, (
        "phase74-replay-drops-user-msgs regression: turn 2 input is missing "
        "turn 1's user-message text "
        f"({turn1_text!r}). Captured input head: {captured_bytes[:500]!r}"
    )
