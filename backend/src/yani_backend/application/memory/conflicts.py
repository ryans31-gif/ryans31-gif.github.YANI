"""Conservative conflict detection for project decisions and requirements."""

from dataclasses import dataclass
from typing import ClassVar
from uuid import UUID

from yani_backend.application.memory.schemas import MemoryCandidate, MemoryRecord, MemoryStatus


@dataclass(frozen=True, slots=True)
class MemoryConflict:
    existing_id: UUID
    existing_title: str
    proposed_title: str
    memory_type: str
    reason: str


class ConflictDetector:
    """Find likely disagreements without silently choosing an authoritative source."""

    _CONFLICT_TYPES: ClassVar[set[str]] = {
        "requirement",
        "constraint",
        "architecture_decision",
        "technology_choice",
        "deployment_detail",
        "task",
    }

    def find(
        self, existing: tuple[MemoryRecord, ...], candidate: MemoryCandidate
    ) -> tuple[MemoryConflict, ...]:
        if candidate.proposed_type.value not in self._CONFLICT_TYPES:
            return ()
        title_words = {
            word.lower().strip(".,:;()[]{}") for word in candidate.title.split() if len(word) > 2
        }
        conflicts: list[MemoryConflict] = []
        for record in existing:
            if record.status in {
                MemoryStatus.DELETED,
                MemoryStatus.SUPERSEDED,
                MemoryStatus.ARCHIVED,
            }:
                continue
            if record.memory_type.value != candidate.proposed_type.value:
                continue
            existing_words = {
                word.lower().strip(".,:;()[]{}") for word in record.title.split() if len(word) > 2
            }
            if not title_words.intersection(existing_words):
                continue
            if record.content.strip().casefold() == candidate.content.strip().casefold():
                continue
            conflicts.append(
                MemoryConflict(
                    record.id,
                    record.title,
                    candidate.title,
                    candidate.proposed_type.value,
                    "same decision topic has different content; user resolution is required",
                )
            )
        return tuple(conflicts)
