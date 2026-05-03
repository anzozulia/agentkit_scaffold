"""Re-export every model module so alembic/env.py picks up Base.metadata.

DO NOT remove unused-import warnings here — these imports are load-bearing
for Alembic autogenerate (Plan 04). The `__all__` makes intent explicit.
"""
from __future__ import annotations

from app.persistence.base import SINGLE_TENANT_ORG_ID, Base
from app.persistence.models import (  # noqa: F401
    admin_user,
    agent_config,
    chatkit_attachment,
    chatkit_item,
    chatkit_thread,
    conversation,
    tool_call,
    turn,
)

__all__ = [
    "Base",
    "SINGLE_TENANT_ORG_ID",
    "admin_user",
    "agent_config",
    "chatkit_attachment",
    "chatkit_item",
    "chatkit_thread",
    "conversation",
    "tool_call",
    "turn",
]
