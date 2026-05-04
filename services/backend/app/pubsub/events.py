"""Phase 5 ConversationBus event surface — Pydantic discriminated union (D-12).

Five event types published from PersistRunHooks hooks (D-11):
- TurnStarted, TurnCompleted (per-agent invocation lifecycle, D-09)
- ToolCallStarted, ToolCallCompleted (per-tool-call lifecycle, OBS-03)
- Handoff (one-way Triage -> Specialist, AI-02)

Phase 6 admin WS handler does ``event.model_dump_json()`` directly to wire the
discriminated union to the FE without a separate DTO layer.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class _BaseEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    conversation_id: uuid.UUID            # D-12 + bus.publish() requirement


class TurnStarted(_BaseEvent):
    type: Literal["turn_started"] = "turn_started"
    turn_id: uuid.UUID
    agent_name: str
    model: str | None
    started_at: datetime


class TurnCompleted(_BaseEvent):
    type: Literal["turn_completed"] = "turn_completed"
    turn_id: uuid.UUID
    agent_name: str
    completed_at: datetime
    duration_ms: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    error: str | None = None


class ToolCallStarted(_BaseEvent):
    type: Literal["tool_call_started"] = "tool_call_started"
    turn_id: uuid.UUID
    tool_call_id: str
    tool_name: str
    started_at: datetime


class ToolCallCompleted(_BaseEvent):
    type: Literal["tool_call_completed"] = "tool_call_completed"
    turn_id: uuid.UUID
    tool_call_id: str
    tool_name: str
    completed_at: datetime
    duration_ms: int
    error: str | None = None


class Handoff(_BaseEvent):
    type: Literal["handoff"] = "handoff"
    from_agent: str
    to_agent: str
    at: datetime


ConversationEvent = Annotated[
    TurnStarted | TurnCompleted | ToolCallStarted | ToolCallCompleted | Handoff,
    Field(discriminator="type"),
]
