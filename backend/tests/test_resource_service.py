"""Application resource-service contracts."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from uuid import UUID, uuid4

import pytest

from yani_backend.application.errors import ResourceNotFoundError
from yani_backend.application.services import PageRequest, ResourceService


@dataclass
class FakeRepository:
    entities: dict[UUID, str] = field(default_factory=dict)

    async def get(self, entity_id: UUID) -> str | None:
        return self.entities.get(entity_id)

    async def list(self, *, offset: int, limit: int) -> Sequence[str]:
        return list(self.entities.values())[offset : offset + limit]

    async def add(self, entity: str) -> str:
        self.entities[uuid4()] = entity
        return entity

    async def remove(self, entity: str) -> None:
        entity_id = next(key for key, value in self.entities.items() if value == entity)
        del self.entities[entity_id]


async def test_resource_service_delegates_collection_operations() -> None:
    entity_id = uuid4()
    repository = FakeRepository({entity_id: "project"})
    service = ResourceService(resource_name="Project", repository=repository)

    assert await service.get(entity_id) == "project"
    assert await service.list(PageRequest(limit=10)) == ("project",)
    assert await service.add("second project") == "second project"

    await service.remove(entity_id)

    assert "project" not in repository.entities.values()


async def test_resource_service_raises_typed_not_found_error() -> None:
    entity_id = uuid4()
    service = ResourceService(resource_name="Project", repository=FakeRepository())

    with pytest.raises(ResourceNotFoundError) as raised:
        await service.get(entity_id)

    assert raised.value.code == "resource_not_found"
    assert raised.value.identifier == str(entity_id)


@pytest.mark.parametrize(
    "page",
    [PageRequest(offset=0, limit=1), PageRequest(offset=10, limit=100)],
)
def test_page_request_accepts_bounded_values(page: PageRequest) -> None:
    assert page.limit <= 100


@pytest.mark.parametrize(
    "arguments",
    [{"offset": -1}, {"limit": 0}, {"limit": 101}],
)
def test_page_request_rejects_invalid_values(arguments: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        PageRequest(**arguments)
