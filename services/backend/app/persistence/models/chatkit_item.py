"""ChatKitItem — STRING PK + STRING FK (ChatKit-issued strings).

Per ARCHITECTURE 3.5. Phase 4 PgChatKitStore is the only write path.
Phase 3 ships the table EMPTY.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.base import SINGLE_TENANT_ORG_ID, Base


class ChatKitItem(Base):
    __tablename__ = "chatkit_items"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    thread_id: Mapped[str] = mapped_column(
        ForeignKey("chatkit_threads.id"), nullable=False, index=True,
    )
    user_id: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False,
    )
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    __table_args__ = (
        Index("ix_chatkit_items_org_id_id", "org_id", "id"),
    )
