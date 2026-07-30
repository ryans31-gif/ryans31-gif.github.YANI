"""Schema-level contracts for the persistence model registry."""

from uuid import UUID

from sqlalchemy import Enum, Uuid

from yani_backend.infrastructure.database import Base
from yani_backend.infrastructure.database import models as database_models


def test_all_expected_tables_are_registered() -> None:
    assert set(Base.metadata.tables) == {
        "users",
        "projects",
        "conversations",
        "tasks",
        "roles",
        "permissions",
        "user_roles",
        "role_permissions",
        "project_members",
        "messages",
        "prompt_templates",
        "model_configurations",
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


def test_entity_tables_use_uuid_primary_keys_and_timestamps() -> None:
    entity_names = {
        "users",
        "projects",
        "conversations",
        "tasks",
        "roles",
        "permissions",
        "messages",
        "prompt_templates",
        "model_configurations",
    }

    for name in entity_names:
        table = Base.metadata.tables[name]
        assert list(table.primary_key.columns.keys()) == ["id"]
        assert isinstance(table.c.id.type, Uuid)
        assert table.c.id.type.python_type is UUID
        assert table.c.created_at.nullable is False
        assert table.c.updated_at.nullable is False
        assert table.c.created_at.server_default is not None
        assert table.c.updated_at.server_default is not None


def test_association_tables_have_composite_keys_and_cascade_foreign_keys() -> None:
    expected_keys = {
        "user_roles": {"user_id", "role_id"},
        "role_permissions": {"role_id", "permission_id"},
        "project_members": {"project_id", "user_id"},
    }

    for name, key_columns in expected_keys.items():
        table = Base.metadata.tables[name]
        assert set(table.primary_key.columns.keys()) == key_columns
        assert {foreign_key.ondelete for foreign_key in table.foreign_keys} == {"CASCADE"}


def test_project_and_audit_foreign_key_deletion_policies() -> None:
    projects = Base.metadata.tables["projects"]
    conversations = Base.metadata.tables["conversations"]
    tasks = Base.metadata.tables["tasks"]

    assert next(iter(projects.c.owner_id.foreign_keys)).ondelete == "CASCADE"
    assert next(iter(conversations.c.project_id.foreign_keys)).ondelete == "CASCADE"
    assert next(iter(conversations.c.created_by_id.foreign_keys)).ondelete == "SET NULL"
    assert next(iter(tasks.c.project_id.foreign_keys)).ondelete == "CASCADE"
    assert next(iter(tasks.c.conversation_id.foreign_keys)).ondelete == "SET NULL"
    assert next(iter(tasks.c.created_by_id.foreign_keys)).ondelete == "SET NULL"
    assert next(iter(tasks.c.assignee_id.foreign_keys)).ondelete == "SET NULL"


def test_lifecycle_enums_are_constrained_without_postgresql_type_side_effects() -> None:
    conversations = Base.metadata.tables["conversations"]
    tasks = Base.metadata.tables["tasks"]
    enum_columns = (conversations.c.status, tasks.c.status, tasks.c.priority)

    for column in enum_columns:
        assert isinstance(column.type, Enum)
        assert column.type.native_enum is False
        assert column.type.create_constraint is True


def test_model_exports_reference_registered_tables() -> None:
    assert database_models.User.__table__ is Base.metadata.tables["users"]
    assert database_models.Project.__table__ is Base.metadata.tables["projects"]
    assert database_models.Conversation.__table__ is Base.metadata.tables["conversations"]
    assert database_models.Task.__table__ is Base.metadata.tables["tasks"]
    assert database_models.Role.__table__ is Base.metadata.tables["roles"]
    assert database_models.Permission.__table__ is Base.metadata.tables["permissions"]


def test_execution_models_preserve_ownership_and_secret_safe_logs() -> None:
    plans = Base.metadata.tables["execution_plans"]
    commands = Base.metadata.tables["execution_commands"]
    jobs = Base.metadata.tables["execution_jobs"]
    logs = Base.metadata.tables["execution_logs"]

    assert next(iter(plans.c.user_id.foreign_keys)).ondelete == "CASCADE"
    assert next(iter(plans.c.project_id.foreign_keys)).ondelete == "CASCADE"
    assert next(iter(commands.c.plan_id.foreign_keys)).ondelete == "CASCADE"
    assert next(iter(jobs.c.plan_id.foreign_keys)).ondelete == "CASCADE"
    assert "redacted_content" in logs.c
    assert "content" not in logs.c
    assert "environment_values" not in commands.c
