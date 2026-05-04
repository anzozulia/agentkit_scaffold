"""WebSocket subprotocol JWT auth helper — Phase 6 D-46 / WS-02 / AUTH-05.

Browsers can't set Authorization on WebSocket open. The standard workaround:
client passes the JWT as a subprotocol via:

    new WebSocket("ws://.../api/admin/ws/conversations/{id}", ["Bearer.<jwt>"])

Server reads scope['subprotocols'], parses Bearer.<jwt>, validates, and on
accept() echoes back the EXACT subprotocol string (RFC 6455 §4.2.2 — browsers
reject otherwise per Pitfall A).

Defense-in-depth mirrors Phase 3 D-09 + 03-11 gap closure: HS256 list defense,
required claims via decode_token(...), catches both jwt.InvalidTokenError AND
ValueError on uuid.UUID parse.

Caller pattern:
    try:
        admin, bearer = await authenticate_ws(websocket, session)
    except WSAuthError as e:
        await websocket.close(code=1008, reason=str(e))
        return
    await websocket.accept(subprotocol=bearer)
"""
from __future__ import annotations

import uuid

import jwt
from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import decode_token
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.admin_user import AdminUser


class WSAuthError(Exception):
    """Raised when WS handshake fails auth.

    Caller closes the socket with code=1008 (policy violation). Message is
    safe-to-expose ('missing bearer subprotocol' / 'invalid token' / 'unknown
    admin') — no PII or secrets in the reason string.
    """


def _extract_bearer(websocket: WebSocket) -> str | None:
    """Find the first Bearer.<jwt> entry in scope['subprotocols'].

    Starlette parses the Sec-WebSocket-Protocol header into scope['subprotocols']
    as a list[str]; manual CSV parsing is error-prone (commas in token names,
    whitespace) and the scope is the canonical accessor.
    """
    for proto in websocket.scope.get("subprotocols", []):
        if proto.startswith("Bearer."):
            return proto
    return None


async def authenticate_ws(
    websocket: WebSocket,
    session: AsyncSession,
) -> tuple[AdminUser, str]:
    """Resolve the admin from the subprotocol bearer or raise WSAuthError.

    Returns (admin, subprotocol_to_echo). Caller MUST:
        await websocket.accept(subprotocol=subprotocol_to_echo)

    so the browser sees the negotiated subprotocol (RFC 6455 §4.2.2 — must
    echo the EXACT string the client offered, NOT just 'Bearer').

    Raises:
        WSAuthError: missing/malformed/invalid token, expired token, or no
                     matching admin row. Caller closes 1008 with str(e) as
                     reason.
    """
    bearer = _extract_bearer(websocket)
    if bearer is None:
        raise WSAuthError("missing bearer subprotocol")
    token = bearer.removeprefix("Bearer.")
    try:
        payload = decode_token(token)
        admin_uuid = uuid.UUID(payload.sub)
    except (jwt.InvalidTokenError, ValueError) as e:
        raise WSAuthError("invalid token") from e
    # BL-03: filter on org_id even though admin_uuid collisions across orgs
    # are statistically zero in v1 — ADR 0001 mandates org_id on every
    # SELECT so a future multi-tenant fork doesn't have to retrofit this
    # filter on the fastest-changing security path. AdminUser has the
    # org_id column shipped by Phase 3 D-08.
    admin = (
        await session.execute(
            select(AdminUser).where(
                AdminUser.id == admin_uuid,
                AdminUser.org_id == SINGLE_TENANT_ORG_ID,
            ),
        )
    ).scalar_one_or_none()
    if admin is None:
        raise WSAuthError("unknown admin")
    return admin, bearer  # echo back the EXACT string the browser sent
