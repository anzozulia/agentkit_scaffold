"""ChatKitThread — STRING PK (not UUID) per ARCHITECTURE 3.5.

ChatKit IDs are externally-issued strings. Phase 4 PgChatKitStore is the only
write path. Phase 3 ships the table EMPTY.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.base import SINGLE_TENANT_ORG_ID, Base


class ChatKitThread(Base):
    __tablename__ = "chatkit_threads"

    # External ID — = conversations.id (str form). Phase 4 PgChatKitStore writes.
    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    user_id: Mapped[str] = mapped_column(
        String(255), nullable=False,
    )  # = user_name in single-tenant
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False,
    )
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    __table_args__ = (
        Index("ix_chatkit_threads_org_id_id", "org_id", "id"),
    )
