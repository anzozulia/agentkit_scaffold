"""Admin stats endpoint — Phase 6 REST-05 / D-31..D-34, D-54..D-55.

Single endpoint:
- GET /api/admin/stats/overview — aggregated dashboard data for a configurable
  time range and granularity. Validates ?range=24h|7d|30d|custom; for custom,
  ?from and ?to are required. ?granularity=hour|day; defaults per range
  (24h → hour; 7d/30d → day; custom → hour).

Mounted under authenticated_router (inherits Depends(get_current_admin) per
Phase 3 D-10).

Handler-thin / repo-fat: aggregation SQL lives in StatsRepo per D-49.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query

from app.api.admin.schemas import StatsOverviewResponse
from app.db import SessionDep
from app.persistence.repos.stats import StatsRepo

router = APIRouter(tags=["admin-stats"])


@router.get("/overview", response_model=StatsOverviewResponse)
async def get_overview(
    session: SessionDep,
    range_str: Annotated[
        Literal["24h", "7d", "30d", "custom"],
        Query(alias="range"),
    ] = "24h",
    granularity: Annotated[
        Literal["hour", "day"] | None,
        Query(),
    ] = None,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: Annotated[datetime | None, Query()] = None,
) -> StatsOverviewResponse:
    """Aggregate dashboard data (REST-05).

    Range/granularity defaults (D-31):
    - 24h → granularity=hour
    - 7d  → granularity=day
    - 30d → granularity=day
    - custom → granularity=hour (default if not provided); from + to BOTH required.

    Returns StatsOverviewResponse with KPIs, volume, latency, tool_usage,
    durations, and comparison_period blocks (D-31).

    Implementation note: `now` is captured here at handler boundary and passed
    to StatsRepo for deterministic test injection.

    Errors:
    - 422 when range=custom is missing ?from or ?to (raised inside the repo
      via ValueError, mapped here to FastAPI's standard 422 response).
    """
    try:
        return await StatsRepo(session).overview(
            range_str=range_str,
            granularity=granularity,
            from_=from_,
            to=to,
            now=datetime.now(UTC),
        )
    except ValueError as e:
        # FastAPI 0.135+ renamed the const to HTTP_422_UNPROCESSABLE_CONTENT;
        # use the canonical 422 integer to remain stable across versions.
        raise HTTPException(status_code=422, detail=str(e)) from e
