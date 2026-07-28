"""Specialist-agent failures."""

from yani_backend.application.errors import ApplicationError


class AgentOrchestrationError(ApplicationError):
    code = "agent_orchestration_error"


class InvalidTaskGraphError(AgentOrchestrationError):
    code = "invalid_task_graph"


class AgentConflictError(AgentOrchestrationError):
    code = "agent_conflict"
