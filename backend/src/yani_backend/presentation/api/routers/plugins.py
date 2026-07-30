"""Authenticated plugin-center lifecycle endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from yani_backend.application.errors import ResourceNotFoundError
from yani_backend.application.plugins.manager import PluginManager
from yani_backend.application.plugins.schemas import (
    HealthStatus,
    InstalledPluginResponse,
    PermissionDecision,
    PluginHealthResponse,
    PluginInstallRequest,
    PluginInstallResponse,
)
from yani_backend.presentation.api.dependencies import get_current_user_id, get_plugin_manager

router = APIRouter(prefix="/plugins", tags=["plugins"])


class PermissionPatch(BaseModel):
    decisions: dict[str, PermissionDecision] = Field(default_factory=dict)


class UninstallRequest(BaseModel):
    delete_data: bool = False


@router.get("", response_model=list[InstalledPluginResponse])
async def list_plugins(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> list[InstalledPluginResponse]:
    return list(await manager.list(user_id))


@router.get("/{plugin_id}", response_model=InstalledPluginResponse)
async def get_plugin(
    plugin_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> InstalledPluginResponse:
    for item in await manager.list(user_id):
        if item.plugin_id == plugin_id:
            return item
    raise ResourceNotFoundError("Plugin", plugin_id)


@router.post("/install", response_model=PluginInstallResponse, status_code=status.HTTP_202_ACCEPTED)
async def install_plugin(
    payload: PluginInstallRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> PluginInstallResponse:
    return await manager.install(user_id, payload)


@router.post("/{plugin_id}/enable", response_model=InstalledPluginResponse)
async def enable_plugin(
    plugin_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> InstalledPluginResponse:
    return await manager.set_enabled(plugin_id, user_id, True)


@router.post("/{plugin_id}/disable", response_model=InstalledPluginResponse)
async def disable_plugin(
    plugin_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> InstalledPluginResponse:
    return await manager.set_enabled(plugin_id, user_id, False)


@router.post("/{plugin_id}/uninstall", status_code=status.HTTP_204_NO_CONTENT)
async def uninstall_plugin(
    plugin_id: str,
    payload: UninstallRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> None:
    await manager.uninstall(plugin_id, user_id, delete_data=payload.delete_data)


@router.post("/{plugin_id}/rollback", response_model=InstalledPluginResponse)
async def rollback_plugin(
    plugin_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> InstalledPluginResponse:
    return await manager.rollback(plugin_id, user_id)


@router.post(
    "/{plugin_id}/update",
    response_model=PluginInstallResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def update_plugin(
    plugin_id: str,
    payload: PluginInstallRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> PluginInstallResponse:
    return await manager.update(plugin_id, user_id, payload)


@router.get("/{plugin_id}/permissions")
async def plugin_permissions(
    plugin_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> list[dict[str, object]]:
    plugin = await manager._get(plugin_id, user_id)
    return [
        grant.__dict__
        for grant in await manager._repository.list_permissions(plugin[0].id, user_id)
    ]


@router.patch("/{plugin_id}/permissions")
async def patch_plugin_permissions(
    plugin_id: str,
    payload: PermissionPatch,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> InstalledPluginResponse:
    return await manager.set_permissions(plugin_id, user_id, payload.decisions)


@router.get("/{plugin_id}/health")
async def plugin_health(
    plugin_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> PluginHealthResponse:
    installed, _ = await manager._get(plugin_id, user_id)
    health = await manager._repository.latest_health(installed.id, user_id)
    if health is None:
        raise ResourceNotFoundError("Plugin health", plugin_id)
    return PluginHealthResponse(
        plugin_id=plugin_id,
        status=HealthStatus(health.status),
        latency_ms=health.latency_ms,
        failure_count=installed.failure_count,
        crash_count=installed.crash_count,
        safe_error_message=health.safe_error_message,
        checked_at=health.checked_at,
    )


@router.get("/{plugin_id}/audit")
async def plugin_audit(
    plugin_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> list[dict[str, object]]:
    installed, _ = await manager._get(plugin_id, user_id)
    return [
        {key: value for key, value in item.__dict__.items() if key != "_sa_instance_state"}
        for item in await manager._repository.list_audit(installed.id, user_id)
    ]


@router.get("/{plugin_id}/dependencies")
async def plugin_dependencies(
    plugin_id: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> list[dict[str, object]]:
    _installed, package = await manager._get(plugin_id, user_id)
    return list(package.manifest.get("dependencies", [])) if package.manifest else []
