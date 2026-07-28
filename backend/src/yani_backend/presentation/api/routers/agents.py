"""Authenticated specialist-agent registry endpoints."""

from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from yani_backend.application.errors import ResourceNotFoundError
from yani_backend.application.orchestration.manager import OrchestrationManager
from yani_backend.presentation.api.dependencies import (
    get_current_user_id,
    get_orchestration_manager,
)
from yani_backend.presentation.api.schemas.orchestration import AgentPatch, AgentResponse

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("", response_model=list[AgentResponse])
async def list_agents(
    _user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> list[AgentResponse]:
    return [AgentResponse.model_validate(asdict(item)) for item in await manager.list_agents()]


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(
    agent_id: UUID,
    _user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> AgentResponse:
    item = next((item for item in await manager.list_agents() if item.id == agent_id), None)
    if item is None:
        raise ResourceNotFoundError("AgentDefinition", str(agent_id))
    return AgentResponse.model_validate(asdict(item))


@router.patch("/{agent_id}", response_model=AgentResponse)
async def patch_agent(
    agent_id: UUID,
    payload: AgentPatch,
    _user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> AgentResponse:
    changes = payload.model_dump(exclude_unset=True)
    updated = await manager.update_agent(
        agent_id, enabled=changes.get("enabled"), model_name=changes.get("model_name")
    )
    return AgentResponse.model_validate(asdict(updated))
