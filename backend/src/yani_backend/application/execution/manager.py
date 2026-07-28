"""Controlled execution lifecycle coordinator."""

import asyncio
import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from yani_backend.application.execution.cancellation import (
    CancellationRegistry,
    CancellationToken,
)
from yani_backend.application.execution.exceptions import (
    ApprovalRequiredError,
    ExecutionConflictError,
    ExecutionNotFoundError,
    RunnerUnavailableError,
)
from yani_backend.application.execution.output_stream import OutputStreamBroker
from yani_backend.application.execution.repository import ExecutionRepositoryPort
from yani_backend.application.execution.runners.base import (
    ExecutionRunner,
    RunnerCapability,
    RunnerRequest,
)
from yani_backend.application.execution.schemas import (
    ApprovalStatus,
    ExecutionEvent,
    ExecutionEventType,
    ExecutionJobRecord,
    ExecutionPlanSpec,
    ExecutionStatus,
    ExecutionStream,
    RunnerType,
)
from yani_backend.application.execution.security import EnvironmentFilter, SecretFilter
from yani_backend.application.execution.validator import ExecutionValidator

logger = logging.getLogger(__name__)


class ExecutionManager:
    """Revalidate, queue, stream, cancel, and record approved execution plans."""

    def __init__(
        self,
        *,
        repository: ExecutionRepositoryPort,
        validator: ExecutionValidator,
        runners: dict[RunnerType, ExecutionRunner],
        workspace_root: Path,
        default_runner: RunnerType,
        output_broker: OutputStreamBroker | None = None,
        cancellation: CancellationRegistry | None = None,
        environment_filter: EnvironmentFilter | None = None,
    ) -> None:
        self._repository = repository
        self._validator = validator
        self._runners = runners
        self._workspace_root = workspace_root.resolve()
        self._default_runner = default_runner
        self._broker = output_broker or OutputStreamBroker()
        self._cancellation = cancellation or CancellationRegistry()
        self._environment_filter = environment_filter or EnvironmentFilter()
        self._secret_filter = SecretFilter()
        self._tasks: dict[UUID, asyncio.Task[None]] = {}
        self._sequences: dict[UUID, int] = {}

    async def capabilities(self) -> tuple[RunnerCapability, ...]:
        return tuple(
            await asyncio.gather(*(runner.capability() for runner in self._runners.values()))
        )

    async def queue(
        self,
        *,
        plan_id: UUID,
        user_id: UUID,
        runner_type: RunnerType | None = None,
    ) -> ExecutionJobRecord:
        plan = await self._repository.get_plan(plan_id, user_id)
        if plan is None:
            raise ExecutionNotFoundError("Execution plan was not found")
        if plan.expires_at <= datetime.now(UTC):
            raise ExecutionConflictError("Execution plan has expired")
        if (
            plan.approval_status is not ApprovalStatus.APPROVED
            or plan.status is not ExecutionStatus.APPROVED
        ):
            raise ApprovalRequiredError("The execution plan requires explicit approval")
        plan = self._validator.validate_plan(plan)
        selected = runner_type or self._default_runner
        runner = self._runners.get(selected)
        if runner is None:
            raise RunnerUnavailableError(f"Runner '{selected.value}' is not configured")
        capability = await runner.capability()
        if not capability.available:
            raise RunnerUnavailableError(capability.detail)
        job = await self._repository.create_job(
            plan_id=plan.id, user_id=user_id, runner_type=selected
        )
        if job is None:
            raise ExecutionNotFoundError("Execution plan was not found")
        self._sequences[job.id] = 0
        token = self._cancellation.create(job.id)
        await self._publish(
            job.id,
            ExecutionEventType.QUEUED,
            ExecutionStream.SYSTEM,
            f"Execution queued with {selected.value} runner.",
        )
        task = asyncio.create_task(
            self._execute(job, plan, runner, token), name=f"yani-execution-{job.id}"
        )
        self._tasks[job.id] = task
        logger.info(
            "execution_queued job_id=%s plan_id=%s runner=%s commands=%d",
            job.id,
            plan.id,
            selected.value,
            len(plan.commands),
        )
        return job

    async def cancel(self, job_id: UUID, user_id: UUID) -> bool:
        job = await self._repository.get_job(job_id, user_id)
        if job is None:
            raise ExecutionNotFoundError("Execution job was not found")
        if job.status not in {ExecutionStatus.QUEUED, ExecutionStatus.RUNNING}:
            return False
        return self._cancellation.cancel(job_id)

    async def stop_all(self, user_id: UUID) -> int:
        job_ids = await self._repository.active_job_ids(user_id)
        return self._cancellation.cancel_many(job_ids)

    async def stream(
        self, job_id: UUID, user_id: UUID, *, after: int = 0
    ) -> AsyncIterator[ExecutionEvent]:
        job = await self._repository.get_job(job_id, user_id)
        if job is None:
            raise ExecutionNotFoundError("Execution job was not found")
        persisted = await self._repository.list_events(job_id, user_id)
        for event in persisted:
            if event.sequence_number > after:
                after = event.sequence_number
                yield event
        if job.status in {
            ExecutionStatus.COMPLETED,
            ExecutionStatus.FAILED,
            ExecutionStatus.CANCELLED,
            ExecutionStatus.TIMED_OUT,
        }:
            return
        async for event in self._broker.stream(job_id, after=after):
            yield event

    async def shutdown(self) -> None:
        for job_id in tuple(self._tasks):
            self._cancellation.cancel(job_id)
        if self._tasks:
            await asyncio.gather(*tuple(self._tasks.values()), return_exceptions=True)

    async def _execute(
        self,
        job: ExecutionJobRecord,
        plan: ExecutionPlanSpec,
        runner: ExecutionRunner,
        cancellation: CancellationToken,
    ) -> None:
        started = datetime.now(UTC)
        final_status = ExecutionStatus.COMPLETED
        final_exit_code: int | None = 0
        failure_reason: str | None = None
        truncated = False
        await self._repository.set_plan_status(plan.id, status=ExecutionStatus.RUNNING)
        await self._repository.update_job(
            job.id, status=ExecutionStatus.RUNNING, started_at=started
        )
        await self._publish(
            job.id, ExecutionEventType.STARTED, ExecutionStream.SYSTEM, "Execution started."
        )
        try:
            for command in plan.commands:
                if cancellation.cancelled:
                    final_status = ExecutionStatus.CANCELLED
                    final_exit_code = None
                    failure_reason = "Execution was cancelled"
                    break
                await self._publish(
                    job.id,
                    ExecutionEventType.PROGRESS,
                    ExecutionStream.SYSTEM,
                    f"Starting command {command.execution_order + 1}: {command.executable}",
                )

                async def output(stream: ExecutionStream, content: str) -> None:
                    event_type = (
                        ExecutionEventType.STDERR
                        if stream is ExecutionStream.STDERR
                        else ExecutionEventType.STDOUT
                    )
                    if stream is ExecutionStream.SYSTEM:
                        event_type = ExecutionEventType.WARNING
                    await self._publish(job.id, event_type, stream, content)

                result = await runner.run(
                    RunnerRequest(
                        job_id=job.id,
                        command=command,
                        workspace_root=self._workspace_root,
                        resource_limits=plan.resource_limits,
                        environment=self._environment_filter.filtered(
                            command.environment_variable_names
                        ),
                        modifications_approved=bool(command.expected_changes),
                    ),
                    cancellation,
                    output,
                )
                truncated = truncated or result.output_truncated
                await self._repository.update_command(
                    command.id,
                    status=result.status,
                    exit_code=result.exit_code,
                    duration_ms=result.duration_ms,
                )
                final_status = result.status
                final_exit_code = result.exit_code
                failure_reason = result.failure_reason
                if result.status is not ExecutionStatus.COMPLETED and command.stop_plan_on_failure:
                    break
            completed = datetime.now(UTC)
            event_type = {
                ExecutionStatus.COMPLETED: ExecutionEventType.COMPLETED,
                ExecutionStatus.CANCELLED: ExecutionEventType.CANCELLED,
                ExecutionStatus.TIMED_OUT: ExecutionEventType.TIMEOUT,
            }.get(final_status, ExecutionEventType.FAILED)
            await self._repository.set_plan_status(plan.id, status=final_status)
            await self._repository.update_job(
                job.id,
                status=final_status,
                completed_at=completed,
                cancelled_at=completed if final_status is ExecutionStatus.CANCELLED else None,
                exit_code=final_exit_code,
                failure_reason=self._safe_failure(failure_reason),
                output_truncated=truncated,
            )
            await self._publish(
                job.id,
                event_type,
                ExecutionStream.SYSTEM,
                self._completion_message(final_status, final_exit_code, truncated),
            )
        except Exception as exc:
            logger.exception("execution_failed job_id=%s", job.id)
            completed = datetime.now(UTC)
            reason = self._safe_failure(str(exc)) or "Execution failed"
            await self._repository.set_plan_status(plan.id, status=ExecutionStatus.FAILED)
            await self._repository.update_job(
                job.id,
                status=ExecutionStatus.FAILED,
                completed_at=completed,
                failure_reason=reason,
                output_truncated=truncated,
            )
            await self._publish(job.id, ExecutionEventType.FAILED, ExecutionStream.SYSTEM, reason)
        finally:
            self._cancellation.release(job.id)
            self._tasks.pop(job.id, None)

    async def _publish(
        self,
        job_id: UUID,
        event_type: ExecutionEventType,
        stream: ExecutionStream,
        content: str,
    ) -> None:
        sequence = self._sequences.get(job_id, 0) + 1
        self._sequences[job_id] = sequence
        safe_content = self._secret_filter.redact(content)[:65536]
        event = ExecutionEvent(
            job_id=job_id,
            sequence_number=sequence,
            event=event_type,
            stream=stream,
            content=safe_content,
        )
        await self._repository.append_event(event)
        await self._broker.publish(event)

    def _safe_failure(self, value: str | None) -> str | None:
        return self._secret_filter.redact(value)[:1000] if value else None

    @staticmethod
    def _completion_message(status: ExecutionStatus, exit_code: int | None, truncated: bool) -> str:
        suffix = " Output was truncated." if truncated else ""
        if status is ExecutionStatus.COMPLETED:
            return f"Execution completed with exit code {exit_code}.{suffix}"
        if status is ExecutionStatus.CANCELLED:
            return f"Execution cancelled.{suffix}"
        if status is ExecutionStatus.TIMED_OUT:
            return f"Execution timed out.{suffix}"
        return f"Execution failed with exit code {exit_code}.{suffix}"
