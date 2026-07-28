"""Execution contract for the reversible initial Alembic revision."""

import importlib.util
from pathlib import Path
from types import ModuleType

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect

MIGRATION_PATH = (
    Path(__file__).parents[1] / "migrations" / "versions" / "20260717_0001_initial_schema.py"
)
EXPECTED_TABLES = {
    "users",
    "projects",
    "conversations",
    "tasks",
    "roles",
    "permissions",
    "user_roles",
    "role_permissions",
    "project_members",
}


def _load_migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("initial_schema", MIGRATION_PATH)
    if spec is None or spec.loader is None:
        message = f"could not load migration at {MIGRATION_PATH}"
        raise RuntimeError(message)

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_initial_revision_is_reversible() -> None:
    migration = _load_migration()
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        assert set(inspect(connection).get_table_names()) == EXPECTED_TABLES

        with Operations.context(context):
            migration.downgrade()

        assert inspect(connection).get_table_names() == []

    engine.dispose()
