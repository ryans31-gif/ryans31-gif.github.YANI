"""Execution contract for the reversible AI conversation migration."""

import importlib.util
from pathlib import Path
from types import ModuleType

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect

VERSIONS = Path(__file__).parents[1] / "migrations" / "versions"


def _load(name: str) -> ModuleType:
    path = VERSIONS / name
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load migration at {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ai_revision_upgrades_and_downgrades_over_foundation() -> None:
    initial = _load("20260717_0001_initial_schema.py")
    ai_revision = _load("20260717_0002_ai_conversation_engine.py")
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            initial.upgrade()
            ai_revision.upgrade()

        inspector = inspect(connection)
        assert {"messages", "prompt_templates", "model_configurations"}.issubset(
            inspector.get_table_names()
        )
        assert {"requirements", "decisions", "technology_stack"}.issubset(
            column["name"] for column in inspector.get_columns("projects")
        )

        with Operations.context(context):
            ai_revision.downgrade()

        inspector = inspect(connection)
        assert "messages" not in inspector.get_table_names()
        assert {"requirements", "decisions", "technology_stack"}.isdisjoint(
            column["name"] for column in inspector.get_columns("projects")
        )

    engine.dispose()
