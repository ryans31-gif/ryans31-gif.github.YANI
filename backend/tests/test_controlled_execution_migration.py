"""Reversible migration contract for controlled execution."""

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


def test_controlled_execution_revision_upgrades_and_downgrades() -> None:
    revisions = (
        _load("20260717_0001_initial_schema.py"),
        _load("20260717_0002_ai_conversation_engine.py"),
        _load("20260717_0003_web_workspace.py"),
        _load("20260719_0004_controlled_execution.py"),
    )
    engine = create_engine("sqlite://")
    execution_tables = {
        "execution_plans",
        "execution_commands",
        "execution_jobs",
        "execution_logs",
        "permission_grants",
        "execution_artifacts",
    }

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            for revision in revisions:
                revision.upgrade()
        assert execution_tables.issubset(inspect(connection).get_table_names())
        columns = {item["name"] for item in inspect(connection).get_columns("execution_logs")}
        assert {"event_type", "stream", "redacted_content"}.issubset(columns)
        with Operations.context(context):
            revisions[-1].downgrade()
        assert execution_tables.isdisjoint(inspect(connection).get_table_names())
    engine.dispose()
