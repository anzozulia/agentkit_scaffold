"""Wave 0 stub — get_user_session FastAPI dep + sliding-TTL cookie reissue (CHAT-04).

Populated in plan 04-03 (Wave 1). Covers (post-04-03):
  - decode_user_session(valid_token) returns UserSession with conversation_id + user_name
  - decode_user_session(expired_token) raises jwt.ExpiredSignatureError
  - decode_user_session(tampered_token) raises jwt.InvalidSignatureError
  - decode_user_session(token_with_bad_sub) raises ValueError (uuid.UUID conversion)
  - decode_user_session(alg_none_token) raises jwt.InvalidAlgorithmError (algorithms=["HS256"] list defense)
  - get_user_session via httpx: missing cookie -> 401, valid cookie -> success + new Set-Cookie reissued
  - Sliding refresh emits new Set-Cookie with later exp than original (CHAT-04 SC2 satisfaction)

Per Phase 3 03-11 gap closure: defensive catch is `(jwt.InvalidTokenError, ValueError)`
- both must be tested.
"""
from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_user_session_cookie_wave_0_stub() -> None:
    """Wave 0 stub. Real assertions land in plan 04-03 Task 2."""
    pytest.skip("Wave 0 stub - populated in plan 04-03")
