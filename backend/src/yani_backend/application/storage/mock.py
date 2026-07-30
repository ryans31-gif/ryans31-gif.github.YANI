"""Deterministic object storage adapter for tests."""

from yani_backend.application.storage.local import LocalObjectStorage


class MockObjectStorage(LocalObjectStorage):
    pass
