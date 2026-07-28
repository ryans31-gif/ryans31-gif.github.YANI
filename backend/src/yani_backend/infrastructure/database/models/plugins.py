"""Persistence for plugin packages, grants, capabilities, health, and audit."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from yani_backend.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class PluginPackage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "plugin_packages"
    __table_args__ = (Index("ix_plugin_packages_plugin_version", "plugin_id", "version"),)

    plugin_id: Mapped[str] = mapped_column(String(180), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(80), nullable=False)
    publisher_name: Mapped[str] = mapped_column(String(160), nullable=False)
    publisher_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    package_source: Mapped[str] = mapped_column(String(500), nullable=False)
    package_checksum: Mapped[str] = mapped_column(String(128), nullable=False)
    manifest: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    signature_status: Mapped[str] = mapped_column(String(30), nullable=False)
    trust_level: Mapped[str] = mapped_column(String(30), nullable=False)


class InstalledPlugin(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "installed_plugins"
    __table_args__ = (Index("ix_installed_plugins_user_status", "installed_by_user_id", "status"),)

    plugin_package_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("plugin_packages.id", ondelete="RESTRICT"), nullable=False
    )
    installed_version: Mapped[str] = mapped_column(String(80), nullable=False)
    previous_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    installed_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    installed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_health_check_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    crash_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quarantined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    configuration: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


class PluginPermissionGrant(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "plugin_permission_grants"
    __table_args__ = (Index("ix_plugin_permission_grants_plugin", "installed_plugin_id"),)

    installed_plugin_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("installed_plugins.id", ondelete="CASCADE"), nullable=False
    )
    capability: Mapped[str] = mapped_column(String(160), nullable=False)
    scope: Mapped[str] = mapped_column(String(20), nullable=False)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    granted_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PluginCapability(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "plugin_capabilities"
    __table_args__ = (Index("ix_plugin_capabilities_name", "capability_name"),)

    installed_plugin_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("installed_plugins.id", ondelete="CASCADE"), nullable=False
    )
    capability_name: Mapped[str] = mapped_column(String(180), nullable=False)
    capability_version: Mapped[str] = mapped_column(String(80), nullable=False)
    input_schema: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    output_schema: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    required_permissions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="healthy")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSON, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PluginDependency(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "plugin_dependencies"
    installed_plugin_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("installed_plugins.id", ondelete="CASCADE"), nullable=False
    )
    dependency_plugin_id: Mapped[str] = mapped_column(String(180), nullable=False)
    version_constraint: Mapped[str] = mapped_column(String(120), nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PluginMigration(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "plugin_migrations"
    installed_plugin_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("installed_plugins.id", ondelete="CASCADE"), nullable=False
    )
    migration_id: Mapped[str] = mapped_column(String(180), nullable=False)
    version: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    reversible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rolled_back_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PluginHealthRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "plugin_health_records"
    installed_plugin_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("installed_plugins.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    resource_usage: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    safe_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PluginAuditEvent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "plugin_audit_events"
    __table_args__ = (
        Index("ix_plugin_audit_events_plugin_created", "installed_plugin_id", "created_at"),
    )

    installed_plugin_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("installed_plugins.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    safe_details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
