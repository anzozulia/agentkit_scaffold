"""Pydantic v2 schemas for /api/admin/* — D-10 (Phase 3) + D-30..D-55 (Phase 6)."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    """POST /api/admin/auth/login body."""
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    """POST /api/admin/auth/login 200 response."""
    model_config = ConfigDict(extra="forbid")

    access_token: str
    expires_at: int  # unix seconds (UTC)


class AdminMeResponse(BaseModel):
    """GET /api/admin/auth/me 200 response.

    The schema deliberately omits the admin's hashed credential field so it can
    never leak via the ``/me`` endpoint. ``from_attributes`` ORM mode lets
    Pydantic construct directly from the ``AdminUser`` row (D-10, T-03-06-02).
    """
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: uuid.UUID
    email: EmailStr
    created_at: datetime
    last_login_at: datetime | None


# ============================================================================
# Phase 6: Admin REST + WebSocket Live Stream — Pydantic schemas (D-30..D-55).
# ============================================================================

# ---- Conversation detail shapes (REST-02 / D-40) ----------------------------

class ToolCallDetail(BaseModel):
    """Per-tool-call detail row embedded under each TurnDetail (D-40).

    DB columns are arguments_json/result_json; wire shape is args/result.
    Implementation: validation_alias points to the DB column name so ORM
    construction via from_attributes can read arguments_json/result_json,
    while serialization uses the field name (args/result) — Pydantic v2's
    validation_alias is one-directional (validation only). populate_by_name
    additionally lets validation accept either the field name or the alias.

    Rule 1 fix during plan 06-03: the original 06-01 schema used
    Field(alias=...) which made BOTH input AND output use the DB column
    name, so /conversations/{id} responses emitted 'arguments_json'/'result_json'
    instead of the documented 'args'/'result' wire shape (FastAPI defaults
    response_model_by_alias=True). validation_alias keeps the ORM-side
    behavior identical while restoring the intended wire shape.
    """
    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
        populate_by_name=True,
    )

    id: uuid.UUID
    tool_name: str
    args: dict[str, Any] = Field(validation_alias="arguments_json")
    result: dict[str, Any] | None = Field(validation_alias="result_json")
    started_at: datetime
    completed_at: datetime
    duration_ms: int
    error: str | None


class TurnDetail(BaseModel):
    """Per-turn detail row with embedded tool_calls (D-40)."""
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: uuid.UUID
    agent_name: str
    role: str
    content: str
    started_at: datetime
    completed_at: datetime | None
    duration_ms: int | None
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    reasoning_tokens: int | None
    model: str | None
    error: str | None
    tool_calls: list[ToolCallDetail]


class ChatKitItemSummary(BaseModel):
    """User/assistant message log row from chatkit_items.

    The `role` field is derived from `data["role"]`; the `content` field is the
    `data` JSONB blob projected. Repo populates these manually (NOT via from_attributes).
    """
    model_config = ConfigDict(extra="forbid")

    id: str
    role: str
    content: dict[str, Any]
    created_at: datetime


class ConversationSummary(BaseModel):
    """Conversation header for detail response (D-40).

    `status` is derived: 'active' if ended_at IS NULL else 'ended' (D-26).
    Repo computes total_turns / total_tool_calls / agents_involved via subqueries.

    Phase 7.3 D-16 / D-17 / D-18:
    - ``customer_id`` is the bound CRM customer UUID populated at session
      creation by POST /api/customers/lookup (Plan 7.3-01) and persisted on
      the Conversation row (Plan 7.3-02 migration ``a427eb3aa96c``). Surfaced
      to the admin UI for the per-conversation Customer-ID render carve-out
      (D-17 — global header UUID removal from Phase 7.2 #3 is preserved;
      per-conversation customer_id is functional info).
    - ``is_new_customer`` is denormalized at session creation from the
      lookup endpoint's ``created`` boolean and never updated thereafter
      (D-16). Drives the 'New customer' pill in ConversationInfoCard (D-18).
    """
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    user_name: str
    customer_id: uuid.UUID            # Phase 7.3 D-17 — bound CRM customer
    is_new_customer: bool             # Phase 7.3 D-16 / D-18 — drives admin badge
    created_at: datetime
    last_activity_at: datetime
    ended_at: datetime | None
    title: str | None
    status: Literal["active", "ended"]
    total_turns: int
    total_tool_calls: int
    total_input_tokens: int | None
    total_output_tokens: int | None
    total_tokens: int | None
    agents_involved: list[str]


class ConversationDetailResponse(BaseModel):
    """GET /api/admin/conversations/{id} body (REST-02 / D-40).

    Same shape used by WS snapshot frame's `data` field (D-37).
    """
    model_config = ConfigDict(extra="forbid")

    conversation: ConversationSummary
    turns: list[TurnDetail]
    chatkit_items: list[ChatKitItemSummary]


# ---- Conversation list shapes (REST-01 / D-30) ------------------------------

class ConversationListItem(BaseModel):
    """One row in the conversations list (D-30).

    `agents` reflects ALL distinct agent_names that appeared in any Turn
    for this conversation (matches FE Conversations-list table column).

    Phase 7.3 D-16 / D-17 / D-18 — list endpoint also carries ``customer_id``
    and ``is_new_customer`` per CONTEXT D-18 ("exposes ``is_new_customer`` on
    the existing ConversationSummary payload — GET /api/admin/conversations/{id}
    AND the list endpoint"). Future admin list-table customer-bound filters /
    'New customer' columns can render straight from this payload.
    """
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    user_name: str
    customer_id: uuid.UUID            # Phase 7.3 D-17
    is_new_customer: bool             # Phase 7.3 D-16 / D-18
    created_at: datetime
    last_activity_at: datetime
    ended_at: datetime | None
    status: Literal["active", "ended"]
    total_turns: int
    total_tool_calls: int
    agents: list[str]


class ConversationListResponse(BaseModel):
    """Pagination response shape (D-30) — items + page + page_size + total + has_next.

    has_next = (page * page_size) < total. Repo computes; handler asserts.
    """
    model_config = ConfigDict(extra="forbid")

    items: list[ConversationListItem]
    page: int
    page_size: int
    total: int
    has_next: bool


# ---- Agent shapes (REST-03 / REST-04 / D-42 D-43 D-44) ----------------------

class AgentConfigResponse(BaseModel):
    """One agent_configs row for GET /agents and PATCH /agents/{key} (D-43).

    `role` is derived server-side from key + display_name (NOT a DB column):
    e.g., key='triage' / display_name='Triage' → role='Triage'.
    """
    model_config = ConfigDict(extra="forbid")

    key: str
    display_name: str
    role: str
    model: str
    instructions: str
    updated_at: datetime
    updated_by_admin_id: uuid.UUID | None


class AgentConfigUpdateRequest(BaseModel):
    """PATCH /agents/{key} body (D-42).

    Both fields optional; at least one MUST be provided (handler enforces).
    Server-side validates `model` against app.state.available_models on receipt.
    """
    model_config = ConfigDict(extra="forbid")

    model: str | None = None
    instructions: str | None = None


class AvailableModelsResponse(BaseModel):
    """GET /agents/models body (D-44).

    Direct passthrough of app.state.available_models (Phase 5 D-14 binding).
    """
    model_config = ConfigDict(extra="forbid")

    available_models: list[str]


# ---- Stats shapes (REST-05 / D-31..D-34, D-54..D-55) ------------------------

class KpiMetric(BaseModel):
    """One KPI tile value with comparison-period delta (D-33).

    `delta_pct = null` when previous == 0 (avoid divide-by-zero); FE renders "—".
    `current` and `previous` are float to accommodate Postgres percentile_cont
    Decimal results (Pitfall F) plus integer counts.
    """
    model_config = ConfigDict(extra="forbid")

    current: float | None
    previous: float | None
    delta_pct: float | None


class VolumeBucket(BaseModel):
    """One bucket in the volume series (D-54)."""
    model_config = ConfigDict(extra="forbid")

    t: datetime
    count: int


class SparklineBucket(BaseModel):
    """One bucket in a KPI sparkline series (D-24, Phase 7 plan 07-08).

    Distinct from VolumeBucket: VolumeBucket carries an integer ``count``
    (conversation-count series; existing /stats/overview field), while
    SparklineBucket carries a float ``value`` so percentile_cont and avg
    aggregations don't lose precision.

    Pitfall F: percentile_cont returns Postgres numeric → asyncpg Decimal.
    StatsRepo coerces to float at the boundary; field is ``float | None``
    so buckets with no data (e.g., avg_duration_ms over a window with no
    ended conversations) can be represented.
    """
    model_config = ConfigDict(extra="forbid")

    t: datetime
    value: float | None


class KpiSparklines(BaseModel):
    """Per-KPI bucketed series for the Dashboard mini-sparklines (D-24).

    Six series, one per KPI tile. Bucket alignment matches the parent
    StatsRangeMeta.granularity (date_trunc by hour or day) AND the
    StatsVolume.buckets keys (same window + same date_trunc + same org_id
    filter; researcher hand-verified by the
    test_overview_kpi_sparklines_total_conversations_matches_volume test).

    Reconciliation: D-24 option (a) — extend /stats/overview with
    kpi_sparklines (single endpoint per D-31; option (c) parallel endpoint
    explicitly rejected; option (b) scope-down rejected — sparklines are a
    locked aesthetic choice per the deferred-ideas list).
    """
    model_config = ConfigDict(extra="forbid")

    total_conversations: list[SparklineBucket]
    total_messages: list[SparklineBucket]
    avg_messages_per_conversation: list[SparklineBucket]
    avg_duration_ms: list[SparklineBucket]
    p50_turn_latency_ms: list[SparklineBucket]
    p95_turn_latency_ms: list[SparklineBucket]


class LatencyByAgent(BaseModel):
    """Per-agent latency row (D-31 latency.by_agent)."""
    model_config = ConfigDict(extra="forbid")

    agent: str
    p50_ms: float | None
    p95_ms: float | None


class LatencyByTool(BaseModel):
    """Per-tool latency row (D-31 latency.tool_call.by_tool)."""
    model_config = ConfigDict(extra="forbid")

    tool: str
    p50_ms: float | None
    p95_ms: float | None


class TurnLatencyMetrics(BaseModel):
    """Aggregate + per-agent turn latency (D-31)."""
    model_config = ConfigDict(extra="forbid")

    p50_ms: float | None
    p95_ms: float | None
    by_agent: list[LatencyByAgent]


class ToolCallLatencyMetrics(BaseModel):
    """Aggregate + per-tool tool_call latency (D-31)."""
    model_config = ConfigDict(extra="forbid")

    p50_ms: float | None
    p95_ms: float | None
    by_tool: list[LatencyByTool]


class LatencyMetrics(BaseModel):
    """Stats response latency block (D-31)."""
    model_config = ConfigDict(extra="forbid")

    turn: TurnLatencyMetrics
    tool_call: ToolCallLatencyMetrics


class ToolUsageRow(BaseModel):
    """One row in tool_usage breakdown (D-55)."""
    model_config = ConfigDict(extra="forbid")

    tool: str
    count: int
    error_count: int


class ToolUsageBreakdown(BaseModel):
    """Stats response tool_usage block (D-55)."""
    model_config = ConfigDict(extra="forbid")

    by_tool: list[ToolUsageRow]


class DurationStats(BaseModel):
    """Stats response durations block (D-31)."""
    model_config = ConfigDict(extra="forbid")

    avg_ms: float | None
    p50_ms: float | None
    p95_ms: float | None


class StatsRangeMeta(BaseModel):
    """Range echo block in stats response — covers `from`/`to`/`granularity`."""
    model_config = ConfigDict(extra="forbid")

    from_: datetime = Field(alias="from")
    to: datetime
    granularity: Literal["hour", "day"]


class ComparisonPeriodMeta(BaseModel):
    """The prior window the comparison metrics are computed against (D-33)."""
    model_config = ConfigDict(extra="forbid")

    from_: datetime = Field(alias="from")
    to: datetime


class StatsKpis(BaseModel):
    """KPI tile block — every metric carries {current, previous, delta_pct} (D-33)."""
    model_config = ConfigDict(extra="forbid")

    total_conversations: KpiMetric
    total_messages: KpiMetric
    avg_messages_per_conversation: KpiMetric
    avg_duration_ms: KpiMetric
    p50_turn_latency_ms: KpiMetric
    p95_turn_latency_ms: KpiMetric


class StatsVolume(BaseModel):
    """Volume series for the chart — current period only (FE adds comparison overlay)."""
    model_config = ConfigDict(extra="forbid")

    buckets: list[VolumeBucket]


class StatsOverviewResponse(BaseModel):
    """GET /api/admin/stats/overview body (REST-05 / D-31 + D-24 sparklines)."""
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    range: StatsRangeMeta
    kpis: StatsKpis
    volume: StatsVolume
    latency: LatencyMetrics
    tool_usage: ToolUsageBreakdown
    durations: DurationStats
    comparison_period: ComparisonPeriodMeta
    kpi_sparklines: KpiSparklines  # D-24 (Phase 7 plan 07-08)
