"""Temporary orchestration ownership for overlapping file edits."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class FileOwnership:
    orchestration_run_id: UUID
    task_id: UUID
    relative_path: str
    ownership_type: str = "primary"


class FileOwnershipManager:
    def __init__(self) -> None:
        self._owners: dict[str, FileOwnership] = {}

    def acquire(self, ownership: FileOwnership) -> bool:
        path = ownership.relative_path.replace("\\", "/")
        current = self._owners.get(path)
        if current is not None and current.task_id != ownership.task_id:
            return False
        self._owners[path] = ownership
        return True

    def release_task(self, task_id: UUID) -> None:
        self._owners = {
            path: owner for path, owner in self._owners.items() if owner.task_id != task_id
        }

    def owner(self, relative_path: str) -> FileOwnership | None:
        return self._owners.get(relative_path.replace("\\", "/"))

    def snapshot(self) -> tuple[FileOwnership, ...]:
        return tuple(self._owners.values())
