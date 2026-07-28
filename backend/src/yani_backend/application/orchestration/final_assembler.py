"""Unify validated specialist results into a reviewable result."""

from dataclasses import dataclass

from yani_backend.application.agents.schemas import AgentConflictRecord, AgentOutput


@dataclass(frozen=True, slots=True)
class UnifiedResult:
    summary: str
    findings: tuple[str, ...]
    recommendations: tuple[str, ...]
    affected_files: tuple[str, ...]
    required_tests: tuple[str, ...]
    proposed_changes: tuple[dict[str, object], ...]
    conflicts: tuple[AgentConflictRecord, ...]
    proposal_ready: bool


class FinalAssembler:
    def assemble(
        self, outputs: tuple[AgentOutput, ...], conflicts: tuple[AgentConflictRecord, ...]
    ) -> UnifiedResult:
        files = tuple(dict.fromkeys(path for output in outputs for path in output.affected_files))
        return UnifiedResult(
            summary=" ".join(output.summary for output in outputs),
            findings=tuple(item for output in outputs for item in output.findings),
            recommendations=tuple(item for output in outputs for item in output.recommendations),
            affected_files=files,
            required_tests=tuple(item for output in outputs for item in output.required_tests),
            proposed_changes=tuple(item for output in outputs for item in output.proposed_changes),
            conflicts=conflicts,
            proposal_ready=not conflicts,
        )
