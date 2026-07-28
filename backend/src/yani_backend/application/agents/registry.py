"""Mutable, testable registry for enabled specialist agents."""

from collections.abc import Iterable
from typing import cast
from uuid import UUID

from yani_backend.application.agents.definitions import builtin_agent_definitions
from yani_backend.application.agents.schemas import AgentDefinitionRecord, AgentRole


class AgentRegistry:
    def __init__(self, definitions: Iterable[AgentDefinitionRecord] | None = None) -> None:
        source = definitions or builtin_agent_definitions()
        self._agents = {definition.id: definition for definition in source}

    def list(self, *, enabled_only: bool = False) -> tuple[AgentDefinitionRecord, ...]:
        values = tuple(self._agents.values())
        return tuple(item for item in values if item.enabled) if enabled_only else values

    def get(self, agent_id: UUID) -> AgentDefinitionRecord:
        return self._agents[agent_id]

    def by_role(
        self, role: AgentRole, *, enabled_only: bool = True
    ) -> AgentDefinitionRecord | None:
        return next(
            (item for item in self.list(enabled_only=enabled_only) if item.role is role), None
        )

    def update(self, agent_id: UUID, **changes: object) -> AgentDefinitionRecord:
        current = self.get(agent_id)
        updated = AgentDefinitionRecord(
            id=current.id,
            name=str(changes.get("name", current.name)),
            role=current.role,
            description=str(changes.get("description", current.description)),
            capabilities=current.capabilities,
            supported_task_types=current.supported_task_types,
            model_configuration_id=cast(
                UUID | None,
                changes.get("model_configuration_id", current.model_configuration_id),
            ),
            model_name=str(changes.get("model_name", current.model_name)),
            enabled=bool(changes.get("enabled", current.enabled)),
            system_prompt_version=current.system_prompt_version,
            maximum_context_tokens=current.maximum_context_tokens,
            default_timeout_seconds=current.default_timeout_seconds,
            review_responsibilities=current.review_responsibilities,
        )
        self._agents[agent_id] = updated
        return updated
