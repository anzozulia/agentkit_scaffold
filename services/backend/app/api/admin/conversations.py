"""Admin conversations endpoints — Phase 6 REST-01 + REST-02 / D-26..D-30 + D-40.

Two read-only endpoints mounted under authenticated_router (inherits
Depends(get_current_admin) per Phase 3 D-10):

- GET /api/admin/conversations            — list + filter + paginate
- GET /api/admin/conversations/{id}       — full detail (turns + tool_calls + chatkit_items)

Handler-thin / repo-fat: SQL lives in ConversationRepo per D-49.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status

from app.api.admin.schemas import (
    ConversationDetailResponse,
    ConversationListResponse,
)
from app.db import SessionDep
from app.persistence.repos.conversation import ConversationRepo

router = APIRouter(tags=["admin-conversations"])


@router.get("", response_model=ConversationListResponse)
async def list_conversations(
    session: SessionDep,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: Annotated[datetime | None, Query()] = None,
    status_filter: Annotated[
        Literal["active", "ended"] | None,
        Query(alias="status"),
    ] = None,
    has_tool_calls: Annotated[bool | None, Query()] = None,
    agent: Annotated[str | None, Query()] = None,
    user_name: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> ConversationListResponse:
    """List conversations with optional filters and pagination (REST-01).

    All filters optional; defaults: page=1, page_size=50 per D-29.
    Pagination response shape per D-30: {items, page, page_size, total, has_next}.
    Default sort: last_activity_at DESC (D-28; enforced in ConversationRepo).
    """
    items, total = await ConversationRepo(session).list_with_filters(
        from_=from_,
        to=to,
        status=status_filter,
        has_tool_calls=has_tool_calls,
        agent=agent,
        user_name=user_name,
        page=page,
        page_size=page_size,
    )
    return ConversationListResponse(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        has_next=(page * page_size) < total,
    )


@router.get("/{conv_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conv_id: uuid.UUID,
    session: SessionDep,
) -> ConversationDetailResponse:
    """Full conversation detail with embedded turns + tool_calls (REST-02 / D-40).

    Returns 404 if the conversation does not exist (or its org_id doesn't match
    SINGLE_TENANT_ORG_ID — same status code; no enumeration vector).
    """
    detail = await ConversationRepo(session).get_full_detail(conv_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="conversation not found",
        )
    return detail
