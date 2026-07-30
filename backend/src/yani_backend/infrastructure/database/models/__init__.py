"""SQLAlchemy persistence models registered with Alembic metadata."""

from yani_backend.infrastructure.database.models.agents import (
    AgentConflict,
    AgentDefinition,
    AgentMessage,
    AgentResult,
    AgentReview,
    AgentTask,
    AgentTaskDependency,
    FileTaskOwnership,
    OrchestrationEvent,
    OrchestrationRun,
)
from yani_backend.infrastructure.database.models.ai import (
    Message,
    ModelConfiguration,
    PromptTemplate,
)
from yani_backend.infrastructure.database.models.associations import (
    project_members,
    role_permissions,
    user_roles,
)
from yani_backend.infrastructure.database.models.authorization import Permission, Role
from yani_backend.infrastructure.database.models.conversation import Conversation
from yani_backend.infrastructure.database.models.execution import (
    ExecutionArtifact,
    ExecutionCommand,
    ExecutionJob,
    ExecutionLog,
    ExecutionPlan,
    PermissionGrant,
)
from yani_backend.infrastructure.database.models.memory import (
    KnowledgeChunk,
    KnowledgeDocument,
    MemoryItem,
    MemoryPolicy,
    MemoryUsage,
    MemoryVersion,
    RetrievalEvent,
)
from yani_backend.infrastructure.database.models.operations import (
    BackupRecord,
    DeploymentApproval,
    DeploymentEnvironment,
    DeploymentPlan,
    DeploymentRun,
    Incident,
    Release,
)
from yani_backend.infrastructure.database.models.plugin_events import PluginEventOutbox
from yani_backend.infrastructure.database.models.plugins import (
    InstalledPlugin,
    PluginAuditEvent,
    PluginCapability,
    PluginDependency,
    PluginHealthRecord,
    PluginMigration,
    PluginPackage,
    PluginPermissionGrant,
)
from yani_backend.infrastructure.database.models.project import Project
from yani_backend.infrastructure.database.models.signing import (
    PackageSignature,
    Publisher,
    PublisherIdentity,
    RevokedPublisherIdentity,
    SignatureVerification,
    SigningPolicy,
    TrustedIssuer,
)
from yani_backend.infrastructure.database.models.task import Task
from yani_backend.infrastructure.database.models.user import User

__all__ = [
    "AgentConflict",
    "AgentDefinition",
    "AgentMessage",
    "AgentResult",
    "AgentReview",
    "AgentTask",
    "AgentTaskDependency",
    "BackupRecord",
    "Conversation",
    "DeploymentApproval",
    "DeploymentEnvironment",
    "DeploymentPlan",
    "DeploymentRun",
    "ExecutionArtifact",
    "ExecutionCommand",
    "ExecutionJob",
    "ExecutionLog",
    "ExecutionPlan",
    "FileTaskOwnership",
    "Incident",
    "InstalledPlugin",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "MemoryItem",
    "MemoryPolicy",
    "MemoryUsage",
    "MemoryVersion",
    "Message",
    "ModelConfiguration",
    "OrchestrationEvent",
    "OrchestrationRun",
    "PackageSignature",
    "Permission",
    "PermissionGrant",
    "PluginAuditEvent",
    "PluginCapability",
    "PluginDependency",
    "PluginEventOutbox",
    "PluginHealthRecord",
    "PluginMigration",
    "PluginPackage",
    "PluginPermissionGrant",
    "Project",
    "PromptTemplate",
    "Publisher",
    "PublisherIdentity",
    "Release",
    "RetrievalEvent",
    "RevokedPublisherIdentity",
    "Role",
    "SignatureVerification",
    "SigningPolicy",
    "Task",
    "TrustedIssuer",
    "User",
    "project_members",
    "role_permissions",
    "user_roles",
]
