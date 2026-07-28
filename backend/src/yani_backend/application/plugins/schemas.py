"""Typed plugin contracts and lifecycle records."""

import re
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

SEMVER_PATTERN = r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$"


class PluginCategory(StrEnum):
    LANGUAGE_PACK = "language_pack"
    FRAMEWORK_PACK = "framework_pack"
    DATABASE_PACK = "database_pack"
    CLOUD_PACK = "cloud_pack"
    DEVOPS_PACK = "devops_pack"
    MODEL_PROVIDER = "model_provider"
    EMBEDDING_PROVIDER = "embedding_provider"
    VECTOR_STORE = "vector_store"
    DOCUMENT_PARSER = "document_parser"
    TOOL_ADAPTER = "tool_adapter"
    AGENT_PACK = "agent_pack"
    INTERFACE_PACK = "interface_pack"


class PluginRuntime(StrEnum):
    DECLARATIVE = "declarative"
    PROCESS = "process"
    CONTAINER = "container"
    WASM = "wasm"


class PluginTrust(StrEnum):
    OFFICIAL = "official"
    VERIFIED = "verified"
    COMMUNITY = "community"
    LOCAL_DEVELOPMENT = "local_development"
    UNTRUSTED = "untrusted"


class SignatureStatus(StrEnum):
    VERIFIED = "verified"
    UNSIGNED = "unsigned"
    INVALID = "invalid"
    UNKNOWN = "unknown"


class PluginStatus(StrEnum):
    DISCOVERED = "discovered"
    PENDING_REVIEW = "pending_review"
    INSTALLING = "installing"
    INSTALLED = "installed"
    ENABLED = "enabled"
    DISABLED = "disabled"
    INCOMPATIBLE = "incompatible"
    UNHEALTHY = "unhealthy"
    UPDATE_AVAILABLE = "update_available"
    UPDATING = "updating"
    ROLLBACK_REQUIRED = "rollback_required"
    QUARANTINED = "quarantined"
    UNINSTALLING = "uninstalling"
    REMOVED = "removed"
    FAILED = "failed"


class PermissionDecision(StrEnum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


class PermissionScope(StrEnum):
    USER = "user"
    PROJECT = "project"


class HealthStatus(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    FAILED = "failed"
    QUARANTINED = "quarantined"


class PluginDependency(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plugin_id: str
    version_constraint: str = "*"
    required: bool = True
    capability: str | None = None

    @field_validator("plugin_id")
    @classmethod
    def namespaced_id(cls, value: str) -> str:
        if not value or "." not in value or value.lower() != value:
            raise ValueError("dependency plugin IDs must be lower-case and namespaced")
        return value

    @field_validator("version_constraint")
    @classmethod
    def valid_constraint(cls, value: str) -> str:
        if value == "*":
            return value
        for part in value.split(","):
            candidate = part.strip()
            candidate = re.sub(r"^(?:>=|<=|>|<|\^|~)", "", candidate)
            if not re.fullmatch(SEMVER_PATTERN, candidate):
                raise ValueError("invalid dependency version constraint")
        return value


class PluginPermission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    required: bool = False
    scope: PermissionScope = PermissionScope.USER
    expiration_seconds: int | None = Field(default=None, ge=60, le=31_536_000)


class PluginManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    manifest_version: str = Field(pattern=r"^1\.0$")
    plugin_id: str = Field(pattern=r"^[a-z0-9]+(?:[.-][a-z0-9]+)+$")
    name: str = Field(min_length=1, max_length=120)
    version: str = Field(pattern=SEMVER_PATTERN)
    description: str = Field(min_length=1, max_length=2000)
    publisher: str = Field(min_length=1, max_length=160)
    license: str = Field(min_length=1, max_length=80)
    entrypoint: str = Field(min_length=1, max_length=400)
    runtime: PluginRuntime
    minimum_yani_version: str = Field(default="0.1.0", pattern=SEMVER_PATTERN)
    maximum_yani_version: str | None = Field(default=None, pattern=SEMVER_PATTERN)
    categories: list[PluginCategory] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    permissions: list[PluginPermission] = Field(default_factory=list)
    network_requirements: list[str] = Field(default_factory=list)
    dependencies: list[PluginDependency] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    contributions: dict[str, Any] = Field(default_factory=dict)
    integrity: dict[str, Any] = Field(default_factory=dict)
    migration: dict[str, Any] = Field(default_factory=dict)
    uninstall: dict[str, Any] = Field(default_factory=dict)
    subscriptions: list[str] = Field(default_factory=list)
    compatibility: dict[str, Any] = Field(default_factory=dict)


class CompatibilityResult(BaseModel):
    compatible: bool
    reasons: list[str] = Field(default_factory=list)


class PermissionReview(BaseModel):
    requested: list[PluginPermission]
    forbidden: list[str] = Field(default_factory=list)
    decisions: dict[str, PermissionDecision] = Field(default_factory=dict)


class PluginInstallRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    manifest: dict[str, Any]
    package_base64: str | None = None
    source: str = "local"
    approved: bool = False
    decisions: dict[str, PermissionDecision] = Field(default_factory=dict)


class PluginInstallResponse(BaseModel):
    preview: bool
    plugin_id: str
    manifest: PluginManifest
    trust_level: PluginTrust
    signature_status: SignatureStatus
    compatibility: CompatibilityResult
    permission_review: PermissionReview
    dependencies: list[PluginDependency] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    status: PluginStatus
    message: str


class InstalledPluginResponse(BaseModel):
    id: UUID
    plugin_id: str
    name: str
    version: str
    publisher: str
    status: PluginStatus
    enabled: bool
    trust_level: PluginTrust
    signature_status: SignatureStatus
    capabilities: list[str]
    permissions: list[dict[str, Any]]
    last_health_check_at: datetime | None = None
    failure_count: int = 0
    crash_count: int = 0
    quarantined_at: datetime | None = None


class PluginHealthResponse(BaseModel):
    plugin_id: str
    status: HealthStatus
    latency_ms: int | None = None
    failure_count: int
    crash_count: int
    safe_error_message: str | None = None
    checked_at: datetime
