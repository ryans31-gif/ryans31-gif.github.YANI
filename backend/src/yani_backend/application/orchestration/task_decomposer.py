"""Bounded task decomposition with a deterministic development fallback."""

import json
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from yani_backend.application.agents.schemas import (
    AgentCapability,
    AgentRole,
    RiskLevel,
    TaskSpec,
)
from yani_backend.application.ai.gateway import ModelGateway
from yani_backend.application.ai.providers import ProviderMessage
from yani_backend.domain.value_objects import MessageRole


class _ModelTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    required_capabilities: list[AgentCapability] = Field(min_length=1)
    assigned_agent_role: AgentRole | None = None
    expected_output: str = Field(min_length=1)
    dependency_indices: list[int] = Field(default_factory=list)
    priority: int = Field(default=50, ge=0, le=100)
    risk_level: RiskLevel = RiskLevel.LOW
    context_requirements: list[str] = Field(default_factory=list)
    tool_requirements: list[str] = Field(default_factory=list)
    review_requirements: list[AgentCapability] = Field(default_factory=list)
    timeout_seconds: int = Field(default=300, ge=1, le=3600)
    maximum_retries: int = Field(default=1, ge=0, le=3)
    optional: bool = False


class TaskDecomposer:
    async def decompose_with_gateway(
        self, objective: str, gateway: ModelGateway
    ) -> tuple[TaskSpec, ...]:
        """Ask the configured model for a graph, then validate it locally.

        Dependency indices are used instead of model-generated UUIDs so the
        graph can be reconstructed deterministically and validated before any
        task is scheduled.
        """
        contract = (
            'Return ONLY JSON shaped as {"tasks":[...]}. Each task must include '
            "title, description, required_capabilities (enum values), "
            "assigned_agent_role (enum value or null), expected_output, "
            "dependency_indices, priority, risk_level, context_requirements, "
            "tool_requirements, review_requirements, timeout_seconds, "
            "maximum_retries, and optional. Do not include hidden reasoning."
        )
        response = await gateway.generate(
            (
                ProviderMessage(
                    MessageRole.SYSTEM, f"Decompose an engineering request. {contract}"
                ),
                ProviderMessage(MessageRole.USER, objective),
            )
        )
        parsed = self._parse_model_json(response.content)
        raw_tasks = parsed.get("tasks")
        if not isinstance(raw_tasks, list):
            raise ValueError("model decomposition must contain a tasks list")
        models = tuple(_ModelTask.model_validate(item) for item in raw_tasks)
        if not models:
            raise ValueError("model decomposition must contain at least one task")
        task_ids = tuple(uuid4() for _ in models)
        tasks: list[TaskSpec] = []
        for index, item in enumerate(models):
            dependencies: list[Any] = []
            for dependency_index in item.dependency_indices:
                if (
                    dependency_index < 0
                    or dependency_index >= len(models)
                    or dependency_index == index
                ):
                    raise ValueError("model decomposition contains an invalid dependency index")
                dependencies.append(task_ids[dependency_index])
            tasks.append(
                TaskSpec(
                    task_id=task_ids[index],
                    title=item.title,
                    description=item.description,
                    required_capabilities=tuple(item.required_capabilities),
                    assigned_agent_role=item.assigned_agent_role,
                    expected_output=item.expected_output,
                    dependencies=tuple(dependencies),
                    priority=item.priority,
                    risk_level=item.risk_level,
                    context_requirements=tuple(item.context_requirements),
                    tool_requirements=tuple(item.tool_requirements),
                    review_requirements=tuple(item.review_requirements),
                    timeout_seconds=item.timeout_seconds,
                    maximum_retries=item.maximum_retries,
                    optional=item.optional,
                )
            )
        return tuple(tasks)

    @staticmethod
    def _parse_model_json(content: str) -> dict[str, Any]:
        value = content.strip()
        if value.startswith("```"):
            value = value.split("\n", 1)[1] if "\n" in value else value
            value = value.rsplit("```", 1)[0].strip()
        parsed = json.loads(value)
        if not isinstance(parsed, dict):
            raise ValueError("model decomposition must be a JSON object")
        return parsed

    def decompose(self, objective: str) -> tuple[TaskSpec, ...]:
        text = objective.casefold()
        tasks: list[TaskSpec] = []
        architecture = TaskSpec(
            title="Define implementation architecture",
            description="Identify boundaries, assumptions, interfaces, and tradeoffs.",
            required_capabilities=(AgentCapability.ARCHITECTURE_DESIGN,),
            assigned_agent_role=AgentRole.SOFTWARE_ARCHITECT,
            expected_output="An architecture recommendation with assumptions and risks.",
            priority=10,
            review_requirements=(AgentCapability.SECURITY_REVIEW,),
        )
        tasks.append(architecture)
        if any(word in text for word in ("api", "backend", "service", "fastapi")):
            tasks.append(
                TaskSpec(
                    title="Design backend changes",
                    description="Define service and API changes that preserve existing boundaries.",
                    required_capabilities=(AgentCapability.BACKEND_DEVELOPMENT,),
                    assigned_agent_role=AgentRole.BACKEND_ENGINEER,
                    expected_output="Backend implementation proposal and affected files.",
                    dependencies=(architecture.task_id,),
                    review_requirements=(AgentCapability.TESTING, AgentCapability.SECURITY_REVIEW),
                )
            )
        if any(word in text for word in ("ui", "frontend", "react", "web")):
            tasks.append(
                TaskSpec(
                    title="Design frontend changes",
                    description="Define accessible React changes and states.",
                    required_capabilities=(AgentCapability.FRONTEND_DEVELOPMENT,),
                    assigned_agent_role=AgentRole.FRONTEND_ENGINEER,
                    expected_output="Frontend implementation proposal and affected files.",
                    dependencies=(architecture.task_id,),
                    review_requirements=(AgentCapability.TESTING,),
                )
            )
        if any(word in text for word in ("database", "schema", "migration", "postgres")):
            tasks.append(
                TaskSpec(
                    title="Review data model changes",
                    description="Check schema, migration, compatibility, and rollback concerns.",
                    required_capabilities=(AgentCapability.DATABASE_DESIGN,),
                    assigned_agent_role=AgentRole.DATABASE_SPECIALIST,
                    expected_output="Database design and migration review.",
                    dependencies=(architecture.task_id,),
                    risk_level=RiskLevel.HIGH,
                    review_requirements=(
                        AgentCapability.BACKEND_DEVELOPMENT,
                        AgentCapability.DEVOPS,
                    ),
                )
            )
        test_dependencies = tuple(item.task_id for item in tasks if item is not architecture)
        tasks.append(
            TaskSpec(
                title="Define verification plan",
                description="Specify unit, integration, security, and regression checks.",
                required_capabilities=(AgentCapability.TESTING,),
                assigned_agent_role=AgentRole.TEST_ENGINEER,
                expected_output="A bounded test plan and acceptance evidence.",
                dependencies=test_dependencies or (architecture.task_id,),
                review_requirements=(AgentCapability.SECURITY_REVIEW,),
            )
        )
        if "documentation" in text or "docs" in text:
            tasks.append(
                TaskSpec(
                    title="Update implementation documentation",
                    description="Document accepted decisions, configuration, and limitations.",
                    required_capabilities=(AgentCapability.DOCUMENTATION,),
                    assigned_agent_role=AgentRole.DOCUMENTATION_SPECIALIST,
                    expected_output="Documentation changes and verification checklist.",
                    dependencies=tuple(item.task_id for item in tasks),
                )
            )
        return tuple(tasks)
