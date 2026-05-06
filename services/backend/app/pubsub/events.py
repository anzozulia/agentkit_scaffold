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
    # 07.2 manual UAT 2026-05-06: FE WsFrame type declares `role` but events
    # didn't carry it; admin Detail's `buildMessages()` filters AI bubbles by
    # `t.role === "assistant"`, so live turns rendered with role=undefined
    # were silently dropped. Always "assistant" — PersistRunHooks fires only
    # for AI turns; user messages flow through PgChatKitStore separately.
    role: Literal["assistant"] = "assistant"


class TurnCompleted(_BaseEvent):
    type: Literal["turn_completed"] = "turn_completed"
    turn_id: uuid.UUID
    agent_name: str
    completed_at: datetime
    duration_ms: int
    # WR-04: token fields are nullable to match the DB row representation
    # (turns.input_tokens / output_tokens / total_tokens are all nullable).
    # A Turn that ran 0 LLM calls writes NULL to the DB; the bus event must
    # carry the same None so admin REST and the live WS fan-out agree on
    # "no measurement" rather than reporting "0 tokens" on one side and
    # "—" on the other.
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    # 07.2 manual UAT 2026-05-06: FE merge expects `content` and
    # `reasoning_tokens` on the wire (admin Detail builds AI bubble text from
    # `t.content`). DB Turn row carries them; events now match.
    reasoning_tokens: int | None = None
    content: str = ""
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


class UserMessageAdded(_BaseEvent):
    """Plan 07.2-14: published from PgChatKitStore.add_thread_item when a user
    message lands in chatkit_items. Lets the admin Conversation Detail render
    user bubbles live without a REST refetch. The `data` payload is the same
    JSONB the Store writes (matches ConversationDetailResponse.chatkit_items[]
    snapshot shape so admin merge can reuse the existing render path).
    """
    type: Literal["user_message_added"] = "user_message_added"
    chatkit_item_id: str
    created_at: datetime
    data: dict


ConversationEvent = Annotated[
    TurnStarted | TurnCompleted | ToolCallStarted | ToolCallCompleted | Handoff | UserMessageAdded,
    Field(discriminator="type"),
]
