"""Environment registry contracts."""

from yani_backend.application.operations.manager import OperationsManager
from yani_backend.application.operations.schemas import EnvironmentResponse


def list_environments(manager: OperationsManager) -> list[EnvironmentResponse]:
    return manager.environments()
