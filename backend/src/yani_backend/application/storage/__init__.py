"""Project-scoped object storage adapters."""

from yani_backend.application.storage.aws_s3 import AwsS3Storage
from yani_backend.application.storage.base import ObjectMetadata, ObjectStorage
from yani_backend.application.storage.local import LocalObjectStorage
from yani_backend.application.storage.mock import MockObjectStorage

__all__ = [
    "AwsS3Storage",
    "LocalObjectStorage",
    "MockObjectStorage",
    "ObjectMetadata",
    "ObjectStorage",
]
