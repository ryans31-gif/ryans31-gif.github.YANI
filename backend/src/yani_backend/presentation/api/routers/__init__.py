"""API router composition."""

from fastapi import APIRouter

from yani_backend.presentation.api.routers.agent_tasks import router as agent_tasks_router
from yani_backend.presentation.api.routers.agents import router as agents_router
from yani_backend.presentation.api.routers.approvals import router as approvals_router
from yani_backend.presentation.api.routers.auth import router as auth_router
from yani_backend.presentation.api.routers.chat import router as chat_router
from yani_backend.presentation.api.routers.conflicts import router as conflicts_router
from yani_backend.presentation.api.routers.conversations import router as conversations_router
from yani_backend.presentation.api.routers.execution import router as execution_router
from yani_backend.presentation.api.routers.execution_stream import router as execution_stream_router
from yani_backend.presentation.api.routers.health import router as health_router
from yani_backend.presentation.api.routers.memory import router as memory_router
from yani_backend.presentation.api.routers.operations import router as operations_router
from yani_backend.presentation.api.routers.orchestration_stream import (
    router as orchestration_stream_router,
)
from yani_backend.presentation.api.routers.orchestrations import router as orchestrations_router
from yani_backend.presentation.api.routers.permissions import router as permissions_router
from yani_backend.presentation.api.routers.plugin_catalog import router as plugin_catalog_router
from yani_backend.presentation.api.routers.plugin_updates import router as plugin_updates_router
from yani_backend.presentation.api.routers.plugins import router as plugins_router
from yani_backend.presentation.api.routers.projects import router as projects_router
from yani_backend.presentation.api.routers.roles import router as roles_router
from yani_backend.presentation.api.routers.tasks import router as tasks_router
from yani_backend.presentation.api.routers.users import router as users_router

api_router = APIRouter()
for router in (
    health_router,
    memory_router,
    agents_router,
    orchestrations_router,
    agent_tasks_router,
    conflicts_router,
    orchestration_stream_router,
    execution_router,
    approvals_router,
    execution_stream_router,
    auth_router,
    users_router,
    projects_router,
    conversations_router,
    chat_router,
    tasks_router,
    roles_router,
    permissions_router,
    plugins_router,
    plugin_catalog_router,
    plugin_updates_router,
    operations_router,
):
    api_router.include_router(router)

__all__ = ["api_router"]
