"""Unit tests for app.auth.jwt (Plan 05 — PyJWT wrapper, D-09 spec).

Covers:
- Round-trip: encode → decode preserves sub + email + exp
- Expired token: decode raises jwt.ExpiredSignatureError
- Wrong secret: decode raises jwt.InvalidSignatureError
- Algorithm-confusion attack: token signed with alg=none is REJECTED (algorithms=['HS256'] defense)
"""
from __future__ import annotations

import time
import uuid

import jwt as pyjwt
import pytest

from app.auth.jwt import JwtPayload, decode_token, encode_token
from app.settings import settings


def test_encode_decode_round_trip() -> None:
    """encode → decode preserves sub (str UUID), email, and exp."""
    admin_id = uuid.uuid4()
    email = "admin@demo.local"
    token, exp = encode_token(admin_id, email)
    payload: JwtPayload = decode_token(token)
    assert payload.sub == str(admin_id)
    assert payload.email == email
    assert payload.exp == exp
    assert isinstance(payload, JwtPayload)


def test_encode_returns_unix_seconds_exp_in_future() -> None:
    """exp is unix seconds and >= now + ttl seconds (default 12h)."""
    admin_id = uuid.uuid4()
    before = int(time.time())
    _, exp = encode_token(admin_id, "x@y.z")
    after = int(time.time())
    # exp should be >= before + ttl, but allow 1s slack for test-execution drift.
    expected_min = before + settings.jwt_ttl_seconds
    expected_max = after + settings.jwt_ttl_seconds + 1
    assert expected_min <= exp <= expected_max, (
        f"exp out of range: {exp} not in [{expected_min}, {expected_max}]"
    )


def test_decode_rejects_expired_token() -> None:
    """A token with exp in the past raises jwt.ExpiredSignatureError on decode.

    We construct an expired token directly via PyJWT (bypassing encode_token's
    "exp = now + ttl" computation) so we control the exp claim.
    """
    expired_payload = {
        "sub": str(uuid.uuid4()),
        "email": "x@y.z",
        "iat": int(time.time()) - 7200,  # 2h ago
        "exp": int(time.time()) - 3600,  # 1h ago — past
    }
    secret = settings.jwt_secret.get_secret_value()
    expired_token = pyjwt.encode(expired_payload, secret, algorithm="HS256")
    with pytest.raises(pyjwt.ExpiredSignatureError):
        decode_token(expired_token)


def test_decode_rejects_wrong_secret() -> None:
    """A token signed with a different secret raises jwt.InvalidSignatureError."""
    fake_payload = {
        "sub": str(uuid.uuid4()),
        "email": "x@y.z",
        "iat": int(time.time()),
        "exp": int(time.time()) + 3600,
    }
    fake_token = pyjwt.encode(fake_payload, "totally-different-secret", algorithm="HS256")
    with pytest.raises(pyjwt.InvalidSignatureError):
        decode_token(fake_token)


def test_decode_rejects_alg_none_attack() -> None:
    """Algorithm-confusion attack: a token claiming alg='none' is REJECTED.

    Plan 05's decode_token uses `algorithms=["HS256"]` (LIST, not string) — PyJWT
    rejects any token whose header `alg` is not in that list. This test forges a
    token with alg='none' and asserts decode_token raises (NOT silently accepts).
    """
    none_payload = {
        "sub": str(uuid.uuid4()),
        "email": "x@y.z",
        "iat": int(time.time()),
        "exp": int(time.time()) + 3600,
    }
    # PyJWT requires explicit opt-in to encode with alg='none' — the algorithm
    # name is "none" and the secret must be empty string.
    none_token = pyjwt.encode(none_payload, "", algorithm="none")
    # decode_token must reject — algorithms=['HS256'] doesn't allow 'none'.
    with pytest.raises(pyjwt.InvalidTokenError):
        decode_token(none_token)


def test_decode_rejects_token_missing_iat_claim() -> None:
    """A token signed with the live secret but missing the iat claim must raise
    jwt.InvalidTokenError (specifically MissingRequiredClaimError, a subclass).

    Regression test for CR-01 (gap closure plan 03-11). Before the fix,
    decode_token did `raw["iat"]` on a payload PyJWT had not validated for
    iat presence — KeyError leaked through the dependency's
    `except jwt.InvalidTokenError` envelope and produced HTTP 500. After
    the fix, jwt.decode is called with options={"require": [..., "iat", ...]}
    and PyJWT raises MissingRequiredClaimError before our dict access runs.
    """
    payload_no_iat = {
        "sub": str(uuid.uuid4()),
        "email": "x@y.z",
        # iat deliberately omitted to reproduce CR-01
        "exp": int(time.time()) + 3600,
    }
    secret = settings.jwt_secret.get_secret_value()
    forged_token = pyjwt.encode(payload_no_iat, secret, algorithm="HS256")
    with pytest.raises(pyjwt.InvalidTokenError):
        decode_token(forged_token)


def test_decode_rejects_malformed_token() -> None:
    """Garbage input raises a subclass of jwt.InvalidTokenError."""
    with pytest.raises(pyjwt.InvalidTokenError):
        decode_token("not.a.valid.jwt.token")
