"""Publisher trust and package-signature persistence."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from yani_backend.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Publisher(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "plugin_publishers"
    __table_args__ = (Index("ix_plugin_publishers_publisher_id", "publisher_id", unique=True),)

    publisher_id: Mapped[str] = mapped_column(String(180), nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSON, nullable=False, default=dict
    )


class PublisherIdentity(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "plugin_publisher_identities"
    __table_args__ = (Index("ix_plugin_publisher_identities_subject", "issuer", "subject"),)

    publisher_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("plugin_publishers.id", ondelete="CASCADE"), nullable=False
    )
    issuer: Mapped[str] = mapped_column(String(500), nullable=False)
    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    key_id: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TrustedIssuer(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "plugin_trusted_issuers"

    issuer: Mapped[str] = mapped_column(String(500), nullable=False, unique=True)
    subject_pattern: Mapped[str | None] = mapped_column(String(500), nullable=True)
    trust_root: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SigningPolicy(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "plugin_signing_policies"
    __table_args__ = (Index("ix_plugin_signing_policies_environment", "environment", unique=True),)

    environment: Mapped[str] = mapped_column(String(30), nullable=False)
    require_signature: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    developer_mode: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allowed_issuers: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    allowed_subjects: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    trust_root_version: Mapped[str | None] = mapped_column(String(80), nullable=True)


class PackageSignature(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "plugin_package_signatures"
    __table_args__ = (Index("ix_plugin_package_signatures_package", "plugin_package_id"),)

    plugin_package_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("plugin_packages.id", ondelete="CASCADE"), nullable=False
    )
    bundle: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    bundle_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    package_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    issuer: Mapped[str | None] = mapped_column(String(500), nullable=True)
    subject: Mapped[str | None] = mapped_column(String(500), nullable=True)
    signature_status: Mapped[str] = mapped_column(String(30), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SignatureVerification(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "plugin_signature_verifications"
    __table_args__ = (Index("ix_plugin_signature_verifications_package", "plugin_package_id"),)

    plugin_package_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("plugin_packages.id", ondelete="CASCADE"), nullable=False
    )
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    verifier_version: Mapped[str] = mapped_column(String(80), nullable=False)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RevokedPublisherIdentity(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "plugin_revoked_publisher_identities"

    publisher_identity_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("plugin_publisher_identities.id", ondelete="CASCADE"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
