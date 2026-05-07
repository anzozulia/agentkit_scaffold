"""RunItem — Phase 7.4 D-12 NEW table for full agent run-history replay store.

D-01 LOCKED: rows written ONLY on stream-completion success. Cancelled / errored /
MaxTurnsExceeded runs persist nothing. Strict invariant: "if it's in run_items,
it's safely replayable."

D-04 LOCKED: only 6 of 13 RunItem subtypes are persisted; the other 7 raise
NotImplementedError at projection time. See app/persistence/repos/run_items.py.

D-12 LOCKED: item_payload stores raw model_dump(mode='json') of the RunItem;
to_input_item() projection happens at LOAD time (forensic fidelity).
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.persistence.base import SINGLE_TENANT_ORG_ID, Base


class RunItem(Base):
    __tablename__ = "run_items"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        nullable=False, default=SINGLE_TENANT_ORG_ID, index=True,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id"), nullable=False,
    )
    run_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    item_type: Mapped[str] = mapped_column(Text, nullable=False)
    item_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    # WR-05 fix: keep Python default + server_default in lockstep with the
    # 9c7d2f3a4e10 migration's `server_default=sa.func.now()`. The Python
    # default fires when the application supplies the row dict (e.g. through
    # bulk_insert's Core Insert) and omits created_at; the server_default
    # fires when raw SQL inserts skip the column. Without the server_default
    # here, alembic's compare_server_default=True (env.py:70) would emit a
    # spurious autogenerate diff every time the model is regenerated.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=text("NOW()"),
    )

    __table_args__ = (
        Index("ix_run_items_org_conv_seq", "org_id", "conversation_id", "seq"),
        Index("ix_run_items_org_id_id", "org_id", "id"),
    )
