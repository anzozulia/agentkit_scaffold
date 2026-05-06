"""Integration tests for GET /api/admin/stats/overview — Phase 6 Plan 06-05 contract.

Covers:
- Response shape (D-31): range, kpis, volume, latency, tool_usage, durations,
  comparison_period
- p50_ms / p95_ms via percentile_cont (D-32)
- delta_pct math (D-33): rounded to 2dp; null when previous == 0
- Volume bucket alignment to date_trunc (D-54)
- Tool-usage shape [{tool, count, error_count}] (D-55)
- Range parsing: 24h, 7d, 30d, custom; custom requires from+to
- kpi_sparklines D-24 reconciliation option (a) — Phase 7 Plan 07-08:
  6 bucketed series (total_conversations, total_messages,
  avg_messages_per_conversation, avg_duration_ms, p50_turn_latency_ms,
  p95_turn_latency_ms); each bucket = SparklineBucket(t, value: float | None);
  bucket alignment matches volume.buckets (date_trunc by granularity);
  Pitfall F float-cast applied to percentile_cont rows.
"""
from __future__ import annotations

import uuid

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
    """REST-05 / D-31: response has all 7 top-level blocks (+ kpi_sparklines D-24)."""
    resp = await client.get(
        "/api/admin/stats/overview", headers=_bearer(valid_admin_jwt)
    )
    assert resp.status_code == 200, f"unexpected: {resp.status_code} body={resp.text}"
    body = resp.json()
    # Phase 7 plan 07-08: kpi_sparklines added per D-24.
    assert set(body.keys()) == {
        "range",
        "kpis",
        "volume",
        "latency",
        "tool_usage",
        "durations",
        "comparison_period",
        "kpi_sparklines",
    }
    # Default range = 24h with granularity=hour.
    assert body["range"]["granularity"] == "hour"
    # comparison_period 'to' must equal range 'from' (same-window-immediately-prior).
    cp_to = datetime.fromisoformat(body["comparison_period"]["to"].replace("Z", "+00:00"))
    range_from = datetime.fromisoformat(body["range"]["from"].replace("Z", "+00:00"))
    assert cp_to == range_from, "comparison period 'to' must equal range 'from'"
    # kpi_sparklines must contain all 6 D-24 series (Phase 7 plan 07-08).
    assert isinstance(body["kpi_sparklines"], dict)
    assert set(body["kpi_sparklines"].keys()) == {
        "total_conversations",
        "total_messages",
        "avg_messages_per_conversation",
        "avg_duration_ms",
        "p50_turn_latency_ms",
        "p95_turn_latency_ms",
    }
    # Each series is a list of SparklineBucket {t, value: float | None}.
    for series_name, buckets in body["kpi_sparklines"].items():
        assert isinstance(buckets, list), f"{series_name} not a list"
        for bucket in buckets:
            assert set(bucket.keys()) == {"t", "value"}, (
                f"{series_name} bucket shape wrong: {bucket}"
            )
            assert isinstance(bucket["t"], str)
            assert bucket["value"] is None or isinstance(bucket["value"], (int, float))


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
    conv = Conversation(user_name="StatsConv", customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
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
            customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
            is_new_customer=True,
        )
        for i in range(2)
    ] + [
        Conversation(
            user_name=f"Cur{i}",
            created_at=cur_start + timedelta(minutes=30 + i),
            customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
            is_new_customer=True,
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
                customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
                is_new_customer=True,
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
            user_name=f"V{i}", created_at=base + timedelta(minutes=10 * i),
            customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
            is_new_customer=True,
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
                user_name=f"D{i}", created_at=base + timedelta(hours=i),
                customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
                is_new_customer=True,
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


# ============================================================================
# Phase 7 Plan 07-08 — kpi_sparklines (D-24 reconciliation option (a))
# 6 bucketed series; each bucket = SparklineBucket(t, value: float | None).
# ============================================================================


@pytest.mark.asyncio
async def test_overview_kpi_sparklines_total_conversations_matches_volume(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-24: kpi_sparklines.total_conversations bucket alignment matches volume.buckets.

    Both series count conversations created per bucket, just typed differently
    (volume.buckets[].count is int; kpi_sparklines.total_conversations[].value is
    float). Same date_trunc(granularity, conversations.created_at) keys + same
    org_id filter → must produce identical bucket times AND value-vs-count parity.

    Seed: 5 conversations spread across 3 hour-buckets in the last 24h.
    """
    base = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) - timedelta(
        hours=3
    )
    # 2 in bucket 0, 2 in bucket 1, 1 in bucket 2.
    conv_offsets = [
        (0, 5),
        (0, 25),
        (1, 5),
        (1, 25),
        (2, 5),
    ]
    session.add_all(
        [
            Conversation(
                user_name=f"Match{i}",
                created_at=base + timedelta(hours=h, minutes=m),
                customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
                is_new_customer=True,
            )
            for i, (h, m) in enumerate(conv_offsets)
        ]
    )
    await session.commit()

    resp = await client.get(
        "/api/admin/stats/overview?range=24h&granularity=hour",
        headers=_bearer(valid_admin_jwt),
    )
    body = resp.json()
    vol_buckets = body["volume"]["buckets"]
    spark_buckets = body["kpi_sparklines"]["total_conversations"]
    # Index by bucket time so order doesn't matter; both filtered by org_id +
    # date_trunc('hour', conversations.created_at) over the same window.
    vol_by_t = {b["t"]: b["count"] for b in vol_buckets}
    spark_by_t = {b["t"]: b["value"] for b in spark_buckets}
    assert set(vol_by_t.keys()) == set(spark_by_t.keys()), (
        f"bucket time alignment mismatch: vol={list(vol_by_t.keys())} "
        f"spark={list(spark_by_t.keys())}"
    )
    for t, count in vol_by_t.items():
        assert spark_by_t[t] == count, (
            f"bucket {t}: volume.count={count} vs sparkline.value={spark_by_t[t]}"
        )


@pytest.mark.asyncio
async def test_overview_kpi_sparklines_total_messages_bucketed_correctly(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-24: kpi_sparklines.total_messages counts turns per bucket via
    date_trunc(granularity, turns.started_at).

    Seed: 1 conversation with 2 turns in bucket A and 3 turns in bucket B
    (different hour-buckets). Sparkline must report value=2 in bucket A and
    value=3 in bucket B.
    """
    bucket_a = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) - timedelta(
        hours=4
    )
    bucket_b = bucket_a + timedelta(hours=1)
    conv = Conversation(user_name="MsgBucketed", created_at=bucket_a, customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    session.add(conv)
    await session.flush()
    # 2 turns in bucket A.
    for i in range(2):
        session.add(
            Turn(
                conversation_id=conv.id,
                agent_name="TriageAgent",
                role="assistant",
                content=f"a{i}",
                started_at=bucket_a + timedelta(minutes=10 + i),
                completed_at=bucket_a + timedelta(minutes=10 + i, milliseconds=50),
                duration_ms=50,
                model="gpt-5.4",
            )
        )
    # 3 turns in bucket B.
    for i in range(3):
        session.add(
            Turn(
                conversation_id=conv.id,
                agent_name="TriageAgent",
                role="assistant",
                content=f"b{i}",
                started_at=bucket_b + timedelta(minutes=10 + i),
                completed_at=bucket_b + timedelta(minutes=10 + i, milliseconds=60),
                duration_ms=60,
                model="gpt-5.4",
            )
        )
    await session.commit()

    resp = await client.get(
        "/api/admin/stats/overview?range=24h&granularity=hour",
        headers=_bearer(valid_admin_jwt),
    )
    body = resp.json()
    spark = body["kpi_sparklines"]["total_messages"]
    by_t = {b["t"]: b["value"] for b in spark}
    # Truncated bucket keys should land at the hour boundaries.
    a_iso = bucket_a.isoformat().replace("+00:00", "Z")
    b_iso = bucket_b.isoformat().replace("+00:00", "Z")
    # Allow either Z or +00:00 form — the wire shape is one of these per Pydantic.
    a_alt = bucket_a.isoformat()
    b_alt = bucket_b.isoformat()
    a_value = by_t.get(a_iso, by_t.get(a_alt))
    b_value = by_t.get(b_iso, by_t.get(b_alt))
    assert a_value == 2, (
        f"bucket A expected 2 turns, got value={a_value}; series={spark}"
    )
    assert b_value == 3, (
        f"bucket B expected 3 turns, got value={b_value}; series={spark}"
    )


@pytest.mark.asyncio
async def test_overview_kpi_sparklines_p50_returns_float_not_decimal(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """Pitfall F: percentile_cont returns Postgres numeric → asyncpg Decimal.

    The repo MUST coerce via float() at the boundary so JSON serialization
    works (Pydantic float | None field). Symptom of regression: response
    body contains Decimal-shaped strings or 500 from Decimal-not-JSON-serializable.

    Seed: 5 turns with deterministic durations in one hour-bucket → p50 sparkline
    bucket value MUST be a float (not Decimal, not int) and approximately equal
    the median.
    """
    bucket = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) - timedelta(
        hours=2
    )
    conv = Conversation(user_name="PercentileFloat", created_at=bucket, customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'), is_new_customer=True)
    session.add(conv)
    await session.flush()
    durations = [10, 20, 30, 40, 100]
    for i, dur in enumerate(durations):
        session.add(
            Turn(
                conversation_id=conv.id,
                agent_name="TriageAgent",
                role="assistant",
                content=f"t{i}",
                started_at=bucket + timedelta(minutes=10 + i),
                completed_at=bucket + timedelta(minutes=10 + i, milliseconds=dur),
                duration_ms=dur,
                model="gpt-5.4",
            )
        )
    await session.commit()

    resp = await client.get(
        "/api/admin/stats/overview?range=24h&granularity=hour",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200, f"500 likely Pitfall F regression: {resp.text}"
    body = resp.json()
    p50_spark = body["kpi_sparklines"]["p50_turn_latency_ms"]
    # Find the bucket containing our seeded turns.
    matching = [b for b in p50_spark if b["value"] is not None and b["value"] > 0]
    assert matching, f"expected at least one non-null p50 bucket; got {p50_spark}"
    # All non-null values must be JSON numbers (Python int/float after json.loads),
    # NOT strings (which is how a Decimal would surface if Pitfall F regressed).
    for b in matching:
        assert isinstance(b["value"], (int, float)), (
            f"p50 sparkline bucket value type is {type(b['value']).__name__}, "
            f"not int/float — Pitfall F regression? bucket={b}"
        )
    # The bucket containing our seeded turns must report the median.
    seed_bucket_value = next(
        (b["value"] for b in matching if b["value"] == pytest.approx(30.0, abs=0.5)),
        None,
    )
    assert seed_bucket_value is not None, (
        f"expected a bucket with p50 ≈ 30.0 from seeded durations [10,20,30,40,100]; "
        f"got {p50_spark}"
    )


@pytest.mark.asyncio
async def test_overview_kpi_sparklines_avg_duration_null_for_active_only_window(
    client: AsyncClient, session: AsyncSession, valid_admin_jwt: str
) -> None:
    """D-24: kpi_sparklines.avg_duration_ms only considers ended conversations.

    avg_duration_ms = AVG(EXTRACT(EPOCH FROM ended_at - created_at) * 1000)
    over conversations WHERE ended_at IS NOT NULL. When the window has only
    active conversations (ended_at IS NULL), the series MUST be either empty
    OR contain only buckets with value=None.
    """
    base = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) - timedelta(
        hours=2
    )
    # 3 active-only conversations (ended_at IS NULL).
    session.add_all(
        [
            Conversation(
                user_name=f"ActiveOnly{i}",
                created_at=base + timedelta(minutes=10 * i),
                customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
                is_new_customer=True,
            )
            for i in range(3)
        ]
    )
    await session.commit()

    resp = await client.get(
        "/api/admin/stats/overview?range=24h&granularity=hour",
        headers=_bearer(valid_admin_jwt),
    )
    body = resp.json()
    avg_dur_spark = body["kpi_sparklines"]["avg_duration_ms"]
    # Either zero rows (HAVING-style filter on ended_at omits empty buckets),
    # OR all rows have value=None.
    for b in avg_dur_spark:
        assert b["value"] is None, (
            f"expected None for buckets with no ended conversations; bucket={b}"
        )


# ============================================================================
# Phase 7.2 item 20 — duration KPI surfaces real numbers post-item-21 fix
# Phase 7.2 item 21 D-02 — stats path does NOT trigger lazy write
# ============================================================================


@pytest.mark.asyncio
async def test_avg_duration_ms_non_null_when_conversations_have_ended(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
) -> None:
    """Phase 7.2 item 20: the avg_duration_ms KPI reflects real durations once
    item 21's lazy write populates conversations.ended_at.

    Seeds 3 conversations with explicit ended_at = created_at + 5/10/15min so
    avg_duration_ms.current ≈ 600_000 ms (10min average). Tests the aggregate
    surface — not the lazy-write trigger (covered by Tests 1-4).
    """
    now = datetime.now(UTC)
    durations_min = [5, 10, 15]
    for d in durations_min:
        created = now - timedelta(hours=1)  # within current period
        conv = Conversation(
            user_name=f"User{d}min",
            created_at=created,
            last_activity_at=created + timedelta(minutes=d),
            ended_at=created + timedelta(minutes=d),
            customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
            is_new_customer=True,
        )
        session.add(conv)
    await session.commit()

    resp = await client.get(
        "/api/admin/stats/overview?range=24h&granularity=hour",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200
    body = resp.json()
    avg_ms = body["kpis"]["avg_duration_ms"]["current"]
    assert avg_ms is not None
    # 5+10+15 / 3 = 10 min = 600_000 ms; tolerance ±60s for any seeding slop.
    assert 540_000 <= avg_ms <= 660_000


@pytest.mark.asyncio
async def test_stats_overview_does_not_trigger_lazy_ended_at_write(
    client: AsyncClient,
    session: AsyncSession,
    valid_admin_jwt: str,
) -> None:
    """D-02 (Phase 7.2 item 21): the lazy write fires on per-conversation REST
    paths only — NOT on the aggregate stats path. The stats path is read-only.

    Seeds a conversation that WOULD be transitioned by the list/detail path
    (last_activity > 60min idle, ended_at IS NULL). Calls /api/admin/stats/overview.
    Expects ended_at to remain NULL afterwards (no lazy write fired).
    """
    last_activity = datetime.now(UTC) - timedelta(minutes=61)
    conv = Conversation(
        user_name="Eve",
        last_activity_at=last_activity,
        ended_at=None,
        customer_id=uuid.UUID('00000000-0000-0000-0000-000000000999'),
        is_new_customer=True,
    )
    session.add(conv)
    await session.commit()
    await session.refresh(conv)
    conv_id = conv.id

    resp = await client.get(
        "/api/admin/stats/overview?range=24h&granularity=hour",
        headers=_bearer(valid_admin_jwt),
    )
    assert resp.status_code == 200

    session.expire_all()
    refreshed = await session.get(Conversation, conv_id)
    assert refreshed is not None
    assert refreshed.ended_at is None  # NO lazy write — stats path is read-only
