"""StatsRepo — admin dashboard aggregation SQL (Phase 6 D-31..D-34 + D-54..D-55).

Single public method `overview(range_str, granularity, from_, to, now)` returns a
StatsOverviewResponse Pydantic model. All percentile math via Postgres
percentile_cont (D-32) — no app-side histograms. Comparison period =
same-window-immediately-prior (D-33). Bucket alignment via date_trunc (D-54).

Pitfall F: percentile_cont returns Postgres `numeric` → asyncpg `Decimal`.
Cast to float Python-side; schema fields are typed `float | None`.

Construction note (Plan 06-05 deviation Rule 3): the StatsRangeMeta and
ComparisonPeriodMeta sub-models do NOT have populate_by_name=True (only the
top-level StatsOverviewResponse does), so the keyword `from` cannot be passed
as `from_=...` at construction. We use the alias-input idiom
``StatsRangeMeta.model_validate({"from": ..., "to": ..., "granularity": ...})``
which keeps the schemas.py file outside this plan's files_modified scope
while still producing a valid StatsRangeMeta instance.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.admin.schemas import (
    ComparisonPeriodMeta,
    DurationStats,
    KpiMetric,
    LatencyByAgent,
    LatencyByTool,
    LatencyMetrics,
    StatsKpis,
    StatsOverviewResponse,
    StatsRangeMeta,
    StatsVolume,
    ToolCallLatencyMetrics,
    ToolUsageBreakdown,
    ToolUsageRow,
    TurnLatencyMetrics,
    VolumeBucket,
)
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.conversation import Conversation
from app.persistence.models.tool_call import ToolCall
from app.persistence.models.turn import Turn


def _delta_pct(current: float | None, previous: float | None) -> float | None:
    """D-33: delta_pct = (current - previous) / previous * 100, rounded to 2dp.

    Returns None when current/previous is None or previous is 0
    (avoid divide-by-zero; FE renders "—").
    """
    if current is None or previous is None or previous == 0:
        return None
    return round((current - previous) / previous * 100, 2)


def _to_float(value: Any) -> float | None:
    """Coerce Postgres numeric (Decimal) or int to float; None passes through.

    Pitfall F: percentile_cont over Integer column returns Postgres `numeric`
    → asyncpg Decimal. Schema fields are `float | None` so an explicit float()
    cast at the repo boundary is required to avoid Decimal serialization.
    """
    if value is None:
        return None
    return float(value)


def _resolve_window(
    range_str: Literal["24h", "7d", "30d", "custom"],
    granularity: Literal["hour", "day"] | None,
    from_: datetime | None,
    to: datetime | None,
    *,
    now: datetime,
) -> tuple[datetime, datetime, Literal["hour", "day"]]:
    """Resolve (from, to, granularity) per D-31 + D-54.

    Defaults:
      24h → granularity=hour, [now-24h, now)
      7d  → granularity=day,  [now-7d,  now)
      30d → granularity=day,  [now-30d, now)
      custom → from + to BOTH required; granularity defaults to 'hour' if absent.
    """
    if range_str == "custom":
        if from_ is None or to is None:
            raise ValueError("range=custom requires both ?from and ?to")
        gran = granularity or "hour"
        return from_, to, gran

    if range_str == "24h":
        gran = granularity or "hour"
        return (now - timedelta(hours=24), now, gran)
    if range_str == "7d":
        gran = granularity or "day"
        return (now - timedelta(days=7), now, gran)
    if range_str == "30d":
        gran = granularity or "day"
        return (now - timedelta(days=30), now, gran)

    raise ValueError(f"unknown range: {range_str}")


class StatsRepo:
    """Admin dashboard aggregation repo (D-49).

    Single public method `overview(...)` returns a fully-populated
    StatsOverviewResponse for the admin Dashboard (Phase 7 DASH-01..DASH-06).
    All queries filter by org_id == SINGLE_TENANT_ORG_ID per ADR 0001.
    Percentile math via Postgres `percentile_cont(...) WITHIN GROUP` (D-32).
    Comparison period = same-window-immediately-prior (D-33). No cache (D-34).
    """

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def overview(
        self,
        *,
        range_str: Literal["24h", "7d", "30d", "custom"] = "24h",
        granularity: Literal["hour", "day"] | None = None,
        from_: datetime | None = None,
        to: datetime | None = None,
        now: datetime,
    ) -> StatsOverviewResponse:
        """Build the full StatsOverviewResponse (D-31).

        `now` is INJECTED (NOT defaulted to datetime.now) so tests can pin it
        deterministically. The handler captures `datetime.now(UTC)` once at
        the request boundary and passes it here.
        """
        cur_from, cur_to, gran = _resolve_window(
            range_str, granularity, from_, to, now=now
        )
        # D-33: prior window = same-width window immediately preceding the current.
        width = cur_to - cur_from
        prev_from = cur_from - width
        prev_to = cur_from

        # ---- KPI helpers ---------------------------------------------------

        async def conv_count(start: datetime, end: datetime) -> float:
            """COUNT conversations created in [start, end)."""
            stmt = select(func.count(Conversation.id)).where(
                Conversation.org_id == SINGLE_TENANT_ORG_ID,
                Conversation.created_at >= start,
                Conversation.created_at < end,
            )
            return float(int((await self._db.execute(stmt)).scalar_one()))

        async def turn_count(start: datetime, end: datetime) -> float:
            """COUNT turns started in [start, end)."""
            stmt = select(func.count(Turn.id)).where(
                Turn.org_id == SINGLE_TENANT_ORG_ID,
                Turn.started_at >= start,
                Turn.started_at < end,
            )
            return float(int((await self._db.execute(stmt)).scalar_one()))

        async def turn_latency_p50_p95(
            start: datetime, end: datetime
        ) -> tuple[float | None, float | None]:
            """percentile_cont(0.5) + percentile_cont(0.95) over Turn.duration_ms
            for completed turns in [start, end)."""
            stmt = select(
                func.percentile_cont(0.5)
                .within_group(Turn.duration_ms.asc())
                .label("p50"),
                func.percentile_cont(0.95)
                .within_group(Turn.duration_ms.asc())
                .label("p95"),
            ).where(
                Turn.org_id == SINGLE_TENANT_ORG_ID,
                Turn.completed_at.is_not(None),
                Turn.completed_at >= start,
                Turn.completed_at < end,
            )
            row = (await self._db.execute(stmt)).one()
            return _to_float(row.p50), _to_float(row.p95)

        async def avg_conv_duration_ms(
            start: datetime, end: datetime
        ) -> float | None:
            """Average conversation duration in ms — ended_at - created_at on
            ended convs only. Returns None when no rows match."""
            stmt = select(
                func.avg(
                    func.extract(
                        "epoch", Conversation.ended_at - Conversation.created_at
                    )
                    * 1000
                )
            ).where(
                Conversation.org_id == SINGLE_TENANT_ORG_ID,
                Conversation.created_at >= start,
                Conversation.created_at < end,
                Conversation.ended_at.is_not(None),
            )
            return _to_float((await self._db.execute(stmt)).scalar_one_or_none())

        # ---- KPI block -----------------------------------------------------

        cur_total_conv = await conv_count(cur_from, cur_to)
        prev_total_conv = await conv_count(prev_from, prev_to)
        kpi_total_conv = KpiMetric(
            current=cur_total_conv,
            previous=prev_total_conv,
            delta_pct=_delta_pct(cur_total_conv, prev_total_conv),
        )

        cur_total_turns = await turn_count(cur_from, cur_to)
        prev_total_turns = await turn_count(prev_from, prev_to)
        kpi_total_msg = KpiMetric(
            current=cur_total_turns,
            previous=prev_total_turns,
            delta_pct=_delta_pct(cur_total_turns, prev_total_turns),
        )

        def _avg_msg_per_conv(turns: float, convs: float) -> float | None:
            # WR-05: do NOT round here. _delta_pct downstream rounds the
            # final percentage at the schema boundary (2dp, D-33). Rounding
            # the operands first feeds pre-rounded values into the delta
            # computation, double-rounding and biasing the result on small
            # current/previous magnitudes. Wire-level value stays full
            # precision; the FE display layer rounds at render time.
            if convs == 0:
                return None
            return turns / convs

        cur_avg_msg = _avg_msg_per_conv(cur_total_turns, cur_total_conv)
        prev_avg_msg = _avg_msg_per_conv(prev_total_turns, prev_total_conv)
        kpi_avg_msg = KpiMetric(
            current=cur_avg_msg,
            previous=prev_avg_msg,
            delta_pct=_delta_pct(cur_avg_msg, prev_avg_msg),
        )

        cur_avg_dur = await avg_conv_duration_ms(cur_from, cur_to)
        prev_avg_dur = await avg_conv_duration_ms(prev_from, prev_to)
        kpi_avg_dur = KpiMetric(
            current=cur_avg_dur,
            previous=prev_avg_dur,
            delta_pct=_delta_pct(cur_avg_dur, prev_avg_dur),
        )

        cur_p50, cur_p95 = await turn_latency_p50_p95(cur_from, cur_to)
        prev_p50, prev_p95 = await turn_latency_p50_p95(prev_from, prev_to)
        kpi_p50 = KpiMetric(
            current=cur_p50,
            previous=prev_p50,
            delta_pct=_delta_pct(cur_p50, prev_p50),
        )
        kpi_p95 = KpiMetric(
            current=cur_p95,
            previous=prev_p95,
            delta_pct=_delta_pct(cur_p95, prev_p95),
        )

        # ---- Volume series (current period only) --------------------------
        bucket_label = func.date_trunc(gran, Conversation.created_at).label("bucket")
        vol_stmt = (
            select(bucket_label, func.count(Conversation.id).label("n"))
            .where(
                Conversation.org_id == SINGLE_TENANT_ORG_ID,
                Conversation.created_at >= cur_from,
                Conversation.created_at < cur_to,
            )
            .group_by("bucket")
            .order_by("bucket")
        )
        vol_rows = (await self._db.execute(vol_stmt)).all()
        volume = StatsVolume(
            buckets=[VolumeBucket(t=row.bucket, count=int(row.n)) for row in vol_rows]
        )

        # ---- Latency: per-agent + tool overall + per-tool -----------------
        agent_stmt = (
            select(
                Turn.agent_name.label("agent"),
                func.percentile_cont(0.5)
                .within_group(Turn.duration_ms.asc())
                .label("p50"),
                func.percentile_cont(0.95)
                .within_group(Turn.duration_ms.asc())
                .label("p95"),
            )
            .where(
                Turn.org_id == SINGLE_TENANT_ORG_ID,
                Turn.completed_at.is_not(None),
                Turn.completed_at >= cur_from,
                Turn.completed_at < cur_to,
            )
            .group_by(Turn.agent_name)
            .order_by(Turn.agent_name)
        )
        agent_rows = (await self._db.execute(agent_stmt)).all()
        turn_latency = TurnLatencyMetrics(
            p50_ms=cur_p50,
            p95_ms=cur_p95,
            by_agent=[
                LatencyByAgent(
                    agent=r.agent,
                    p50_ms=_to_float(r.p50),
                    p95_ms=_to_float(r.p95),
                )
                for r in agent_rows
            ],
        )

        # WR-06: defense-in-depth — JOIN through Turn and filter Turn.org_id
        # too, so a fork-induced mismatch between Turn.org_id and
        # ToolCall.org_id (e.g. a buggy migration / backfill) cannot leak
        # cross-org tool-call latencies into the dashboard. The agent_stmt
        # above filters Turn.org_id; symmetric here.
        tc_overall_stmt = (
            select(
                func.percentile_cont(0.5)
                .within_group(ToolCall.duration_ms.asc())
                .label("p50"),
                func.percentile_cont(0.95)
                .within_group(ToolCall.duration_ms.asc())
                .label("p95"),
            )
            .join(Turn, ToolCall.turn_id == Turn.id)
            .where(
                ToolCall.org_id == SINGLE_TENANT_ORG_ID,
                Turn.org_id == SINGLE_TENANT_ORG_ID,
                ToolCall.completed_at >= cur_from,
                ToolCall.completed_at < cur_to,
            )
        )
        tc_overall = (await self._db.execute(tc_overall_stmt)).one()
        tc_p50 = _to_float(tc_overall.p50)
        tc_p95 = _to_float(tc_overall.p95)

        # WR-06: same JOIN-through-Turn defense-in-depth as tc_overall_stmt
        # above. Symmetric with agent_stmt's Turn.org_id filter.
        tc_per_tool_stmt = (
            select(
                ToolCall.tool_name.label("tool"),
                func.percentile_cont(0.5)
                .within_group(ToolCall.duration_ms.asc())
                .label("p50"),
                func.percentile_cont(0.95)
                .within_group(ToolCall.duration_ms.asc())
                .label("p95"),
            )
            .join(Turn, ToolCall.turn_id == Turn.id)
            .where(
                ToolCall.org_id == SINGLE_TENANT_ORG_ID,
                Turn.org_id == SINGLE_TENANT_ORG_ID,
                ToolCall.completed_at >= cur_from,
                ToolCall.completed_at < cur_to,
            )
            .group_by(ToolCall.tool_name)
            .order_by(ToolCall.tool_name)
        )
        tc_per_tool_rows = (await self._db.execute(tc_per_tool_stmt)).all()
        tool_call_latency = ToolCallLatencyMetrics(
            p50_ms=tc_p50,
            p95_ms=tc_p95,
            by_tool=[
                LatencyByTool(
                    tool=r.tool,
                    p50_ms=_to_float(r.p50),
                    p95_ms=_to_float(r.p95),
                )
                for r in tc_per_tool_rows
            ],
        )

        # ---- Tool-usage breakdown (D-55) ----------------------------------
        usage_stmt = (
            select(
                ToolCall.tool_name.label("tool"),
                func.count(ToolCall.id).label("n"),
                func.count(ToolCall.id)
                .filter(ToolCall.error.is_not(None))
                .label("err_n"),
            )
            .where(
                ToolCall.org_id == SINGLE_TENANT_ORG_ID,
                ToolCall.completed_at >= cur_from,
                ToolCall.completed_at < cur_to,
            )
            .group_by(ToolCall.tool_name)
            .order_by(func.count(ToolCall.id).desc())
        )
        usage_rows = (await self._db.execute(usage_stmt)).all()
        tool_usage = ToolUsageBreakdown(
            by_tool=[
                ToolUsageRow(
                    tool=r.tool,
                    count=int(r.n),
                    error_count=int(r.err_n),
                )
                for r in usage_rows
            ]
        )

        # ---- Durations distribution (current period; ended convs only) ----
        dur_stmt = select(
            func.avg(
                func.extract("epoch", Conversation.ended_at - Conversation.created_at)
                * 1000
            ).label("avg_ms"),
            func.percentile_cont(0.5)
            .within_group(
                (
                    func.extract(
                        "epoch", Conversation.ended_at - Conversation.created_at
                    )
                    * 1000
                ).asc()
            )
            .label("p50_ms"),
            func.percentile_cont(0.95)
            .within_group(
                (
                    func.extract(
                        "epoch", Conversation.ended_at - Conversation.created_at
                    )
                    * 1000
                ).asc()
            )
            .label("p95_ms"),
        ).where(
            Conversation.org_id == SINGLE_TENANT_ORG_ID,
            Conversation.created_at >= cur_from,
            Conversation.created_at < cur_to,
            Conversation.ended_at.is_not(None),
        )
        dur_row = (await self._db.execute(dur_stmt)).one()
        durations = DurationStats(
            avg_ms=_to_float(dur_row.avg_ms),
            p50_ms=_to_float(dur_row.p50_ms),
            p95_ms=_to_float(dur_row.p95_ms),
        )

        # NOTE: StatsRangeMeta + ComparisonPeriodMeta lack populate_by_name=True
        # on the schema (only StatsOverviewResponse has it). We use
        # `model_validate({"from": ..., ...})` rather than kwargs because
        # the field's Python attribute name is `from_` but the Pydantic alias
        # is the keyword `from`, so kwargs construction is impossible. This
        # path uses the alias for input — matches the wire shape and keeps
        # schemas.py outside this plan's files_modified scope.
        return StatsOverviewResponse(
            range=StatsRangeMeta.model_validate(
                {"from": cur_from, "to": cur_to, "granularity": gran}
            ),
            kpis=StatsKpis(
                total_conversations=kpi_total_conv,
                total_messages=kpi_total_msg,
                avg_messages_per_conversation=kpi_avg_msg,
                avg_duration_ms=kpi_avg_dur,
                p50_turn_latency_ms=kpi_p50,
                p95_turn_latency_ms=kpi_p95,
            ),
            volume=volume,
            latency=LatencyMetrics(turn=turn_latency, tool_call=tool_call_latency),
            tool_usage=tool_usage,
            durations=durations,
            comparison_period=ComparisonPeriodMeta.model_validate(
                {"from": prev_from, "to": prev_to}
            ),
        )
