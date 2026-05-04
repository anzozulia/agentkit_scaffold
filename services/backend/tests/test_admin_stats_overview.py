"""Integration tests for GET /api/admin/stats/overview — Phase 6 Plan 06-05 contract.

Covers:
- Response shape (D-31): range, kpis, volume, latency, tool_usage, durations,
  comparison_period
- p50_ms / p95_ms via percentile_cont (D-32)
- delta_pct math (D-33): rounded to 2dp; null when previous == 0
- Volume bucket alignment to date_trunc (D-54)
- Tool-usage shape [{tool, count, error_count}] (D-55)
- Range parsing: 24h, 7d, 30d, custom; custom requires from+to
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.models.conversation import Conversation
from app.persistence.models.turn import Turn


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_overview_shape_24h(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """REST-05 / D-31: response has all 7 top-level blocks."""
    resp = await client.get(
        "/api/admin/stats/overview", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    body = resp.json()
    assert set(body.keys()) == {
        "range",
        "kpis",
        "volume",
        "latency",
        "tool_usage",
        "durations",
        "comparison_period",
    }
    # Default range = 24h with granularity=hour.
    assert body["range"]["granularity"] == "hour"
    # comparison_period 'to' must equal range 'from' (same-window-immediately-prior).
    cp_to = datetime.fromisoformat(body["comparison_period"]["to"].replace("Z", "+00:00"))
    range_from = datetime.fromisoformat(body["range"]["from"].replace("Z", "+00:00"))
    assert cp_to == range_from, "comparison period 'to' must equal range 'from'"


@pytest.mark.asyncio
async def test_kpi_metrics_shape(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """D-33: each KPI has {current, previous, delta_pct}."""
    resp = await client.get(
        "/api/admin/stats/overview", headers=_bearer(valid_admin_jwt)
    )
    body = resp.json()
    expected_kpis = {
        "total_conversations",
        "total_messages",
        "avg_messages_per_conversation",
        "avg_duration_ms",
        "p50_turn_latency_ms",
        "p95_turn_latency_ms",
    }
    assert set(body["kpis"].keys()) == expected_kpis
    for name, kpi in body["kpis"].items():
        assert set(kpi.keys()) == {
            "current",
            "previous",
            "delta_pct",
        }, f"{name} kpi shape wrong"


@pytest.mark.asyncio
async def test_percentile_cont_p50_p95_with_seed(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
) -> None:
    """D-32: p50/p95 over Turn.duration_ms via percentile_cont.

    Seed: 5 turns with duration_ms = [10, 20, 30, 40, 100].
    Expected (continuous percentile via Postgres percentile_cont):
      - p50 = 30.0 (median; rank = 0.5 * (5-1) = 2.0 → element[2] = 30)
      - p95 = 88.0 (rank = 0.95 * (5-1) = 3.8 → 40 + 0.8 * (100-40) = 88)
    """
    conv = Conversation(user_name="StatsConv")
    session.add(conv)
    await session.flush()
    base = datetime.now(UTC) - timedelta(hours=1)
    for i, dur in enumerate([10, 20, 30, 40, 100]):
        session.add(
            Turn(
                conversation_id=conv.id,
                agent_name="TriageAgent",
                role="assistant",
                content="x",
                started_at=base + timedelta(seconds=i),
                completed_at=base + timedelta(seconds=i, milliseconds=dur),
                duration_ms=dur,
                model="gpt-5.4",
            )
        )
    await session.commit()
    resp = await client.get(
        "/api/admin/stats/overview?range=24h", headers=_bearer(valid_admin_jwt)
    )
    body = resp.json()
    p50 = body["kpis"]["p50_turn_latency_ms"]["current"]
    p95 = body["kpis"]["p95_turn_latency_ms"]["current"]
    assert p50 == pytest.approx(30.0, abs=0.5), f"p50 was {p50}"
    assert p95 == pytest.approx(88.0, abs=0.5), f"p95 was {p95}"


@pytest.mark.asyncio
async def test_delta_pct_math(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-33: delta_pct = (current - previous) / previous * 100, rounded to 2dp.

    Seed: 4 conversations in current 24h window, 2 in prior 24h window.
    Expected: delta_pct = (4 - 2) / 2 * 100 = 100.0.
    """
    # Seed timing must avoid the cur/prev boundary — when the test seeds at
    # `now - 24h` and the handler computes `now' = datetime.now(UTC)` slightly
    # later, a row at exactly `now - 24h` lands in the prior window since
    # cur=[now'-24h, now'). Offset both windows by 30 minutes from their
    # boundaries so the assertions are timing-stable.
    now = datetime.now(UTC)
    cur_start = now - timedelta(hours=24)
    prev_start = now - timedelta(hours=48)
    convs = [
        Conversation(
            user_name=f"Prev{i}",
            created_at=prev_start + timedelta(minutes=30 + i),
        )
        for i in range(2)
    ] + [
        Conversation(
            user_name=f"Cur{i}",
            created_at=cur_start + timedelta(minutes=30 + i),
        )
        for i in range(4)
    ]
    session.add_all(convs)
    await session.commit()

    resp = await client.get(
        "/api/admin/stats/overview?range=24h", headers=_bearer(valid_admin_jwt)
    )
    body = resp.json()
    kpi = body["kpis"]["total_conversations"]
    assert kpi["current"] == 4
    assert kpi["previous"] == 2
    assert kpi["delta_pct"] == 100.0


@pytest.mark.asyncio
async def test_delta_pct_null_on_zero_previous(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-33: delta_pct = null when previous == 0 (avoid divide-by-zero)."""
    now = datetime.now(UTC)
    cur_start = now - timedelta(hours=24)
    # Offset by 30 minutes from the cur/prev boundary so timing slop in
    # `datetime.now(UTC)` between seed and handler doesn't bleed rows into
    # the prior window.
    session.add_all(
        [
            Conversation(
                user_name=f"OnlyCur{i}",
                created_at=cur_start + timedelta(minutes=30 + i),
            )
            for i in range(3)
        ]
    )
    await session.commit()
    resp = await client.get(
        "/api/admin/stats/overview?range=24h", headers=_bearer(valid_admin_jwt)
    )
    kpi = resp.json()["kpis"]["total_conversations"]
    assert kpi["current"] == 3
    assert kpi["previous"] == 0
    assert kpi["delta_pct"] is None


@pytest.mark.asyncio
async def test_volume_buckets_hour(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-54: volume buckets aligned to date_trunc('hour', ...) for ?granularity=hour."""
    base = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) - timedelta(
        hours=2
    )
    convs = [
        Conversation(
            user_name=f"V{i}", created_at=base + timedelta(minutes=10 * i)
        )
        for i in range(3)
    ]
    session.add_all(convs)
    await session.commit()
    resp = await client.get(
        "/api/admin/stats/overview?range=24h&granularity=hour",
        headers=_bearer(valid_admin_jwt),
    )
    body = resp.json()
    buckets = body["volume"]["buckets"]
    assert any(b["count"] >= 3 for b in buckets)
    # Bucket boundary: minute/second/microsecond all zero (date_trunc('hour', ...)).
    for b in buckets:
        t = datetime.fromisoformat(b["t"].replace("Z", "+00:00"))
        assert t.minute == 0
        assert t.second == 0
        assert t.microsecond == 0


@pytest.mark.asyncio
async def test_volume_buckets_day(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-54: ?granularity=day buckets aligned to date_trunc('day', ...)."""
    base = (datetime.now(UTC) - timedelta(days=2)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    session.add_all(
        [
            Conversation(
                user_name=f"D{i}", created_at=base + timedelta(hours=i)
            )
            for i in range(3)
        ]
    )
    await session.commit()
    resp = await client.get(
        "/api/admin/stats/overview?range=7d&granularity=day",
        headers=_bearer(valid_admin_jwt),
    )
    body = resp.json()
    for b in body["volume"]["buckets"]:
        t = datetime.fromisoformat(b["t"].replace("Z", "+00:00"))
        assert t.hour == 0
        assert t.minute == 0


@pytest.mark.asyncio
async def test_tool_usage_shape(
    client: AsyncClient,
    valid_admin_jwt: str,
    seed_turns_and_tool_calls: object,  # 1 tool_call (get_order_status, no error)
) -> None:
    """D-55: tool_usage rows must be {tool, count, error_count} (exactly these 3 keys).

    Range=30d ensures the seed_turns_and_tool_calls fixture's static 2026-05-01
    timestamps fall inside the window during day-of-test execution.
    """
    resp = await client.get(
        "/api/admin/stats/overview?range=30d", headers=_bearer(valid_admin_jwt)
    )
    body = resp.json()
    by_tool = body["tool_usage"]["by_tool"]
    assert isinstance(by_tool, list)
    if by_tool:
        for row in by_tool:
            assert set(row.keys()) == {"tool", "count", "error_count"}
        order_status_rows = [r for r in by_tool if r["tool"] == "get_order_status"]
        assert len(order_status_rows) >= 1
        assert order_status_rows[0]["count"] >= 1
        assert order_status_rows[0]["error_count"] == 0


@pytest.mark.asyncio
async def test_custom_range_requires_from_and_to(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """D-31: range=custom without ?from and ?to → 422."""
    resp = await client.get(
        "/api/admin/stats/overview?range=custom",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_custom_range_with_from_to(
    client: AsyncClient, valid_admin_jwt: str
) -> None:
    """range=custom with from+to → 200; range echoed in response."""
    resp = await client.get(
        "/api/admin/stats/overview"
        "?range=custom"
        "&from=2026-01-01T00:00:00Z"
        "&to=2026-01-08T00:00:00Z",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    body = resp.json()
    rng_from = datetime.fromisoformat(body["range"]["from"].replace("Z", "+00:00"))
    rng_to = datetime.fromisoformat(body["range"]["to"].replace("Z", "+00:00"))
    assert rng_from == datetime(2026, 1, 1, tzinfo=UTC)
    assert rng_to == datetime(2026, 1, 8, tzinfo=UTC)
