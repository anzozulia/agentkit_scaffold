"""Phase 4 ChatKit API routers — D-19 LOCKED self-hosted cookie-only.

Two sibling routers under ``/api/chatkit``:

- ``chatkit_session_router`` (NO cookie dep — issues the cookie at /session)

  - POST /session — validates {user_name}, INSERTs Conversation, sets cookie,
                    returns {conversation_id} (NO opaque-token field per D-19)

- ``chatkit_protected_router`` (router-level Depends(get_user_session) — sliding-TTL
   cookie reissue fires automatically on every successful invocation per D-04)

  - POST  ""                                       — ChatKit protocol endpoint
  - POST/PUT /attachments/{attachment_id}/upload   — accept multipart or raw bytes
  - GET  /attachments/{attachment_id}/content      — D-17 per-conv auth via read_file

There is NO separate refresh endpoint per D-19 LOCKED. The sliding-TTL cookie
reissue inside ``get_user_session`` IS the refresh mechanism. The frontend
(Phase 7) uses ``useChatKit({ api: { url, domainKey, fetch: customFetch } })``
with no callback that requests an opaque short-lived token.

There is NO call to the OpenAI-hosted ChatKit ``session`` factory anywhere — D-19
LOCKED; self-hosted ChatKit. The cookie is the only credential.

Mounted in ``app/main.py`` (plan 04-09)::

    app.include_router(chatkit_session_router, prefix="/api")     # POST /api/chatkit/session
    app.include_router(chatkit_protected_router, prefix="/api")   # all the rest

Pitfall #2 + D-19 anti-patterns to AVOID (Phase 4 grep gates enforce these — do
NOT re-introduce them, even in prose):

- A Conversation-flavored service class wrapping ``server.process()``.
- An ``IChatKit``-style gateway interface "for testability".
- An OpenAI-hosted token-mint call inside POST /session.
- A separate refresh endpoint (sliding cookie IS the refresh).
- An opaque short-lived token field on the response body.
- A FE-side callback that fetches an opaque short-lived token (Phase 7 concern).
"""
from __future__ import annotations

import uuid
from typing import Annotated, Any
from urllib.parse import quote

import httpx
from chatkit.server import StreamingResult
from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select

from app.auth.user_session import (
    UserSessionDep,
    encode_user_session,
    get_user_session,
    set_user_session_cookie,
)
from app.chatkit.context import AgentKitContext
from app.db import SessionDep
from app.obs.metrics import conversations_total
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.conversation import Conversation

# ---------------------------------------------------------------------------
# Pydantic v2 schemas (extra='forbid' per Phase 3 admin convention)
# ---------------------------------------------------------------------------


class SessionCreateRequest(BaseModel):
    """POST /api/chatkit/session body — D-02 + D-19.

    StringConstraints enforces:

    - min_length=1 (after strip): empty / whitespace-only -> 422
    - max_length=255 (after strip): oversize -> 422
    - strip_whitespace=True: leading/trailing whitespace stripped before length check
    """

    model_config = ConfigDict(extra="forbid")

    user_name: Annotated[
        str,
        StringConstraints(min_length=1, max_length=255, strip_whitespace=True),
    ]


class SessionCreateResponse(BaseModel):
    """POST /api/chatkit/session 200 response — D-19 LOCKED.

    Returns conversation_id ONLY. No opaque short-lived token, no openai-issued
    credential — the Set-Cookie header is the only credential.
    """

    model_config = ConfigDict(extra="forbid")

    conversation_id: str


# ---------------------------------------------------------------------------
# Router declarations — sibling-mount pattern (RESEARCH §3.2)
# ---------------------------------------------------------------------------

# /session is intentionally on its own router so /api/chatkit/session does NOT
# require the cookie (this endpoint ISSUES the cookie). Mirrors Phase 3's
# public_router(/login) shape from app/api/admin/auth.py.
# IN-03: tags differ from chatkit_protected_router so OpenAPI / docs tooling
# don't collapse the two routers into a single ambiguous group.
chatkit_session_router = APIRouter(prefix="/chatkit", tags=["chatkit-session"])

# /chatkit, /chatkit/attachments/* get the get_user_session dep applied at
# router level (mirrors Phase 3 admin's authenticated_router pattern from
# app/api/admin/__init__.py L29-30). The dep ALSO reissues the sliding-TTL
# cookie on every successful invocation (D-04 / CHAT-04 — the de facto
# refresh mechanism).
chatkit_protected_router = APIRouter(
    prefix="/chatkit",
    tags=["chatkit-protected"],
    dependencies=[Depends(get_user_session)],
)


# ---------------------------------------------------------------------------
# POST /api/chatkit/session — CHAT-03 + D-19 LOCKED (self-hosted, cookie-only)
# ---------------------------------------------------------------------------


@chatkit_session_router.post("/session", response_model=SessionCreateResponse)
async def create_session(
    body: SessionCreateRequest,
    response: Response,
    request: Request,
    session: SessionDep,
) -> SessionCreateResponse:
    """Atomic session creation — D-02 (with D-19 reconciliation + Phase 7.3 D-07 + D-15).

    Steps (NO call to the OpenAI-hosted ChatKit session factory — D-19 LOCKED):

    1. Validate body (Pydantic auto — 422 on missing/empty/oversize/extra).
    2. Phase 7.3 D-01: call CRM POST /customers/lookup synchronously. On
       httpx.HTTPError (CRM down, network fail, non-2xx status) raise 503 per
       D-07 — the pre-chat name screen surfaces the retry UI. The Conversation
       INSERT is NOT attempted in the error path (no partial state).
    3. INSERT Conversation row with customer_id + is_new_customer populated
       from the lookup response (D-15 LOCKED NOT NULL).
    4. encode_user_session(conversation_id, user_name) -> JWT string.
    5. Issue Set-Cookie via the user-session helper with HttpOnly +
       SameSite=Lax + Path=/api/chatkit + Secure-when-prod.
    6. Return {conversation_id: str(uuid)} — body shape per D-19.

    The validated ``body.user_name`` has already been strip_whitespace'd by
    Pydantic v2 StringConstraints; defensively re-strip for paranoia (does
    nothing for already-stripped strings).
    """
    user_name = body.user_name.strip()
    # Defensive — Pydantic StringConstraints already enforces this, but a
    # commercial fork might disable validation; the runtime check is cheap.
    if not user_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="user_name must be non-empty after strip",
        )

    # Phase 7.3 D-01 / D-07: synchronous CRM lookup-or-create. Raises 503 on any
    # transport-level failure so the user can retry from the pre-chat screen.
    #
    # BL-01: also catch contract-violation exception classes (KeyError, TypeError,
    # ValueError — note: json.JSONDecodeError IS a ValueError subclass, so it is
    # covered) raised after a successful HTTP response: malformed JSON body,
    # missing nested keys (``lookup["customer"]["id"]``), non-dict ``customer``
    # value (TypeError on subscript), or invalid UUID strings (ValueError from
    # uuid.UUID). Without this, D-07's locked "503 + retry" contract breaks and
    # the pre-chat screen surfaces a generic 500.
    crm_client = request.app.state.crm_client
    try:
        lookup = await crm_client.lookup_customer(user_name)
        customer_id = uuid.UUID(lookup["customer"]["id"])
        is_new_customer = bool(lookup["created"])
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity service unavailable; retry",
        ) from exc

    # 3. INSERT Conversation. id auto-generates as UUID v4 via mapped_column default.
    conversation = Conversation(
        user_name=user_name,
        customer_id=customer_id,
        is_new_customer=is_new_customer,
    )
    session.add(conversation)
    await session.flush()  # populate conversation.id; SessionDep async-gen commits at request end
    conversations_total.inc()  # CHAT-03 — Phase 5 wires this (RESEARCH Open Question #5)

    # 4. + 5. Encode JWT + set Set-Cookie (HttpOnly + SameSite=Lax + Path=/api/chatkit)
    token, _exp = encode_user_session(conversation.id, user_name)
    set_user_session_cookie(response, token)

    # 6. Return {conversation_id} ONLY — D-19 LOCKED self-hosted.
    return SessionCreateResponse(conversation_id=str(conversation.id))


# ---------------------------------------------------------------------------
# POST /api/chatkit — CHAT-01 endpoint side (the SDK subclass is plan 04-07)
# ---------------------------------------------------------------------------


@chatkit_protected_router.post("")
async def chatkit_endpoint(
    request: Request,
    user_session: UserSessionDep,
    session: SessionDep,
) -> Response:
    """ChatKit protocol endpoint — delegates to AgentKitServer.process().

    The cookie is verified by the router-level cookie dep — this handler
    receives ``user_session: UserSessionDep`` for the decoded payload (the dep
    also reissued the sliding cookie before this handler ran).

    The chatkit-python framework dispatches the parsed protocol message to
    AgentKitServer.respond() (plan 04-07), which streams Agent output via
    chatkit.agents.stream_agent_response — the SC5-load-bearing helper that
    calls Store.add_thread_item exactly once per finalized ThreadItem.

    Returns:
        StreamingResponse(text/event-stream) for streaming results;
        Response(application/json) for non-streaming results.
    """
    # Local import — keeps the module-import graph clean of any chatkit/server
    # dependency at module load time, even though the cycle is benign.
    from app.chatkit.server import AgentKitServer

    server: AgentKitServer = request.app.state.chatkit_server

    payload = await request.body()
    # Phase 7.3: per-request customer_id read from Conversation.
    # ADR 0001: filter by org_id even though single-tenant. The cookie dep
    # has already verified user_session.conversation_id; the customer_id
    # is guaranteed by the NOT NULL column added in the Phase 7.3 migration.
    customer_id_row = await session.execute(
        select(Conversation.customer_id).where(
            Conversation.id == user_session.conversation_id,
            Conversation.org_id == SINGLE_TENANT_ORG_ID,
        ),
    )
    customer_id = customer_id_row.scalar_one()

    context = AgentKitContext(
        request=request,
        db_session=session,
        user_session=user_session,
        customer_id=customer_id,                    # NEW Phase 7.3
        bus=request.app.state.bus,                  # NEW Plan 05-08 D-19
        crm=request.app.state.crm_client,           # NEW Plan 05-08 D-19
    )

    result = await server.process(payload, context)

    if isinstance(result, StreamingResult):
        return StreamingResponse(result, media_type="text/event-stream")
    if hasattr(result, "json"):
        return Response(content=result.json, media_type="application/json")
    # WR-08: chatkit-python's process() returns either a StreamingResult or
    # an object with a .json attribute today. Anything else is a contract
    # break (e.g. a future SDK version introducing a third return shape) —
    # fail loud rather than risk a silent jsonable_encoder pass that leaks
    # internal state. The previous JSONResponse(content=result) fallback is
    # gone; if you see this RuntimeError after a chatkit-python upgrade,
    # update the shape handling here.
    raise RuntimeError(
        f"unexpected chatkit-server result shape: {type(result).__name__}",
    )


# ---------------------------------------------------------------------------
# POST/PUT /api/chatkit/attachments/{id}/upload — CHAT-05 endpoint side
# ---------------------------------------------------------------------------


@chatkit_protected_router.api_route(
    "/attachments/{attachment_id}/upload",
    methods=["POST", "PUT"],
    name="upload_attachment",
)
async def upload_attachment(
    attachment_id: Annotated[str, Path(pattern=r"^att_[a-f0-9]{32}$")],
    request: Request,
    user_session: UserSessionDep,
    session: SessionDep,
) -> dict[str, Any]:
    """Two-phase upload step 2 — accept bytes, delegate to AttachmentStoreImpl.write_file.

    Mirrors customer-support sample lines 44-72 (RESEARCH §7.3). Accepts both
    ``multipart/form-data`` (form 'file' field) and raw ``request.body()`` bytes;
    the FE picks the strategy via ChatKit's uploadStrategy config.

    AttachmentStoreImpl.write_file (plan 04-06) fires the 4 reject paths:

    - Empty payload -> 400.
    - len(data) > settings.max_attachment_bytes -> 413.
    - filetype.guess(head) is None -> 415 (unrecognized).
    - guess.mime not in ALLOWED_MIME -> 415 (allowlist miss).
    - claimed_mime != sniffed_mime -> 415 (mismatch — exercised here via the
      two-phase create -> write round-trip with chatkit-python's pending state).

    Route name='upload_attachment' so AttachmentStoreImpl.create_attachment can
    build the upload URL via ``context.request.url_for("upload_attachment", attachment_id=...)``.
    """
    from app.chatkit.attachments import AttachmentStoreImpl
    from app.chatkit.server import AgentKitServer

    server: AgentKitServer = request.app.state.chatkit_server
    # Narrow ChatKitServer.attachment_store (typed as Optional on the SDK base
    # class) to our concrete subclass so mypy resolves the custom write_file
    # method that's not on the AttachmentStore ABC.
    # IN-01: replace ``assert isinstance`` with explicit check + raise so the
    # narrow survives ``python -O`` (which strips asserts but leaves mypy
    # narrowing — duck-typing would mask a misconfigured store at runtime).
    attachment_store = server.attachment_store
    if not isinstance(attachment_store, AttachmentStoreImpl):
        raise RuntimeError(
            "attachment_store misconfigured — expected AttachmentStoreImpl",
        )

    content_type = request.headers.get("content-type", "").lower()
    data: bytes
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        file = form.get("file")
        if file is None or not hasattr(file, "read"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Multipart uploads must include a 'file' field.",
            )
        data = await file.read()
    else:
        data = await request.body()

    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Attachment payload is required.",
        )

    # Phase 7.3: per-request customer_id read from Conversation.
    # ADR 0001: filter by org_id even though single-tenant. The cookie dep
    # has already verified user_session.conversation_id; the customer_id
    # is guaranteed by the NOT NULL column added in the Phase 7.3 migration.
    customer_id_row = await session.execute(
        select(Conversation.customer_id).where(
            Conversation.id == user_session.conversation_id,
            Conversation.org_id == SINGLE_TENANT_ORG_ID,
        ),
    )
    customer_id = customer_id_row.scalar_one()

    context = AgentKitContext(
        request=request,
        db_session=session,
        user_session=user_session,
        customer_id=customer_id,                    # NEW Phase 7.3
        bus=request.app.state.bus,                  # NEW Plan 05-08 D-19
        crm=request.app.state.crm_client,           # NEW Plan 05-08 D-19
    )
    attachment = await attachment_store.write_file(
        attachment_id, data, context,
    )
    dumped: dict[str, Any] = attachment.model_dump()
    return dumped


# ---------------------------------------------------------------------------
# GET /api/chatkit/attachments/{id}/content — CHAT-05 + D-17 per-conv auth
# ---------------------------------------------------------------------------


@chatkit_protected_router.get(
    "/attachments/{attachment_id}/content",
    name="download_attachment",
)
async def download_attachment(
    attachment_id: Annotated[str, Path(pattern=r"^att_[a-f0-9]{32}$")],
    request: Request,
    user_session: UserSessionDep,
    session: SessionDep,
) -> Response:
    """Serve attachment bytes — D-17 per-conversation auth via AttachmentStoreImpl.read_file.

    AttachmentStoreImpl.read_file (plan 04-06) checks ``instance.conversation_id ==
    context.user_session.conversation_id`` and raises 403 on mismatch.
    Defense-in-depth: the cookie dep on the router already verified the user is
    authenticated; this row-level check ensures user A can't load user B's
    attachment via a guessed ID.

    Headers (D-17):

    - 5min FE-side cache, private because per-user (browser must NOT share
      across users) — see the literal Cache-Control header below.
    - Content-Disposition: ``inline`` — render in-FE, not download.
    """
    from app.chatkit.attachments import AttachmentStoreImpl
    from app.chatkit.server import AgentKitServer

    server: AgentKitServer = request.app.state.chatkit_server
    # Narrow ChatKitServer.attachment_store (typed as Optional on the SDK base
    # class) to our concrete subclass so mypy resolves the custom read_file
    # method that's not on the AttachmentStore ABC.
    # IN-01: see upload_attachment above — same rationale (no ``-O`` stripping).
    attachment_store = server.attachment_store
    if not isinstance(attachment_store, AttachmentStoreImpl):
        raise RuntimeError(
            "attachment_store misconfigured — expected AttachmentStoreImpl",
        )

    # Phase 7.3: per-request customer_id read from Conversation.
    # ADR 0001: filter by org_id even though single-tenant. The cookie dep
    # has already verified user_session.conversation_id; the customer_id
    # is guaranteed by the NOT NULL column added in the Phase 7.3 migration.
    customer_id_row = await session.execute(
        select(Conversation.customer_id).where(
            Conversation.id == user_session.conversation_id,
            Conversation.org_id == SINGLE_TENANT_ORG_ID,
        ),
    )
    customer_id = customer_id_row.scalar_one()

    context = AgentKitContext(
        request=request,
        db_session=session,
        user_session=user_session,
        customer_id=customer_id,                    # NEW Phase 7.3
        bus=request.app.state.bus,                  # NEW Plan 05-08 D-19
        crm=request.app.state.crm_client,           # NEW Plan 05-08 D-19
    )
    attachment, data = await attachment_store.read_file(
        attachment_id, context,
    )
    # CR-01 fix: RFC 6266 Content-Disposition encoding. ``attachment.name`` is
    # client-supplied at create-attachment time and stored verbatim in
    # ``chatkit_attachments.filename``; naive f-string interpolation enables
    # quote injection (``a";attachment;x="b``), CRLF response-splitting, and
    # corrupts non-ASCII filenames. Using ``filename*=UTF-8''<percent-encoded>``
    # is the RFC-compliant form for Unicode and neutralises CR/LF/quote/backslash.
    safe_name = quote(attachment.name, safe="")
    return Response(
        content=data,
        media_type=attachment.mime_type,
        headers={
            "Cache-Control": "private, max-age=300",
            "Content-Disposition": f"inline; filename*=UTF-8''{safe_name}",
        },
    )


__all__ = [
    "SessionCreateRequest",
    "SessionCreateResponse",
    "chatkit_protected_router",
    "chatkit_session_router",
]
