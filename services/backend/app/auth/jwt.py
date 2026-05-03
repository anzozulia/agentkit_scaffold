"""JWT encode/decode via PyJWT (HS256).

The CLAUDE.md / STACK.md "What NOT to Use" avoid-list forbids the unmaintained
JOSE wrapper; PyJWT is the locked pin. PyJWT ships HS256 + RS256 + EdDSA support
out of the box.

Phase 3 D-09 lifecycle: stateless 12h TTL (read from settings, default 43200),
no refresh, no Redis denylist. Single-worker uvicorn (BEND-07) means no
distributed revocation problem in v1; FORK_CHECKLIST §2 notes a Redis denylist
as a fork concern when multi-worker / cross-host revocation becomes a real need.

Algorithm-confusion defense: decode_token passes the allowed algorithm set as a
list (NOT a string) — PyJWT rejects any token whose header `alg` is not in the
list, so an attacker forging a token with alg="none" or alg="RS256" is rejected
at the decode step.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

import jwt

from app.settings import settings


@dataclass(frozen=True)
class JwtPayload:
    sub: str  # admin_user.id (str UUID)
    email: str
    iat: int
    exp: int


def encode_token(admin_id: uuid.UUID, email: str) -> tuple[str, int]:
    """Returns (jwt_string, exp_unix_seconds).

    Caller persists last_login_at separately (Plan 06).
    """
    iat = int(time.time())
    exp = iat + settings.jwt_ttl_seconds
    payload = {"sub": str(admin_id), "email": email, "iat": iat, "exp": exp}
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm="HS256")
    return token, exp


def decode_token(token: str) -> JwtPayload:
    """Raises jwt.InvalidTokenError (or subclasses: ExpiredSignatureError,
    InvalidSignatureError) on any failure. The dependency layer (Plan 06
    auth/dependencies.py) catches and returns 401."""
    raw = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=["HS256"],
        options={"require": ["sub", "email", "iat", "exp"]},
    )
    return JwtPayload(sub=raw["sub"], email=raw["email"], iat=raw["iat"], exp=raw["exp"])
