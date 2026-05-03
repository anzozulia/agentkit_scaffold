"""Wave 0 stub — POST /api/chatkit/session contract (CHAT-03).

Populated in plan 04-08 (Wave 3). Covers (post-04-08):
  - 200 with valid {user_name} returns {conversation_id} ONLY (no client_secret per D-19)
  - Set-Cookie header sets agentkit_user_session with HttpOnly + SameSite=Lax + Path=/api/chatkit
  - Conversation row inserted with user_name
  - 422 on missing user_name / empty user_name / whitespace-only / oversize / extra field
  - Second call same name -> second Conversation row (each session is independent)

Per CONTEXT.md `<post_research_reconciliation>` D-19 LOCKED:
  - NO `client_secret` field in response
  - NO `openai.beta.chatkit.sessions.create()` call (regression guard)
"""
from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_chatkit_session_wave_0_stub() -> None:
    """Wave 0 stub. Real assertions land in plan 04-08 Task 2."""
    pytest.skip("Wave 0 stub - populated in plan 04-08")
