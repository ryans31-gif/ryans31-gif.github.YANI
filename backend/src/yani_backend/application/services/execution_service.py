"""Authenticated execution-plan use cases."""

from uuid import UUID

from yani_backend.application.execution.exceptions import ExecutionNotFoundError
from yani_backend.application.execution.planner import CommandDraft, ExecutionPlanner
from yani_backend.application.execution.repository import ExecutionRepositoryPort
from yani_backend.application.execution.schemas import (
    ExecutionJobRecord,
    ExecutionPlanSpec,
    ResourceLimits,
    RunnerType,
)
from yani_backend.application.services.conversation_service import ConversationService
from yani_backend.application.services.project_service import ProjectService


class ExecutionService:
    """Own plan creation and ownership checks without runner concerns."""

    def __init__(
        self,
        *,
        repository: ExecutionRepositoryPort,
        planner: ExecutionPlanner,
        projects: ProjectService,
        conversations: ConversationService,
    ) -> None:
        self._repository = repository
        self._planner = planner
        self._projects = projects
        self._conversations = conversations

    async def create_plan(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        conversation_id: UUID | None,
        title: str,
        purpose: str,
        commands: tuple[CommandDraft, ...],
        resource_limits: ResourceLimits | None = None,
        runner_type: RunnerType = RunnerType.DOCKER,
    ) -> ExecutionPlanSpec:
        await self._projects.get(project_id, user_id)
        if conversation_id is not None:
            conversation = await self._conversations.get_accessible(conversation_id, user_id)
            if conversation.project_id != project_id:
                raise ExecutionNotFoundError("Conversation is not part of this project")
        plan = self._planner.create(
            user_id=user_id,
            project_id=project_id,
            conversation_id=conversation_id,
            title=title,
            purpose=purpose,
            drafts=commands,
            resource_limits=resource_limits,
            runner_type=runner_type,
        )
        return await self._repository.create_plan(plan)

    async def get_plan(self, plan_id: UUID, user_id: UUID) -> ExecutionPlanSpec:
        plan = await self._repository.get_plan(plan_id, user_id)
        if plan is None:
            raise ExecutionNotFoundError("Execution plan was not found")
        await self._projects.get(plan.project_id, user_id)
        return plan

    async def get_job(self, job_id: UUID, user_id: UUID) -> ExecutionJobRecord:
        job = await self._repository.get_job(job_id, user_id)
        if job is None:
            raise ExecutionNotFoundError("Execution job was not found")
        return job

    async def history(
        self, user_id: UUID, project_id: UUID | None, *, limit: int = 50
    ) -> tuple[ExecutionJobRecord, ...]:
        if project_id is not None:
            await self._projects.get(project_id, user_id)
        return await self._repository.list_history(user_id, project_id, limit=min(limit, 200))
