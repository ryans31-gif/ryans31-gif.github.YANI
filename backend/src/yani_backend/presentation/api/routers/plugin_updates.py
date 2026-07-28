"""Plugin update discovery endpoint."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from yani_backend.application.plugins.manager import PluginManager
from yani_backend.application.plugins.schemas import InstalledPluginResponse
from yani_backend.presentation.api.dependencies import get_current_user_id, get_plugin_manager

router = APIRouter(prefix="/plugin-updates", tags=["plugin-updates"])


@router.get("", response_model=list[InstalledPluginResponse])
async def updates(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> list[InstalledPluginResponse]:
    return [item for item in await manager.list(user_id) if item.status == "update_available"]
