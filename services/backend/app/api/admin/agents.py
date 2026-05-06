"""Admin agents endpoints — Phase 6 REST-03 + REST-04 / D-42..D-44.

Three endpoints mounted under authenticated_router (inherits Depends(get_current_admin)):

- GET   /api/admin/agents           — list 4 seeded agent_configs rows (D-43)
- GET   /api/admin/agents/models    — sibling endpoint exposing app.state.available_models (D-44)
- PATCH /api/admin/agents/{key}     — partial update of model/instructions (D-42); validates
                                       model against app.state.available_models server-side.

Validation strategy (D-42 / RESEARCH §Open Questions Q3): handler-side, NOT a Pydantic
field_validator — Pydantic field_validators can't access request.app.state cleanly. The
handler reads available_models and returns 422 with structured loc/msg/type when model
is unknown. Phase 7 FE renders the error message in the agent-edit form's model dropdown.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

from app.agents.repo import AgentRepo
from app.api.admin.schemas import (
    AgentConfigResponse,
    AgentConfigUpdateRequest,
    AvailableModelsResponse,
)
from app.auth.dependencies import AdminDep
from app.db import SessionDep
from app.persistence.models.agent_config import AgentConfig

router = APIRouter(tags=["admin-agents"])


# Display-name → role mapping derived from Phase 5 D-22 seed values.
# Researcher delegated this to plan-write (D-43): expose role server-side
# rather than derive on FE — keeps Phase 7 AGNT-01 column simple.
_ROLE_BY_KEY: dict[str, str] = {
    "triage": "Triage",
    "order": "Order Lookup",
    "catalog": "Catalog",
    "returns": "Returns",
}


def _to_response(row: AgentConfig) -> AgentConfigResponse:
    """Map AgentConfig ORM row to response model with derived role field."""
    return AgentConfigResponse(
        key=row.key,
        display_name=row.display_name,
        role=_ROLE_BY_KEY.get(row.key, row.display_name),
        model=row.model,
        instructions=row.instructions,
        updated_at=row.updated_at,
        updated_by_admin_id=row.updated_by_admin_id,
    )


@router.get("", response_model=list[AgentConfigResponse])
async def list_agents(session: SessionDep) -> list[AgentConfigResponse]:
    """List configured agents (D-43). Not paginated — only 4 rows in v1.

    Returns empty list if `make seed-agents` has not been run.
    """
    rows = await AgentRepo(session).list_all()
    return [_to_response(r) for r in rows]


@router.get("/models", response_model=AvailableModelsResponse)
async def list_available_models(request: Request) -> AvailableModelsResponse:
    """Direct passthrough of app.state.available_models (D-44).

    Phase 5 D-14 populates this at startup with /v1/models filter +
    offline fallback ["gpt-5.4", "gpt-5.4-mini"]. Phase 7 admin frontend
    fetches once on entering the Agents page; TanStack caches under key
    ['agents', 'models'].
    """
    available: list[str] = list(request.app.state.available_models)
    return AvailableModelsResponse(available_models=available)


@router.get("/{key}", response_model=AgentConfigResponse)
async def get_agent(key: str, session: SessionDep) -> AgentConfigResponse:
    """REST-03 GET-by-key (Phase 7.2 item 18): returns one agent_configs row by natural string key.

    Reuses AgentRepo.get_by_key (already org_id-filtered per ADR 0001).
    Phase 7 admin FE Edit.tsx (services/admin-frontend/src/pages/Agents/Edit.tsx:51)
    consumes this for the populate-query. Without this handler the FE call returns
    405 Method Not Allowed because FastAPI matches `/agents/{key}` to the PATCH-only
    `PATCH /{key}` registration. Restoring the GET unblocks the admin Edit flow.
    """
    row = await AgentRepo(session).get_by_key(key)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"agent '{key}' not found",
        )
    return _to_response(row)


@router.patch("/{key}", response_model=AgentConfigResponse)
async def patch_agent(
    key: str,
    body: AgentConfigUpdateRequest,
    admin: AdminDep,
    session: SessionDep,
    request: Request,
) -> AgentConfigResponse:
    """Partial update of model/instructions for one agent (D-42 / REST-04).

    Validation:
    - Body uses extra='forbid' (Pydantic) — extra fields → 422 automatically.
    - At least one of {model, instructions} must be present (handler enforces).
    - If `model` is provided, it MUST appear in app.state.available_models.
    - If `instructions` is provided, it must be a non-empty string.

    On success: writes updated_at = now(UTC) + updated_by_admin_id = admin.id.
    Returns the full updated row (response_model=AgentConfigResponse).
    Phase 5 AgentFactory rebuilds the graph per request, so the next user
    message picks up the new config without a backend restart (AI-05 / AGNT-05).
    """
    if body.model is None and body.instructions is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[
                {
                    "loc": ["body"],
                    "msg": "at least one of 'model' or 'instructions' must be provided",
                    "type": "value_error.missing_update_field",
                }
            ],
        )

    if body.model is not None:
        available: list[str] = list(request.app.state.available_models)
        if body.model not in available:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=[
                    {
                        "loc": ["body", "model"],
                        "msg": "model not in available_models",
                        "type": "value_error.model_not_available",
                    }
                ],
            )

    if body.instructions is not None and body.instructions.strip() == "":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[
                {
                    "loc": ["body", "instructions"],
                    "msg": "instructions must be a non-empty string",
                    "type": "value_error.empty_instructions",
                }
            ],
        )

    updated = await AgentRepo(session).update_by_key(
        key,
        model=body.model,
        instructions=body.instructions,
        admin_id=admin.id,
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"agent '{key}' not found",
        )
    return _to_response(updated)
