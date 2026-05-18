"""Phase 8 TEST-05 L2 — schema-drift sentinel for Runner.run_streamed return shape.

Records ONE real Runner.run_streamed call against gpt-5.x-mini and asserts the
SDK's event-stream shape matches the contract Plan 03's mock_run_streamed must
supply. Re-record on intentional Agents SDK upgrade:
  1. Delete the cassette YAML.
  2. Export OPENAI_API_KEY (Authorization will be REDACTED before write).
  3. Run: docker compose exec -T -e OPENAI_API_KEY="$OPENAI_API_KEY" backend uv run pytest tests/cassettes/test_runner_run_streamed_shape.py

Default behaviour (no key, cassette present): replay-only; zero network.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

CASSETTE_PATH = Path(__file__).parent / "cassettes" / "test_runner_run_streamed_shape_unchanged.yaml"


def _skip_if_no_cassette_no_key():
    if not CASSETTE_PATH.exists() and not os.environ.get("OPENAI_API_KEY"):
        pytest.skip(
            "No cassette + no OPENAI_API_KEY — skipping. "
            "To record: export OPENAI_API_KEY and re-run."
        )


@pytest.mark.vcr
@pytest.mark.asyncio
async def test_runner_run_streamed_shape_unchanged(monkeypatch):
    """Assert Runner.run_streamed return shape matches the contract MockRunResultStreaming supplies."""
    _skip_if_no_cassette_no_key()
    monkeypatch.setenv("MOCK_LLM", "0")  # ensure real path

    # Import inside the test so cassette setup precedes Agents SDK import
    from agents import Agent, Runner
    # Build a minimal Agent + input + drive a streamed run
    agent = Agent(name="cassette-probe", instructions="Reply with exactly: OK", model="gpt-5.4-mini")
    result = Runner.run_streamed(agent, input="Say OK", max_turns=2)

    event_types: list[str] = []
    async for event in result.stream_events():
        event_types.append(type(event).__name__)

    # Assert the recorded shape includes the canonical event types
    # (Probe 2 from Plan 01 documented the expected names in docs/testing/llm-mocking.md)
    assert any("Raw" in t or "Response" in t or "Stream" in t for t in event_types), (
        f"Schema drift: event stream did not include any Raw*/Response*/Stream* event. "
        f"Got: {event_types}"
    )
    # Assert downstream-required attributes exist
    assert hasattr(result, "new_items")
    assert hasattr(result, "context_wrapper") or hasattr(result, "final_output")
