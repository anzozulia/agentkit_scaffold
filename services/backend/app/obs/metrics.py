"""Prometheus collectors — registered at lifespan startup with zero values.

D-12 (Pitfall #18): every collector is registered NOW so Grafana panels
provisioned in Phase 8 never show 'no data'. Phase 5 PersistRunHooks adds the
real observations; the collector definitions stay here.

Phase 3 fires only `db_pool_in_use` (populated by a 5s tick task launched in
main.py lifespan). The other 5 are zero-observation in Phase 3.

Buckets per ARCHITECTURE 7.2.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from prometheus_client import Counter, Gauge, Histogram

if TYPE_CHECKING:
    from fastapi import FastAPI

# Per ARCHITECTURE 7.2 — DO NOT change without coordinating Phase 8 Grafana provisioning.
TURN_BUCKETS: tuple[float, ...] = (0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 60.0)
TOOL_BUCKETS: tuple[float, ...] = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)


# ---- Live in Phase 3 ----
# DB pool gauge — populated by a 5s tick task launched in main.py lifespan.
db_pool_in_use = Gauge(
    "db_pool_in_use",
    "Current number of in-use connections in the SQLAlchemy async pool.",
)


# ---- Phase 5 RunHooks observes — registered in Phase 3 with zero values (Pitfall #18) ----

ai_turn_duration_seconds = Histogram(
    "ai_turn_duration_seconds",
    "AI turn (prompt -> final) duration in seconds.",
    labelnames=("agent",),
    buckets=TURN_BUCKETS,
)

ai_tool_call_duration_seconds = Histogram(
    "ai_tool_call_duration_seconds",
    "Tool-call duration in seconds.",
    labelnames=("tool", "status"),
    buckets=TOOL_BUCKETS,
)

conversations_total = Counter(
    "conversations_total",
    "Total conversations created.",
)

turns_total = Counter(
    "turns_total",
    "Total AI turns processed.",
    labelnames=("agent",),
)

tool_calls_total = Counter(
    "tool_calls_total",
    "Total tool calls processed.",
    labelnames=("tool", "status"),
)


# WR-07: ConversationBus drops — Phase 6 admin WS reviewers need a signal
# distinguishing "no subscriber connected" (early-events lossy-by-design) from
# "queue full" (slow consumer).
bus_events_dropped_total = Counter(
    "bus_events_dropped_total",
    "Total ConversationBus events dropped before delivery.",
    labelnames=("reason", "event_type"),
)


def register(app: FastAPI) -> None:
    """Mount /metrics + the prometheus-fastapi-instrumentator stock HTTP metrics.

    Called from main.py lifespan startup. The DB pool tick is launched as a
    separate lifespan task — see Plan 08 main.py.

    The Instrumentator must be `.instrument(app)` BEFORE `.expose(app, ...)`;
    expose() mounts /metrics on the FastAPI app.
    """
    from prometheus_fastapi_instrumentator import Instrumentator

    Instrumentator().instrument(app).expose(app, endpoint="/metrics")
