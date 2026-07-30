"""Alembic environment configured for SQLAlchemy asyncio."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection, pool, text
from sqlalchemy.ext.asyncio import async_engine_from_config

from yani_backend.infrastructure.config import get_settings
from yani_backend.infrastructure.database import Base
from yani_backend.infrastructure.database import models as _models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option(
    "sqlalchemy.url",
    get_settings().database_url.replace("%", "%%"),
)
target_metadata = Base.metadata
MIGRATION_LOCK_ID = 7_891_024_611


def run_migrations_offline() -> None:
    """Run migrations without creating an Engine."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Configure an Alembic context on a synchronous connection proxy."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and execute migrations through its sync proxy."""
    section = config.get_section(config.config_ini_section, {})
    connectable = async_engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    # Keep the session-level lock on a dedicated connection.  Acquiring it on
    # the migration connection would leave an implicit SQLAlchemy transaction
    # open and could roll back an otherwise successful Alembic run on close.
    async with connectable.connect() as lock_connection:
        await lock_connection.execute(text(f"SELECT pg_advisory_lock({MIGRATION_LOCK_ID})"))
        await lock_connection.commit()
        try:
            async with connectable.connect() as migration_connection:
                await migration_connection.run_sync(do_run_migrations)
        finally:
            await lock_connection.execute(text(f"SELECT pg_advisory_unlock({MIGRATION_LOCK_ID})"))
            await lock_connection.commit()

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations using an async database connection."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
