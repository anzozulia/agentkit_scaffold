"""ChatKitAttachment — Phase 4 D-06 (separated from chatkit_threads/items).

Owned by Phase 4. Phase 3 explicitly deferred this table (Phase 3 D-08).

Schema rationale:
- **STRING PK** (id): ChatKit-issued attachment ID strings (e.g. "att_..."), NOT UUIDs.
  Mirrors chatkit_threads/items shape — ChatKit external identifiers are strings.
- **conversation_id FK**: every attachment belongs to exactly one conversation; D-17
  per-conversation auth check on /api/chatkit/attachments/{id}/content uses this FK.
- **sniffed_mime + claimed_mime as separate columns**: admin observability (Phase 6)
  can compare client-claimed vs server-sniffed MIME for forensic / abuse-detection use.
  A mismatch always rejects upload (415); the row is only inserted on the accept path,
  so in practice these columns are equal. Keeping both is forward-compat for relaxed
  validation modes a commercial fork might want (e.g. "log mismatches but accept").
- **BigInteger size_bytes**: 25MB cap fits in Integer (2**31 ~ 2.1GB) but BigInteger
  provides headroom for forks that raise the cap. RESEARCH 17 + PATTERNS L518 lock this.
- **NO data: JSONB column**: this table carries normalised typed metadata, NOT a JSONB
  blob. ChatKit's `Attachment` Pydantic type is recoverable from the columns + the
  on-disk bytes (D-05 local Docker volume).
- **org_id with SINGLE_TENANT_ORG_ID default**: ADR 0001; commercial forks layering
  multi-tenancy don't need a rip-and-replace migration.
- **Composite index (org_id, id)**: ADR 0001 standard pattern; mirrors chatkit_threads
  and chatkit_items.

Phase 4 PgChatKitStore writes via save_attachment / load_attachment / delete_attachment.
Phase 4 AttachmentStoreImpl writes the row from inside write_file (D-07 sniff pipeline).
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.base import SINGLE_TENANT_ORG_ID, Base


class ChatKitAttachment(Base):
    __tablename__ = "chatkit_attachments"

    # ChatKit-issued external string ID (Pattern: "att_<uuid_hex>"). Not a UUID PK.
    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        # WR-05: ondelete='CASCADE' so deleting a Conversation row cascades to
        # its chatkit_attachments rows (otherwise the constraint blocks the
        # delete). Combined with CR-04 (delete_thread also wipes attachments
        # rows + on-disk bytes), the cleanup story is now end-to-end.
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    sniffed_mime: Mapped[str] = mapped_column(String(64), nullable=False)
    claimed_mime: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_chatkit_attachments_org_id_id", "org_id", "id"),
    )
