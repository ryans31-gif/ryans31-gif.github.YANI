"""Opt-in checks against a real PostgreSQL service."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import inspect

from yani_backend.infrastructure.config import Settings
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import Project, User
from yani_backend.infrastructure.database.repositories import SQLAlchemyProjectRepository

EXPECTED_TABLES = {
    "alembic_version",
    "conversations",
    "messages",
    "model_configurations",
    "permissions",
    "project_members",
    "projects",
    "prompt_templates",
    "role_permissions",
    "roles",
    "tasks",
    "user_roles",
    "users",
    "execution_plans",
    "execution_commands",
    "execution_jobs",
    "execution_logs",
    "permission_grants",
    "execution_artifacts",
    "memory_items",
    "memory_versions",
    "knowledge_documents",
    "knowledge_chunks",
    "memory_usages",
    "memory_policies",
    "retrieval_events",
    "agent_definitions",
    "orchestration_runs",
    "agent_tasks",
    "agent_task_dependencies",
    "agent_results",
    "agent_reviews",
    "agent_conflicts",
    "agent_messages",
    "orchestration_events",
    "file_task_ownership",
    "plugin_packages",
    "installed_plugins",
    "plugin_permission_grants",
    "plugin_capabilities",
    "plugin_dependencies",
    "plugin_migrations",
    "plugin_health_records",
    "plugin_audit_events",
    "plugin_publishers",
    "plugin_publisher_identities",
    "plugin_trusted_issuers",
    "plugin_signing_policies",
    "plugin_package_signatures",
    "plugin_signature_verifications",
    "plugin_revoked_publisher_identities",
    "plugin_event_outbox",
    "deployment_environments",
    "releases",
    "deployment_plans",
    "deployment_runs",
    "deployment_approvals",
    "backup_records",
    "incidents",
}


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("YANI_RUN_DATABASE_TESTS") != "1",
    reason="set YANI_RUN_DATABASE_TESTS=1 with PostgreSQL available",
)
async def test_postgres_connects_with_migrated_schema() -> None:
    database = Database(Settings().database_url)
    try:
        await database.ping()
        async with database.engine.connect() as connection:
            table_names = await connection.run_sync(
                lambda sync_connection: set(inspect(sync_connection).get_table_names())
            )
    finally:
        await database.dispose()

    assert table_names == EXPECTED_TABLES


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("YANI_RUN_DATABASE_TESTS") != "1",
    reason="set YANI_RUN_DATABASE_TESTS=1 with PostgreSQL available",
)
async def test_postgres_lists_projects_with_json_technology_stack() -> None:
    database = Database(Settings().database_url)
    owner = User(
        id=uuid4(),
        email=f"project-list-{uuid4()}@example.test",
        display_name="Project list integration",
    )
    project = Project(
        owner_id=owner.id,
        name="PostgreSQL project listing",
        technology_stack=["React", "FastAPI", "PostgreSQL"],
    )
    try:
        async with database.session() as session:
            session.add_all((owner, project))
            await session.commit()

        records = await SQLAlchemyProjectRepository(database).list_for_user(owner.id)
    finally:
        await database.dispose()

    assert [record.id for record in records] == [project.id]
