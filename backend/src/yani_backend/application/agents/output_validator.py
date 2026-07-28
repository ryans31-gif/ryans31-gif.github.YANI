"""Strict structured-output validation with one bounded repair attempt."""

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from yani_backend.application.agents.schemas import AgentOutput, AgentRole, TaskStatus


class AgentOutputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: str
    agent_role: AgentRole
    summary: str = Field(min_length=1)
    findings: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)
    tradeoffs: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    proposed_changes: list[dict[str, object]] = Field(default_factory=list)
    affected_files: list[str] = Field(default_factory=list)
    required_tests: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0, le=1)
    unresolved_questions: list[str] = Field(default_factory=list)
    status: TaskStatus = TaskStatus.COMPLETED
    model_name: str = "mock-agent-v1"


class AgentOutputValidator:
    def validate(self, value: dict[str, object]) -> AgentOutput:
        model = AgentOutputModel.model_validate(value)
        from uuid import UUID

        return AgentOutput(
            task_id=UUID(model.task_id),
            agent_role=model.agent_role,
            summary=model.summary,
            findings=tuple(model.findings),
            assumptions=tuple(model.assumptions),
            recommendations=tuple(model.recommendations),
            alternatives=tuple(model.alternatives),
            tradeoffs=tuple(model.tradeoffs),
            risks=tuple(model.risks),
            proposed_changes=tuple(model.proposed_changes),
            affected_files=tuple(model.affected_files),
            required_tests=tuple(model.required_tests),
            dependencies=tuple(model.dependencies),
            confidence=model.confidence,
            unresolved_questions=tuple(model.unresolved_questions),
            status=model.status,
            model_name=model.model_name,
        )

    def validate_with_repair(
        self, value: dict[str, object], repair: dict[str, object] | None = None
    ) -> AgentOutput:
        try:
            return self.validate(value)
        except ValidationError:
            if repair is None:
                raise
            return self.validate(repair)
