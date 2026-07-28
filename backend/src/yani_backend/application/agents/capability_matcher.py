"""Capability-based agent assignment with explicit reasons."""

from dataclasses import dataclass

from yani_backend.application.agents.registry import AgentRegistry
from yani_backend.application.agents.schemas import AgentDefinitionRecord, TaskSpec


@dataclass(frozen=True, slots=True)
class AgentAssignment:
    agent: AgentDefinitionRecord
    reason: str


class CapabilityMatcher:
    def __init__(self, registry: AgentRegistry) -> None:
        self._registry = registry

    def select(self, task: TaskSpec) -> AgentAssignment:
        candidates = []
        required = set(task.required_capabilities)
        for agent in self._registry.list(enabled_only=True):
            overlap = required.intersection(agent.capabilities)
            if not required.issubset(agent.capabilities):
                continue
            if task.assigned_agent_role is not None and agent.role is not task.assigned_agent_role:
                continue
            candidates.append((len(overlap), agent.maximum_context_tokens, agent))
        if not candidates:
            raise LookupError(
                f"No enabled agent supports {sorted(item.value for item in required)}"
            )
        _, _, selected = sorted(candidates, key=lambda item: (-item[0], -item[1], item[2].name))[0]
        return AgentAssignment(
            selected,
            f"matched required capabilities: {', '.join(sorted(item.value for item in required))}",
        )
