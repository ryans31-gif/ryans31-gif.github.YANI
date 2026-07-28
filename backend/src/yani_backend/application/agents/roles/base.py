"""Base role contract for future provider-backed specialists."""

from typing import Protocol

from yani_backend.application.agents.schemas import AgentOutput, TaskSpec


class SpecialistAgent(Protocol):
    async def execute(self, task: TaskSpec, context: str) -> AgentOutput: ...
