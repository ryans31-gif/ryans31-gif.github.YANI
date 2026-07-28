"""Framework-independent resource service primitives."""

from dataclasses import dataclass
from uuid import UUID

from yani_backend.application.errors import ResourceNotFoundError
from yani_backend.application.ports.repositories import RepositoryPort


@dataclass(frozen=True, slots=True)
class PageRequest:
    """Validated application-level pagination input."""

    offset: int = 0
    limit: int = 50

    def __post_init__(self) -> None:
        if self.offset < 0:
            raise ValueError("offset must not be negative")
        if not 1 <= self.limit <= 100:
            raise ValueError("limit must be between 1 and 100")


@dataclass(slots=True)
class ResourceService[EntityT]:
    """Provide common orchestration without coupling to SQLAlchemy or FastAPI."""

    resource_name: str
    repository: RepositoryPort[EntityT]

    async def get(self, entity_id: UUID) -> EntityT:
        """Return one resource or raise the application not-found error."""
        entity = await self.repository.get(entity_id)
        if entity is None:
            raise ResourceNotFoundError(self.resource_name, str(entity_id))
        return entity

    async def list(self, page: PageRequest | None = None) -> tuple[EntityT, ...]:
        """Return an immutable resource page."""
        resolved_page = page or PageRequest()
        entities = await self.repository.list(
            offset=resolved_page.offset,
            limit=resolved_page.limit,
        )
        return tuple(entities)

    async def add(self, entity: EntityT) -> EntityT:
        """Delegate persistence through the application-owned port."""
        return await self.repository.add(entity)

    async def remove(self, entity_id: UUID) -> None:
        """Resolve and remove one resource."""
        entity = await self.get(entity_id)
        await self.repository.remove(entity)
