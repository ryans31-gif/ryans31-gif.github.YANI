"""Bounded, source-referenced context for a specialist task."""

from dataclasses import dataclass

from yani_backend.application.agents.schemas import TaskSpec


@dataclass(frozen=True, slots=True)
class AgentContext:
    task_id: str
    text: str
    source_references: tuple[str, ...]
    token_count: int


class AgentContextBuilder:
    def build(
        self,
        task: TaskSpec,
        *,
        user_request: str,
        project_summary: str = "",
        memory_context: str = "",
        prerequisite_results: tuple[str, ...] = (),
        acceptance_criteria: tuple[str, ...] = (),
        allowed_tools: tuple[str, ...] = (),
        maximum_tokens: int = 12000,
    ) -> AgentContext:
        prerequisite_text = "\n".join(prerequisite_results)
        sections = [
            f"Task: {task.title}\n{task.description}",
            f"User request: {user_request}",
            f"Project: {project_summary}" if project_summary else "",
            f"Authorized memory:\n{memory_context}" if memory_context else "",
            f"Prerequisite results:\n{prerequisite_text}" if prerequisite_results else "",
            f"Acceptance criteria: {'; '.join(acceptance_criteria)}" if acceptance_criteria else "",
            f"Allowed tools: {', '.join(allowed_tools)}"
            if allowed_tools
            else "No tools authorized",
        ]
        text = "\n\n".join(item for item in sections if item)
        limit = maximum_tokens * 4
        if len(text) > limit:
            text = text[:limit] + "\n[context truncated]"
        references = tuple(
            item for item in ("user_request", "project_summary", "memory_context") if item in text
        )
        return AgentContext(str(task.task_id), text, references, max(1, len(text) // 4))
