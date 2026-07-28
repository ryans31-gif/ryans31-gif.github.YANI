"""Execution contract for the reversible professional workspace migration."""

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


def test_workspace_revision_upgrades_and_downgrades_over_ai_core() -> None:
    initial = _load("20260717_0001_initial_schema.py")
    ai_revision = _load("20260717_0002_ai_conversation_engine.py")
    workspace_revision = _load("20260717_0003_web_workspace.py")
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            initial.upgrade()
            ai_revision.upgrade()
            workspace_revision.upgrade()

        fields = {
            "problem_statement",
            "intended_users",
            "risks",
            "stage",
            "status",
            "learning_mode",
        }
        assert fields.issubset(
            column["name"] for column in inspect(connection).get_columns("projects")
        )

        with Operations.context(context):
            workspace_revision.downgrade()

        assert fields.isdisjoint(
            column["name"] for column in inspect(connection).get_columns("projects")
        )

    engine.dispose()
