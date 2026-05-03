"""User-session signed-JWT cookie helper — Phase 4 (D-01..D-04, D-12, D-19).

Mirrors services/backend/app/auth/jwt.py (Phase 3 admin JWT) defense-in-depth:
- ``algorithms=["HS256"]`` list-form: PyJWT rejects alg=none / alg=RS256 confusion at
  the decode step (T-04-01 mitigation).
- ``options={"require": ["sub", "user_name", "iat", "exp"]}`` required-claim enforcement:
  a token missing any required claim raises ``jwt.MissingRequiredClaimError`` (T-04-02
  mitigation; mirrors Phase 3 03-11 gap closure).
- ``except (jwt.InvalidTokenError, ValueError):`` defensive catch in get_user_session:
  ``uuid.UUID`` conversion on ``sub`` raises ValueError on malformed UUIDs (NOT a JWT
  error), so both branches must be caught (Phase 3 03-11 gap closure).

Differences from admin JWT:
- **Separate USER_SESSION_SECRET** (D-03): a leaked JWT_SECRET does NOT compromise user
  sessions, and vice versa. Independent rotation per FORK_CHECKLIST §2.
- **Required claims include ``user_name``** (NOT ``email``): the user-FE never
  authenticates; the name is captured at the pre-chat screen and bound into the cookie
  at session-create.
- **``sub`` carries ``conversation_id`` as a UUID** (vs admin_user.id): single ID across
  the ChatKit thread + the Conversation row + the user-session cookie (ARCHITECTURE §3.5).
- **Sliding TTL** (D-04): every successful invocation of ``get_user_session`` reissues
  the cookie via ``response.set_cookie(...)`` with a fresh
  ``exp = now + USER_SESSION_TTL_SECONDS``. Phase 3 admin JWT is fixed-TTL; Phase 4
  user-session is sliding (D-04 design intent).
- **Path-scoped cookie** (D-04): ``Path=/api/chatkit`` so the cookie does NOT bleed
  into ``/api/admin/*``. Phase 3 admin JWT uses bearer-on-Authorization, not cookies —
  completely independent surface. Phase 6 admin endpoints are unaffected.

Per CONTEXT.md ``<post_research_reconciliation>`` D-19 LOCKED:
- This module is the ONLY user-side auth credential. There is no client_secret, no
  separate refresh endpoint. The sliding-cookie behavior IS the "session that survives
  token rotation" of CHAT-04.

Cookie attribute decisions (Set-Cookie):
- ``HttpOnly=True`` — mandatory; XSS-resistant (T-04-04 mitigation).
- ``SameSite=Lax`` — cross-port localhost (5173 → 8000) treated as same-site by all
  major browsers; 'Strict' breaks the pre-chat → chat redirect; 'None' would force
  Secure=True everywhere and drop the dev HTTP path. (T-04-03 CSRF mitigation
  acceptable for Lax.)
- ``Secure=(env == "production")`` — browsers reject Secure cookies on plain HTTP, so
  gating on environment lets dev work over HTTP and prod enforce HTTPS.
- ``Path=/api/chatkit`` — scoped; admin auth surface is unaffected.
- ``Max-Age=settings.user_session_ttl_seconds`` — defaults to 3600 (1h).
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, Response, status

from app.settings import settings

# Module-level constant — D-04 calls out hardcoded cookie name; trivially overridable
# by a commercial fork that wants a different name (no env var in v1).
COOKIE_NAME = "agentkit_user_session"


@dataclass(frozen=True)
class UserSession:
    """Decoded user-session JWT payload — single source of truth for chat-side identity.

    4 required claims (D-03):
    - sub: stringified UUID = Conversation.id = ChatKit thread_id (single ID per
      ARCHITECTURE §3.5)
    - user_name: captured at the pre-chat name screen (admin-visible label)
    - iat / exp: standard JWT lifecycle claims
    """

    conversation_id: uuid.UUID  # parsed from sub claim
    user_name: str
    iat: int
    exp: int


def encode_user_session(
    conversation_id: uuid.UUID,
    user_name: str,
    iat: int | None = None,
) -> tuple[str, int]:
    """Mint a fresh signed-JWT cookie payload.

    Returns (token_string, exp_unix_seconds). Caller persists exp_unix_seconds via
    Set-Cookie's Max-Age; Phase 4 also passes it back through to the FE if a debug
    endpoint surfaces it. Sliding-TTL reissue is handled by get_user_session.

    WR-02 — when ``iat`` is provided (the sliding-refresh path inside
    ``get_user_session``), the **original** ``iat`` is preserved so admin-side
    session-age analytics and any future "force re-auth every 24h regardless of
    activity" policy can compute session duration. ``exp`` always slides to
    ``time.time() + user_session_ttl_seconds``.
    """
    now = int(time.time())
    iat = now if iat is None else iat
    exp = now + settings.user_session_ttl_seconds
    payload = {
        "sub": str(conversation_id),
        "user_name": user_name,
        "iat": iat,
        "exp": exp,
    }
    token = jwt.encode(
        payload,
        settings.user_session_secret.get_secret_value(),
        algorithm="HS256",
    )
    return token, exp


def decode_user_session(token: str) -> UserSession:
    """Decode + validate a user-session JWT.

    Defense-in-depth (Phase 3 D-09 + 03-11 gap closure mirror):
    - ``algorithms=["HS256"]`` list-form: rejects alg=none + alg=RS256 confusion attacks.
    - ``options={"require": [...]}``: rejects tokens missing any of the 4 required claims.

    Raises:
        jwt.InvalidTokenError (or subclass: ExpiredSignatureError, InvalidSignatureError,
            MissingRequiredClaimError, InvalidAlgorithmError) on any signature/lifecycle/
            claim issue.
        ValueError on a malformed ``sub`` that's not a valid UUID. The dependency layer
            catches BOTH (gap closure 03-11 mandates the ValueError branch).
    """
    raw = jwt.decode(
        token,
        settings.user_session_secret.get_secret_value(),
        algorithms=["HS256"],
        options={"require": ["sub", "user_name", "iat", "exp"]},
    )
    return UserSession(
        conversation_id=uuid.UUID(raw["sub"]),  # raises ValueError on bad sub
        user_name=raw["user_name"],
        iat=raw["iat"],
        exp=raw["exp"],
    )


def set_user_session_cookie(response: Response, token: str) -> None:
    """Issue Set-Cookie with the locked attrs from D-04.

    Used by:
    - POST /api/chatkit/session (plan 04-08; initial cookie issuance, NO dep applied)
    - get_user_session (this module; sliding-TTL reissue on every successful chat hit)

    The ``Path=/api/chatkit`` attribute means the cookie does NOT bleed into
    ``/api/admin/*`` (Pitfall: cookie path bleed). The Set-Cookie path is exact-match
    by browsers — only requests whose URL starts with ``/api/chatkit`` will send this
    cookie.

    WR-01 — security register / Phase 7 deferral:

    - ``SameSite=Lax`` is intentional for Phase 4. ``Strict`` was rejected in this
      phase on the grounds that it might break the pre-chat → chat redirect, but
      that redirect is a same-origin GET so ``Strict`` *should* work. The
      definitive choice is deferred to Phase 7 wiring (when the FE actually
      exercises the redirect flow). Phase 7 MUST re-evaluate ``Strict`` here and
      flip the value once the redirect is verified to survive it.
    - ``domain=`` is intentionally NOT pinned in v1 — host-only cookie semantics
      (default) keep the dev surface predictable on localhost. Phase 7 / 8 forks
      that deploy on a parent domain (``api.example.com``) MUST decide whether
      to set ``domain=example.com`` (cross-subdomain auth share) or keep
      host-only. Sibling-host takeover risk on the parent domain is the open
      question this defers.
    - ``allow_credentials=True`` in CORS combined with ``SameSite=Lax`` makes a
      narrow CSRF surface possible on the chat endpoints. The mitigation owner
      is Phase 7 (CSRF token or Strict flip — pick one).
    """
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=settings.user_session_ttl_seconds,
        httponly=True,                                   # mandatory — XSS protection (T-04-04)
        secure=(settings.environment == "production"),   # HTTP-localhost dev; HTTPS prod
        samesite="lax",                                  # see module docstring rationale
        path="/api/chatkit",                             # scoped — does NOT bleed to admin
    )


async def get_user_session(
    request: Request,
    response: Response,
) -> UserSession:
    """FastAPI dep on the chatkit_protected_router (D-10 router-level pattern from Phase 3).

    Reads the cookie via ``request.cookies.get(COOKIE_NAME)``, decodes via PyJWT with
    the defense-in-depth posture, and on success reissues a fresh cookie before
    returning.

    Sliding TTL (D-04 / CHAT-04 / SC2): every successful invocation extends ``exp`` by
    ``settings.user_session_ttl_seconds``. Idle ≥1h → no successful invocation →
    cookie expires → next request returns 401 → FE re-prompts the name screen.

    Defensive catch (Phase 3 03-11 gap closure): ``(jwt.InvalidTokenError, ValueError)``
    — the ValueError branch handles malformed UUIDs in ``sub`` that PyJWT itself
    wouldn't flag.
    """
    token = request.cookies.get(COOKIE_NAME)
    if token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    try:
        user_session = decode_user_session(token)
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED) from None

    # Sliding refresh — issue a fresh cookie on every successful invocation.
    # WR-02: preserve the ORIGINAL ``iat`` so session-age analytics work and a
    # future "max session age regardless of activity" policy is enforceable.
    # Only ``exp`` slides; ``iat`` stays pinned to the original session start.
    new_token, _new_exp = encode_user_session(
        user_session.conversation_id,
        user_session.user_name,
        iat=user_session.iat,
    )
    set_user_session_cookie(response, new_token)

    return user_session


# Type alias for routers — mirrors AdminDep style from app/auth/dependencies.py
UserSessionDep = Annotated[UserSession, Depends(get_user_session)]
