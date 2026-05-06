"""Unit tests for AttachmentStoreImpl (CHAT-05) — 4 reject paths + accept + cross-conv auth.

Tests construct ``AttachmentStoreImpl`` directly and invoke its methods (NOT via HTTP)
so they don't depend on plan 04-08's chatkit router. The HTTP-level integration tests
land in plan 04-08 (test_chatkit_session.py + test_chatkit_endpoint_smoke.py).

Per CONTEXT.md D-13 + VALIDATION.md "Wave 0 Requirements":

- 4 reject paths covered:

  - Reject 1 (oversize) -> ``test_oversize_rejected_413``
  - Reject 2 (unrecognized format) -> ``test_unrecognized_format_rejected_415``
  - Reject 3 (allowlist miss) -> ``test_allowlist_miss_rejected_415``
  - Reject 4 (claim-vs-sniff mismatch) -> ``test_claim_vs_sniff_mismatch_rejected_415``

- 1 accept path -> ``test_valid_png_accepted_and_row_inserted`` (uses tmp_path
  monkeypatched as ATTACHMENT_DIR so the test doesn't depend on the real
  ``/app/runtime_attachments`` volume — plan 04-09 wires that mount).
- 1 cross-conversation auth (D-17 / T-04-05) -> ``test_read_file_rejects_cross_conversation_403``
- Bonus hardening: ``test_empty_payload_rejected_400`` (Pitfall: filetype.guess
  on empty bytes returns None; we want a distinct status code for empty vs garbage).

Strategy:

- Byte fixtures from ``services/backend/tests/fixtures/attachments/`` for the valid PNG.
- Generate oversize bytes inline (``bytes(settings.max_attachment_bytes + 1)``).
- Generate fake .exe (MZ header) inline — filetype recognizes it as
  ``application/x-msdownload``, NOT in our allowlist.
- INSERT a Conversation row before each test so the chatkit_attachments FK
  constraint passes.
"""
from __future__ import annotations

import uuid
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import Request

from app.auth.user_session import UserSession
from app.chatkit.attachments import (
    ALLOWED_MIME,
    ATTACHMENT_DIR,
    SNIFF_BUFFER_BYTES,
    AttachmentStoreImpl,
)
from app.chatkit.context import AgentKitContext
from app.crm.client import CrmClient
from app.persistence.models.chatkit_attachment import ChatKitAttachment
from app.persistence.models.conversation import Conversation
from app.pubsub.bus import ConversationBus
from app.settings import settings

FIXTURES = Path(__file__).parent / "fixtures" / "attachments"


# ---------------------------------------------------------------------------
# Locked-value asserts (sanity check — these must not drift from D-05/D-07/D-08)
# ---------------------------------------------------------------------------

def test_module_constants_match_locks() -> None:
    """ATTACHMENT_DIR / ALLOWED_MIME / SNIFF_BUFFER_BYTES match D-05/D-07/D-08."""
    assert str(ATTACHMENT_DIR) == "/app/runtime_attachments"
    assert ALLOWED_MIME == frozenset({
        "image/png", "image/jpeg", "image/webp", "application/pdf",
    })
    assert SNIFF_BUFFER_BYTES == 262


# ---------------------------------------------------------------------------
# Helpers — synthetic AgentKitContext
# ---------------------------------------------------------------------------

def _make_user_session(conversation_id: uuid.UUID, user_name: str = "Alice") -> UserSession:
    """Build a UserSession dataclass instance — bypasses JWT roundtrip."""
    return UserSession(
        conversation_id=conversation_id,
        user_name=user_name,
        iat=0,
        exp=2_000_000_000,
    )


def _make_request() -> Request:
    """Minimal Starlette Request — used by create_attachment for url_for."""
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "path": "/api/chatkit/attachments/test/upload",
        "raw_path": b"/api/chatkit/attachments/test/upload",
        "headers": [],
        "query_string": b"",
        "scheme": "http",
        "server": ("test", 8000),
        "client": ("test", 0),
        "root_path": "",
        "app": None,
    }
    return Request(scope)


@pytest_asyncio.fixture
async def conversation(session: AsyncSession) -> Conversation:
    """INSERT a Conversation row so chatkit_attachments FK constraint passes."""
    conv = Conversation(user_name="Alice", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    session.add(conv)
    await session.commit()
    await session.refresh(conv)
    return conv


@pytest.fixture
def attachment_store() -> AttachmentStoreImpl:
    """A fresh AttachmentStoreImpl. _pending_claims starts empty."""
    return AttachmentStoreImpl()


# ---------------------------------------------------------------------------
# Reject path 1: oversize (413)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_oversize_rejected_413(
    session: AsyncSession,
    conversation: Conversation,
    attachment_store: AttachmentStoreImpl,
) -> None:
    """25MB + 1 byte -> 413; no chatkit_attachments row inserted."""
    ctx = AgentKitContext(
        request=_make_request(),
        db_session=session,
        user_session=_make_user_session(conversation.id),
        bus=ConversationBus(),
        crm=CrmClient(http=httpx.AsyncClient()),
        customer_id=uuid.uuid4(),
    )
    oversize_data = bytes(settings.max_attachment_bytes + 1)
    with pytest.raises(HTTPException) as exc_info:
        await attachment_store.write_file(
            "att_oversize_test", oversize_data, ctx,
        )
    assert exc_info.value.status_code == 413

    # No row inserted.
    result = await session.execute(
        select(ChatKitAttachment).where(
            ChatKitAttachment.id == "att_oversize_test",
        ),
    )
    assert result.scalar_one_or_none() is None


# ---------------------------------------------------------------------------
# Reject path 2: unrecognized format (415, filetype.guess returns None)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_unrecognized_format_rejected_415(
    session: AsyncSession,
    conversation: Conversation,
    attachment_store: AttachmentStoreImpl,
) -> None:
    """Garbage bytes -> filetype.guess returns None -> 415."""
    ctx = AgentKitContext(
        request=_make_request(),
        db_session=session,
        user_session=_make_user_session(conversation.id),
        bus=ConversationBus(),
        crm=CrmClient(http=httpx.AsyncClient()),
        customer_id=uuid.uuid4(),
    )
    garbage = b"NOT_A_VALID_FILE_FORMAT_AT_ALL_JUST_PLAIN_TEXT" + b"x" * 300
    with pytest.raises(HTTPException) as exc_info:
        await attachment_store.write_file("att_unrec_test", garbage, ctx)
    assert exc_info.value.status_code == 415

    result = await session.execute(
        select(ChatKitAttachment).where(
            ChatKitAttachment.id == "att_unrec_test",
        ),
    )
    assert result.scalar_one_or_none() is None


# ---------------------------------------------------------------------------
# Reject path 3: allowlist miss (415)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_allowlist_miss_rejected_415(
    session: AsyncSession,
    conversation: Conversation,
    attachment_store: AttachmentStoreImpl,
) -> None:
    """.exe bytes (recognized as application/x-msdownload, NOT in allowlist) -> 415."""
    ctx = AgentKitContext(
        request=_make_request(),
        db_session=session,
        user_session=_make_user_session(conversation.id),
        bus=ConversationBus(),
        crm=CrmClient(http=httpx.AsyncClient()),
        customer_id=uuid.uuid4(),
    )
    # MZ header (Windows PE/EXE signature; filetype.guess returns
    # Type(mime="application/x-msdownload")).
    exe_bytes = (
        b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff\x00\x00"
        + b"\x00" * 300
    )
    with pytest.raises(HTTPException) as exc_info:
        await attachment_store.write_file("att_exe_test", exe_bytes, ctx)
    assert exc_info.value.status_code == 415

    detail = str(exc_info.value.detail)
    assert "allowlist" in detail.lower() or "not in" in detail.lower(), (
        f"unexpected 415 detail: {detail!r}"
    )

    result = await session.execute(
        select(ChatKitAttachment).where(
            ChatKitAttachment.id == "att_exe_test",
        ),
    )
    assert result.scalar_one_or_none() is None


# ---------------------------------------------------------------------------
# Reject path 4: claim-vs-sniff mismatch (415, Pitfall #10)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_claim_vs_sniff_mismatch_rejected_415(
    session: AsyncSession,
    conversation: Conversation,
    attachment_store: AttachmentStoreImpl,
) -> None:
    """Client claims image/jpeg but uploads PNG bytes -> 415 mismatch.

    Exercises Reject 4 by populating the pending claim manually (mirrors what
    chatkit-python's framework does when create_attachment runs through
    process()). Bypassing create_attachment here keeps the test independent of
    the FastAPI url_for -> route plumbing (plan 04-08).
    """
    # Stash a CLAIM of image/jpeg under att_id "att_mismatch_test".
    # WR-04: _pending_claims now stores (timestamp, _PendingClaim) tuples so
    # the TTL-based GC can evict stale entries; mirror that shape here.
    import time

    from app.chatkit.attachments import _PendingClaim
    attachment_store._pending_claims["att_mismatch_test"] = (
        time.monotonic(),
        _PendingClaim(
            name="lying_filename.jpg",
            mime_type="image/jpeg",
            size=67,
        ),
    )
    ctx = AgentKitContext(
        request=_make_request(),
        db_session=session,
        user_session=_make_user_session(conversation.id),
        bus=ConversationBus(),
        crm=CrmClient(http=httpx.AsyncClient()),
        customer_id=uuid.uuid4(),
    )

    # Upload actual PNG bytes — sniff returns image/png, claim says image/jpeg.
    png_bytes = (FIXTURES / "valid.png").read_bytes()
    with pytest.raises(HTTPException) as exc_info:
        await attachment_store.write_file(
            "att_mismatch_test", png_bytes, ctx,
        )
    assert exc_info.value.status_code == 415

    detail = str(exc_info.value.detail).lower()
    assert "match" in detail or "mismatch" in detail, (
        f"expected mismatch wording in 415 detail; got: {exc_info.value.detail!r}"
    )

    # No row inserted.
    result = await session.execute(
        select(ChatKitAttachment).where(
            ChatKitAttachment.id == "att_mismatch_test",
        ),
    )
    assert result.scalar_one_or_none() is None

    # Pending claim consumed exactly once.
    assert "att_mismatch_test" not in attachment_store._pending_claims


# ---------------------------------------------------------------------------
# Bonus hardening: empty payload -> 400
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_empty_payload_rejected_400(
    session: AsyncSession,
    conversation: Conversation,
    attachment_store: AttachmentStoreImpl,
) -> None:
    """Empty bytes -> 400 (distinct from 415 unrecognized for caller clarity)."""
    ctx = AgentKitContext(
        request=_make_request(),
        db_session=session,
        user_session=_make_user_session(conversation.id),
        bus=ConversationBus(),
        crm=CrmClient(http=httpx.AsyncClient()),
        customer_id=uuid.uuid4(),
    )
    with pytest.raises(HTTPException) as exc_info:
        await attachment_store.write_file("att_empty_test", b"", ctx)
    assert exc_info.value.status_code == 400


# ---------------------------------------------------------------------------
# Accept path: valid PNG -> Attachment + chatkit_attachments row inserted
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_valid_png_accepted_and_row_inserted(
    session: AsyncSession,
    conversation: Conversation,
    attachment_store: AttachmentStoreImpl,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Valid PNG bytes -> write_file returns Attachment + row inserted.

    Monkeypatches ATTACHMENT_DIR to ``tmp_path`` so the test doesn't depend on
    /app/runtime_attachments existing (plan 04-09 wires the real volume mount).
    """
    monkeypatch.setattr(
        "app.chatkit.attachments.ATTACHMENT_DIR", tmp_path,
    )
    png_bytes = (FIXTURES / "valid.png").read_bytes()
    ctx = AgentKitContext(
        request=_make_request(),
        db_session=session,
        user_session=_make_user_session(conversation.id),
        bus=ConversationBus(),
        crm=CrmClient(http=httpx.AsyncClient()),
        customer_id=uuid.uuid4(),
    )

    attachment = await attachment_store.write_file(
        "att_valid_png_test", png_bytes, ctx,
    )

    # Returned Attachment shape (FileAttachment).
    assert attachment.id == "att_valid_png_test"
    assert attachment.mime_type == "image/png"

    # chatkit_attachments row inserted with right typed columns.
    result = await session.execute(
        select(ChatKitAttachment).where(
            ChatKitAttachment.id == "att_valid_png_test",
        ),
    )
    row = result.scalar_one()
    assert row.sniffed_mime == "image/png"
    assert row.size_bytes == len(png_bytes)
    assert row.conversation_id == conversation.id
    # claimed_mime defaults to sniffed when create_attachment was bypassed (test
    # path); Reject 4 separately verifies the claim-vs-sniff cross-check.
    assert row.claimed_mime == "image/png"

    # On-disk file present at tmp_path.
    on_disk = list(tmp_path.glob("att_valid_png_test.*"))
    assert len(on_disk) == 1
    assert on_disk[0].read_bytes() == png_bytes


# ---------------------------------------------------------------------------
# D-17: Cross-conversation auth on read_file -> 403
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_read_file_rejects_cross_conversation_403(
    session: AsyncSession,
    attachment_store: AttachmentStoreImpl,
) -> None:
    """User B reads attachment from User A's conversation -> 403 (T-04-05)."""
    # Two distinct conversations.
    conv_a = Conversation(user_name="Alice", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    conv_b = Conversation(user_name="Bob", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    session.add_all([conv_a, conv_b])
    await session.commit()
    await session.refresh(conv_a)
    await session.refresh(conv_b)

    # INSERT a chatkit_attachments row OWNED BY conv_a.
    attachment_id = "att_cross_conv_test"
    att_row = ChatKitAttachment(
        id=attachment_id,
        conversation_id=conv_a.id,
        filename="alice_secret.png",
        sniffed_mime="image/png",
        claimed_mime="image/png",
        size_bytes=100,
    )
    session.add(att_row)
    await session.commit()

    # Bob's request context — different conversation_id than the attachment's.
    ctx_bob = AgentKitContext(
        request=_make_request(),
        db_session=session,
        user_session=_make_user_session(conv_b.id, user_name="Bob"),
        bus=ConversationBus(),
        crm=CrmClient(http=httpx.AsyncClient()),
        customer_id=uuid.uuid4(),
    )

    # Bob tries to read Alice's attachment -> 403.
    with pytest.raises(HTTPException) as exc_info:
        await attachment_store.read_file(attachment_id, ctx_bob)
    assert exc_info.value.status_code == 403
    detail = str(exc_info.value.detail).lower()
    assert "cross-conversation" in detail or "denied" in detail, (
        f"expected cross-conversation marker in 403 detail; "
        f"got: {exc_info.value.detail!r}"
    )
