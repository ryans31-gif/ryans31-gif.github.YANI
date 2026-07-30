"""Release metadata contracts."""

from yani_backend.application.operations.manager import OperationsManager
from yani_backend.application.operations.schemas import Release


def list_releases(manager: OperationsManager) -> list[Release]:
    return manager.releases()
