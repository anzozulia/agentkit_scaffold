"""Turn — Phase 3 ships table EMPTY; Phase 5 PersistRunHooks (OBS-02) writes rows.

Token counters all nullable since user turns and stub assistant turns may not have
token data.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.base import SINGLE_TENANT_ORG_ID, Base

# WR-09: cap the error column at the same 64-char cap as agent_name. Phase 5
# always stores ``type(exc).__name__`` (small); pinning the schema makes the
# "no traceback / no str(exc)" intent self-enforcing — a future commit that
# tried to store a multi-MB traceback would fail at the DB layer.
TURN_ERROR_MAX_LEN = 64


class Turn(Base):
    __tablename__ = "turns"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id"), nullable=False, index=True,
    )
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    role: Mapped[str] = mapped_column(
        String(16), nullable=False,
    )  # 'user' | 'assistant' — String not enum (D-08; Phase 5 may convert)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reasoning_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error: Mapped[str | None] = mapped_column(
        String(TURN_ERROR_MAX_LEN), nullable=True,
    )

    __table_args__ = (
        Index("ix_turns_org_id_id", "org_id", "id"),
    )
