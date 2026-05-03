"""Unit + integration tests for app/auth/user_session.py (CHAT-04 / D-19 LOCKED).

Per CONTEXT.md ``<post_research_reconciliation>`` D-19: there is NO /api/chatkit/refresh
endpoint. The sliding-TTL cookie reissue inside ``get_user_session`` IS the refresh
mechanism — verified by ``test_sliding_refresh_emits_new_set_cookie_on_protected_hit``.

Test layers (8 cases per VALIDATION.md Wave 0 + RESEARCH §8 + PATTERNS):
- Direct decode_user_session unit tests (5 failure paths + 1 happy path = 6)
- get_user_session FastAPI dep tests via in-process AsyncClient (2)

Strategy: ad-hoc test router mounts ``get_user_session`` as dep + returns 200.
Register on ``app`` for the test duration so the protected-handler shape is exercised
end-to-end (matching how plan 04-08 will wire the real ``chatkit_protected_router``).
The route lives under ``/api/chatkit/__test/protected`` so it shares the cookie's
``Path=/api/chatkit`` scope.
"""
from __future__ import annotations

import json
import time
import uuid
from base64 import urlsafe_b64encode
from collections.abc import Iterator

import jwt
import pytest
from fastapi import APIRouter
from httpx import AsyncClient

from app.auth.user_session import (
    COOKIE_NAME,
    UserSession,
    UserSessionDep,
    decode_user_session,
    encode_user_session,
)
from app.main import app
from app.settings import settings

# ---------------------------------------------------------------------------
# Test router fixture — register an ad-hoc protected route that uses the dep
# under test, then unregister so other tests are unaffected.
# ---------------------------------------------------------------------------

_TEST_ROUTE_PATH = "/api/chatkit/__test/protected"


@pytest.fixture
def protected_route() -> Iterator[str]:
    """Register a dummy /api/chatkit/__test/protected route that uses get_user_session.

    The route lives under /api/chatkit so the cookie's Path=/api/chatkit attribute
    matches and httpx's cookie jar will send it. After yielding the path, remove the
    route from app.router.routes so subsequent tests don't see it.
    """
    router = APIRouter(prefix="/api/chatkit/__test")

    @router.get("/protected")
    async def _protected(user_session: UserSessionDep) -> dict[str, str]:
        return {
            "conversation_id": str(user_session.conversation_id),
            "user_name": user_session.user_name,
        }

    app.include_router(router)
    try:
        yield _TEST_ROUTE_PATH
    finally:
        # Remove the route — Starlette stores routes in app.router.routes
        app.router.routes = [
            r for r in app.router.routes
            if getattr(r, "path", "") != _TEST_ROUTE_PATH
        ]


# ---------------------------------------------------------------------------
# Helpers — build crafted-payload JWTs for failure-path tests
# ---------------------------------------------------------------------------

def _now() -> int:
    return int(time.time())


def _encode_with_payload(
    payload: dict[str, object],
    *,
    secret: str | None = None,
    alg: str = "HS256",
) -> str:
    """Encode a JWT with explicit payload + algorithm — used for failure-path tests."""
    return jwt.encode(
        payload,
        secret if secret is not None else settings.user_session_secret.get_secret_value(),
        algorithm=alg,
    )


def _craft_alg_none_token(payload: dict[str, object]) -> str:
    """Build a JWT with alg=none manually — PyJWT 2.x refuses to encode with alg=none.

    Manual format: base64url(header) + '.' + base64url(payload) + '.' (empty signature).
    """
    def _b64url(data: bytes) -> str:
        return urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    header_b64 = _b64url(json.dumps({"alg": "none", "typ": "JWT"}).encode("utf-8"))
    payload_b64 = _b64url(json.dumps(payload).encode("utf-8"))
    return f"{header_b64}.{payload_b64}."


# ---------------------------------------------------------------------------
# Direct decode tests — 6 cases (1 happy + 5 failure)
# ---------------------------------------------------------------------------

def test_decode_returns_user_session_on_valid_token() -> None:
    """encode → decode round-trip preserves all 4 fields."""
    cid = uuid.uuid4()
    token, exp = encode_user_session(cid, "Alice")
    result = decode_user_session(token)
    assert isinstance(result, UserSession)
    assert result.conversation_id == cid
    assert result.user_name == "Alice"
    assert result.exp == exp
    assert result.iat <= result.exp


def test_decode_raises_expired_signature_on_expired_token() -> None:
    """A token with exp in the past raises jwt.ExpiredSignatureError (subclass of
    InvalidTokenError)."""
    past = _now() - 60
    token = _encode_with_payload({
        "sub": str(uuid.uuid4()),
        "user_name": "Alice",
        "iat": past - 60,
        "exp": past,
    })
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_user_session(token)


def test_decode_raises_invalid_signature_on_tampered_token() -> None:
    """A token signed with a different secret fails signature verification."""
    # Sign with a wrong secret — the production secret won't match.
    token = _encode_with_payload(
        {
            "sub": str(uuid.uuid4()),
            "user_name": "Alice",
            "iat": _now(),
            "exp": _now() + 60,
        },
        secret="WRONG-SECRET-NOT-THE-USER-SESSION-SECRET",
    )
    with pytest.raises(jwt.InvalidSignatureError):
        decode_user_session(token)


def test_decode_raises_missing_required_claim_on_token_without_user_name() -> None:
    """A token missing the user_name claim raises jwt.MissingRequiredClaimError.

    Verifies options={"require": ["sub", "user_name", "iat", "exp"]} is enforced
    (T-04-02 mitigation; mirrors Phase 3 03-11 gap closure).
    """
    token = _encode_with_payload({
        "sub": str(uuid.uuid4()),
        # user_name MISSING
        "iat": _now(),
        "exp": _now() + 60,
    })
    with pytest.raises(jwt.MissingRequiredClaimError):
        decode_user_session(token)


def test_decode_raises_invalid_algorithm_on_alg_none_token() -> None:
    """A token forged with alg=none is rejected — algorithms=["HS256"] list defense.

    T-04-01 mitigation: algorithm-confusion attack is blocked at the decode step.
    Some PyJWT versions raise InvalidAlgorithmError; older raise DecodeError. Either
    is acceptable per the defense-in-depth contract — the token MUST be rejected.
    """
    forged = _craft_alg_none_token({
        "sub": str(uuid.uuid4()),
        "user_name": "Alice",
        "iat": _now(),
        "exp": _now() + 60,
    })
    with pytest.raises((jwt.InvalidAlgorithmError, jwt.DecodeError)):
        decode_user_session(forged)


def test_decode_raises_value_error_on_bad_sub_uuid() -> None:
    """sub="not-a-uuid" → uuid.UUID conversion raises ValueError.

    Phase 3 03-11 gap closure mandates the dep layer catches both
    (jwt.InvalidTokenError, ValueError) — this test pins the ValueError branch
    (T-04-11).
    """
    token = _encode_with_payload({
        "sub": "not-a-uuid",   # bad UUID format
        "user_name": "Alice",
        "iat": _now(),
        "exp": _now() + 60,
    })
    with pytest.raises(ValueError):
        decode_user_session(token)


# ---------------------------------------------------------------------------
# FastAPI dep tests via in-process AsyncClient — 2 cases
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_user_session_via_router_returns_401_on_missing_cookie(
    client: AsyncClient, protected_route: str,
) -> None:
    """No cookie → get_user_session raises HTTPException(401)."""
    # Fresh client (per-test fixture) has no cookies set.
    resp = await client.get(protected_route)
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_sliding_refresh_emits_new_set_cookie_on_protected_hit(
    client: AsyncClient, protected_route: str,
) -> None:
    """Successful invocation of get_user_session reissues the cookie (CHAT-04 sliding TTL).

    Strategy: encode a valid token, send it via the cookie jar, assert the response sets
    a new Set-Cookie for ``agentkit_user_session``. This verifies set_user_session_cookie
    ran inside the dep on success (D-04 design intent / SC2 satisfaction).
    """
    cid = uuid.uuid4()
    token, _exp = encode_user_session(cid, "Alice")
    # Set the cookie on the jar; httpx will scope-match Path=/api/chatkit when sending.
    client.cookies.set(COOKIE_NAME, token, path="/api/chatkit")
    resp = await client.get(protected_route)
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    # The dep called set_user_session_cookie on success → response carries Set-Cookie
    assert COOKIE_NAME in resp.cookies, (
        f"expected sliding-TTL reissue to emit {COOKIE_NAME}; "
        f"got cookies: {dict(resp.cookies)}"
    )
    # And the body confirms the dep returned the right UserSession
    body = resp.json()
    assert body["conversation_id"] == str(cid)
    assert body["user_name"] == "Alice"
