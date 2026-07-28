"""Reversible Milestone 7 migration contract."""

import importlib.util
from pathlib import Path
from types import ModuleType

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect


def _load() -> ModuleType:
    path = (
        Path(__file__).parents[1] / "migrations" / "versions" / "20260728_0005_memory_knowledge.py"
    )
    spec = importlib.util.spec_from_file_location("memory_knowledge", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_memory_revision_is_reversible() -> None:
    engine = create_engine("sqlite://")
    migration = _load()
    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()
        tables = set(inspect(connection).get_table_names())
        expected = {
            "memory_items",
            "memory_versions",
            "knowledge_documents",
            "knowledge_chunks",
            "memory_usages",
            "memory_policies",
            "retrieval_events",
        }
        assert expected <= tables
        assert "embedding" in {
            column["name"] for column in inspect(connection).get_columns("knowledge_chunks")
        }
        with Operations.context(context):
            migration.downgrade()
        assert expected.isdisjoint(inspect(connection).get_table_names())
    engine.dispose()
