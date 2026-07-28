"""Persistence contracts owned by the application layer."""

from collections.abc import Sequence
from typing import Protocol, TypeVar
from uuid import UUID

EntityT = TypeVar("EntityT")


class RepositoryPort(Protocol[EntityT]):
    """Minimal async collection contract for application services."""

    async def get(self, entity_id: UUID) -> EntityT | None:
        """Return an entity by identifier, or ``None`` when absent."""
        ...

    async def list(self, *, offset: int, limit: int) -> Sequence[EntityT]:
        """Return one deterministic page of entities."""
        ...

    async def add(self, entity: EntityT) -> EntityT:
        """Persist and return an entity."""
        ...

    async def remove(self, entity: EntityT) -> None:
        """Remove an entity from the collection."""
        ...
