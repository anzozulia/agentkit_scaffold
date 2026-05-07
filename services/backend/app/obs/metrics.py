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


# ---- Phase 7.4 D-10 / AI-SPEC §7 — replay store + cap-path observability ----
# Naming: phase74_* namespace to avoid collision with Phase 5/6 metric names.
# Buckets per AI-SPEC §7 (which widens CONTEXT D-10 buckets per RESEARCH).
# DO NOT change without coordinating Phase 8 Grafana provisioning.

PHASE74_REPLAY_ITEM_COUNT_BUCKETS: tuple[float, ...] = (
    1.0, 5.0, 10.0, 25.0, 50.0, 100.0, 250.0, 500.0, 1000.0,
)
PHASE74_ASSEMBLY_DURATION_BUCKETS: tuple[float, ...] = (
    1.0, 5.0, 10.0, 25.0, 50.0, 100.0, 250.0, 500.0,
)
PHASE74_INPUT_TOKEN_BUCKETS: tuple[float, ...] = (
    1_000.0, 5_000.0, 10_000.0, 25_000.0, 50_000.0,
    100_000.0, 250_000.0, 500_000.0, 1_000_000.0,
)

# M1: Counter — guardrail trips. Drives the AI-SPEC §6 online-guardrail SLO
# AND the D-06 reactive-cap counter increment in Plan 03's except arm.
phase74_input_shape_violations_total = Counter(
    "phase74_input_shape_violations_total",
    "Input-shape guardrail violations: G1 (identity_leak), G2 (orphan_call), "
    "or D-06 (context_length_exceeded). Drives the page-worthy alert in v1.",
    labelnames=("reason",),
)

# M2: Histogram — replay input-list size. Drives the v1.5 truncation decision.
phase74_replay_input_items_count = Histogram(
    "phase74_replay_input_items_count",
    "Per Runner.run_streamed call: count of items in the assembled input= list. "
    "Distribution drives 'when do we need to truncate?' (AI-SPEC §4).",
    labelnames=("agent_name",),
    buckets=PHASE74_REPLAY_ITEM_COUNT_BUCKETS,
)

# M3: Counter — RunItem types persisted. Validates the D-04 YAGNI assumption.
phase74_persisted_run_items_total = Counter(
    "phase74_persisted_run_items_total",
    "Per RunItemRepo.bulk_insert invocation: increments per-item_type. Tells us "
    "in production what RunItem subtypes the seeded agents actually emit.",
    labelnames=("item_type",),
)

# M4: Histogram — assembly latency. Cost of the new code path.
phase74_input_assembly_duration_ms = Histogram(
    "phase74_input_assembly_duration_ms",
    "Per build_input_for_run call: wall-clock time to assemble the input list "
    "from persisted run-items (RunItemRepo.load_for_replay + projection).",
    buckets=PHASE74_ASSEMBLY_DURATION_BUCKETS,
)

# M5: Histogram — input token count. Cost projection signal for forks.
phase74_response_input_token_count = Histogram(
    "phase74_response_input_token_count",
    "Per Runner.run_streamed call: input-token-count reported by the Responses "
    "API (read from result.context_wrapper.usage.input_tokens). Drives §4 "
    "compaction-trigger decision.",
    labelnames=("model",),
    buckets=PHASE74_INPUT_TOKEN_BUCKETS,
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
