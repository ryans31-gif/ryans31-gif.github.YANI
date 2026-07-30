"""Project-scoped object storage adapters."""

from yani_backend.application.storage.base import ObjectMetadata, ObjectStorage
from yani_backend.application.storage.local import LocalObjectStorage

__all__ = ["LocalObjectStorage", "ObjectMetadata", "ObjectStorage"]
