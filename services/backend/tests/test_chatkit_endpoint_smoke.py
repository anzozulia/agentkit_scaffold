"""Wave 0 stub — POST /api/chatkit smoke + SC5 exactly-once persistence (CHAT-01 + CHAT-02).

Populated in plan 04-08 (Wave 3). Covers (post-04-08):
  - test_post_chatkit_returns_streaming_response — POST /api/chatkit with cookie + ChatKit
    protocol payload, monkeypatched agents.Runner.run_streamed; assert 200 +
    Content-Type: text/event-stream
  - test_post_chatkit_persists_thread_and_item_exactly_once — pre-count
    (chatkit_threads, chatkit_items) rows == 0; POST /api/chatkit; post-count assertions:
    threads==1, items>=2 (1 user msg + 1 assistant msg). SC5 satisfaction lives in
    chatkit.agents.stream_agent_response calling Store.add_thread_item exactly once
    per ThreadItem.

Mocking level: monkeypatch `agents.Runner.run_streamed` (RESEARCH §11.2). DO NOT patch
chatkit.agents.stream_agent_response — that bypasses the Store wiring and defeats SC5.
"""
from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_chatkit_endpoint_smoke_wave_0_stub() -> None:
    """Wave 0 stub. Real assertions land in plan 04-08 Task 3."""
    pytest.skip("Wave 0 stub - populated in plan 04-08")
