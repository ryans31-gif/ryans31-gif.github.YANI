"""Secret-safe execution result summaries for users and the orchestrator."""

from dataclasses import dataclass
from uuid import UUID

from yani_backend.application.execution.repository import ExecutionRepositoryPort
from yani_backend.application.execution.schemas import ExecutionStatus
from yani_backend.application.execution.security.secret_filter import SecretFilter
from yani_backend.application.services.execution_service import ExecutionService


@dataclass(frozen=True, slots=True)
class ExecutionSummary:
    job_id: UUID
    status: ExecutionStatus
    exit_code: int | None
    commands: tuple[str, ...]
    important_output: str
    output_truncated: bool


class ExecutionAuditService:
    def __init__(self, repository: ExecutionRepositoryPort, execution: ExecutionService) -> None:
        self._repository = repository
        self._execution = execution
        self._secrets = SecretFilter()

    async def summarize(self, job_id: UUID, user_id: UUID) -> ExecutionSummary:
        job = await self._execution.get_job(job_id, user_id)
        plan = await self._execution.get_plan(job.plan_id, user_id)
        events = await self._repository.list_events(job_id, user_id)
        output = "".join(event.content for event in events[-20:])[-4000:]
        return ExecutionSummary(
            job_id=job.id,
            status=job.status,
            exit_code=job.exit_code,
            commands=tuple(
                " ".join((command.executable, *command.arguments)) for command in plan.commands
            ),
            important_output=self._secrets.redact(output),
            output_truncated=job.output_truncated,
        )
