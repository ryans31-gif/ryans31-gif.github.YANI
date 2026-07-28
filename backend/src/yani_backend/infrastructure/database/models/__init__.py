"""SQLAlchemy persistence models registered with Alembic metadata."""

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
from yani_backend.infrastructure.database.models.project import Project
from yani_backend.infrastructure.database.models.task import Task
from yani_backend.infrastructure.database.models.user import User

__all__ = [
    "Conversation",
    "ExecutionArtifact",
    "ExecutionCommand",
    "ExecutionJob",
    "ExecutionLog",
    "ExecutionPlan",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "MemoryItem",
    "MemoryPolicy",
    "MemoryUsage",
    "MemoryVersion",
    "Message",
    "ModelConfiguration",
    "Permission",
    "PermissionGrant",
    "Project",
    "PromptTemplate",
    "RetrievalEvent",
    "Role",
    "Task",
    "User",
    "project_members",
    "role_permissions",
    "user_roles",
]
