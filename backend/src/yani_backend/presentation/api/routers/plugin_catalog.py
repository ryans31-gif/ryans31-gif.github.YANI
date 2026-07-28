"""Plugin catalog and validation endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from yani_backend.application.plugins.exceptions import PluginPermissionError
from yani_backend.application.plugins.manager import PluginManager
from yani_backend.application.plugins.schemas import (
    InstalledPluginResponse,
    PluginInstallRequest,
    PluginInstallResponse,
)
from yani_backend.application.security import AuthPrincipal
from yani_backend.application.services.plugin_catalog_service import PluginCatalogService
from yani_backend.presentation.api.dependencies import (
    get_current_principal,
    get_current_user_id,
    get_plugin_catalog_service,
    get_plugin_manager,
)

router = APIRouter(prefix="/plugin-catalog", tags=["plugin-catalog"])


class PublishRequest(BaseModel):
    plugin_id: str = Field(min_length=3, max_length=180)
    package_base64: str = Field(min_length=1)
    manifest: dict[str, object]


class YankRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


def _require_catalog_role(principal: AuthPrincipal, *roles: str) -> None:
    if not principal.roles.intersection(roles):
        raise PluginPermissionError("catalog operation requires an authorized publisher role")


@router.get("", response_model=list[InstalledPluginResponse])
async def catalog(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> list[InstalledPluginResponse]:
    return list(await manager.list(user_id))


@router.post("/validate-package", response_model=PluginInstallResponse)
async def validate_package(
    payload: PluginInstallRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[PluginManager, Depends(get_plugin_manager)],
) -> PluginInstallResponse:
    return await manager.preview(user_id, payload)


@router.get("/metadata")
async def catalog_metadata(
    _user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[PluginCatalogService, Depends(get_plugin_catalog_service)],
) -> dict[str, dict[str, object]]:
    return service.metadata()


@router.post("/publish")
async def publish_package(
    payload: PublishRequest,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    service: Annotated[PluginCatalogService, Depends(get_plugin_catalog_service)],
) -> dict[str, dict[str, object]]:
    _require_catalog_role(principal, "plugin_publisher", "admin")
    return service.publish(payload.plugin_id, payload.package_base64, payload.manifest)


@router.post("/{plugin_id}/yank")
async def yank_package(
    plugin_id: str,
    payload: YankRequest,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    service: Annotated[PluginCatalogService, Depends(get_plugin_catalog_service)],
) -> dict[str, dict[str, object]]:
    _require_catalog_role(principal, "admin")
    return service.yank(plugin_id, payload.reason)
