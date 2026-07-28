"""Bounded orchestration manager using deterministic mock specialists by default."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Any
from uuid import UUID, uuid4

from yani_backend.application.agents.capability_matcher import CapabilityMatcher
from yani_backend.application.agents.communication import AgentMessageBus
from yani_backend.application.agents.context_builder import AgentContextBuilder
from yani_backend.application.agents.output_validator import AgentOutputValidator
from yani_backend.application.agents.registry import AgentRegistry
from yani_backend.application.agents.schemas import (
    AgentDefinitionRecord,
    AgentOutput,
    AgentRole,
    OrchestrationMode,
    OrchestrationStatus,
    ReviewOutcome,
    TaskStatus,
)
from yani_backend.application.ai.gateway import ModelGateway
from yani_backend.application.ai.providers import ProviderMessage
from yani_backend.application.errors import ResourceNotFoundError
from yani_backend.application.orchestration.conflict_detector import OrchestrationConflictDetector
from yani_backend.application.orchestration.event_stream import (
    OrchestrationEvent,
    OrchestrationEventStream,
)
from yani_backend.application.orchestration.file_ownership import (
    FileOwnership,
    FileOwnershipManager,
)
from yani_backend.application.orchestration.final_assembler import FinalAssembler, UnifiedResult
from yani_backend.application.orchestration.review_manager import ReviewManager
from yani_backend.application.orchestration.scheduler import BoundedScheduler
from yani_backend.application.orchestration.schemas import (
    ConflictRecord,
    OrchestrationRecord,
    ResultRecord,
    TaskRecord,
)
from yani_backend.application.orchestration.task_decomposer import TaskDecomposer
from yani_backend.application.orchestration.task_graph import TaskGraph
from yani_backend.domain.value_objects import MessageRole
from yani_backend.infrastructure.database.repositories.orchestration import (
    SQLAlchemyOrchestrationRepository,
)

logger = logging.getLogger(__name__)


class OrchestrationManager:
    def __init__(
        self,
        *,
        repository: SQLAlchemyOrchestrationRepository,
        maximum_tasks: int = 50,
        maximum_concurrent_agents: int = 3,
        maximum_duration_seconds: int = 1800,
        gateway: ModelGateway | None = None,
    ) -> None:
        self._repository = repository
        self._registry = AgentRegistry()
        self._matcher = CapabilityMatcher(self._registry)
        self._decomposer = TaskDecomposer()
        self._validator = AgentOutputValidator()
        self._context_builder = AgentContextBuilder()
        self._conflicts = OrchestrationConflictDetector()
        self._assembler = FinalAssembler()
        self._review_manager = ReviewManager()
        self._maximum_tasks = maximum_tasks
        self._maximum_concurrent_agents = maximum_concurrent_agents
        self._maximum_duration_seconds = maximum_duration_seconds
        self._gateway = gateway
        self._jobs: dict[UUID, asyncio.Task[None]] = {}
        self._events: dict[UUID, OrchestrationEventStream] = defaultdict(OrchestrationEventStream)
        self._results: dict[UUID, list[ResultRecord]] = defaultdict(list)
        self._reviews: dict[UUID, list[Any]] = defaultdict(list)
        self._unified: dict[UUID, UnifiedResult] = {}
        self._messages = AgentMessageBus()
        self._ownership = FileOwnershipManager()

    async def initialize(self) -> None:
        await self._repository.seed_agents(self._registry.list())

    async def _record_event(self, run_id: UUID, event_type: str, data: dict[str, Any]) -> None:
        sequence = await self._repository.next_event_sequence(run_id)
        event = self._events[run_id].emit(event_type, data, sequence=sequence)
        await self._repository.save_event(run_id, event)

    async def list_agents(self) -> tuple[AgentDefinitionRecord, ...]:
        return await self._repository.list_agents()

    async def update_agent(
        self, agent_id: UUID, *, enabled: bool | None = None, model_name: str | None = None
    ) -> AgentDefinitionRecord:
        updated = self._registry.update(
            agent_id,
            **{
                key: value
                for key, value in {"enabled": enabled, "model_name": model_name}.items()
                if value is not None
            },
        )
        persisted = await self._repository.update_agent(
            agent_id, enabled=enabled, model_name=model_name
        )
        return persisted or updated

    async def create(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        conversation_id: UUID | None,
        title: str,
        objective: str,
        mode: OrchestrationMode,
        maximum_concurrent_agents: int | None = None,
    ) -> OrchestrationRecord:
        if self._gateway is not None and self._gateway.provider_name != "mock":
            tasks = await self._decomposer.decompose_with_gateway(objective, self._gateway)
        else:
            tasks = self._decomposer.decompose(objective)
        if len(tasks) > self._maximum_tasks:
            raise ValueError("orchestration task limit exceeded")
        graph = TaskGraph(tasks)
        assignments = {task.task_id: self._matcher.select(task).agent.id for task in tasks}
        lead = self._registry.by_role(AgentRole.LEAD_ORCHESTRATOR)
        run = await self._repository.create_run(
            user_id=user_id,
            project_id=project_id,
            conversation_id=conversation_id,
            title=title,
            objective=objective,
            mode=mode,
            maximum_concurrent_agents=min(
                maximum_concurrent_agents or self._maximum_concurrent_agents,
                self._maximum_concurrent_agents,
            ),
            lead_agent_id=lead.id if lead else None,
        )
        await self._repository.save_tasks(run.id, tasks, assignments)
        await self._record_event(
            run.id, "orchestration_created", {"run_id": str(run.id), "task_count": len(graph.tasks)}
        )
        await self._record_event(
            run.id, "plan_ready", {"critical_path": graph.critical_path_length()}
        )
        return run

    async def get(self, run_id: UUID, user_id: UUID) -> OrchestrationRecord:
        record = await self._repository.get_run(run_id, user_id)
        if record is None:
            raise ResourceNotFoundError("Orchestration", str(run_id))
        return record

    async def list(
        self, user_id: UUID, project_id: UUID | None = None
    ) -> tuple[OrchestrationRecord, ...]:
        return await self._repository.list_runs(user_id, project_id)

    async def tasks(self, run_id: UUID, user_id: UUID) -> tuple[TaskRecord, ...]:
        await self.get(run_id, user_id)
        return await self._repository.list_tasks(run_id, user_id)

    async def start(self, run_id: UUID, user_id: UUID) -> OrchestrationRecord:
        run = await self.get(run_id, user_id)
        if run.status is OrchestrationStatus.WAITING_FOR_APPROVAL:
            run = (
                await self._repository.update_run(
                    run_id,
                    user_id,
                    status=OrchestrationStatus.RUNNING,
                    started_at=datetime.now(UTC),
                )
                or run
            )
        if (
            run.status in {OrchestrationStatus.PAUSED, OrchestrationStatus.RUNNING}
            and run_id not in self._jobs
        ):
            await self._record_event(run_id, "orchestration_started", {})
            self._jobs[run_id] = asyncio.create_task(self._execute(run_id, user_id))
        return run

    async def approve(self, run_id: UUID, user_id: UUID) -> OrchestrationRecord:
        """Approve a plan explicitly, then queue it for execution."""
        return await self.start(run_id, user_id)

    async def request_changes(
        self, run_id: UUID, user_id: UUID, feedback: str
    ) -> OrchestrationRecord:
        if not feedback.strip():
            raise ValueError("change feedback is required")
        run = await self.get(run_id, user_id)
        if run.status in {OrchestrationStatus.COMPLETED, OrchestrationStatus.CANCELLED}:
            raise ValueError("completed or cancelled orchestrations cannot be changed")
        await self._record_event(run_id, "user_decision_required", {"feedback": feedback[:1000]})
        return (
            await self._repository.update_run(
                run_id, user_id, status=OrchestrationStatus.WAITING_FOR_USER
            )
            or run
        )

    async def pause(self, run_id: UUID, user_id: UUID) -> OrchestrationRecord:
        await self.get(run_id, user_id)
        return await self._repository.update_run(
            run_id, user_id, status=OrchestrationStatus.PAUSED
        ) or await self.get(run_id, user_id)

    async def resume(self, run_id: UUID, user_id: UUID) -> OrchestrationRecord:
        await self.get(run_id, user_id)
        run = await self._repository.update_run(
            run_id, user_id, status=OrchestrationStatus.RUNNING
        ) or await self.get(run_id, user_id)
        if run_id not in self._jobs:
            self._jobs[run_id] = asyncio.create_task(self._execute(run_id, user_id))
        return run

    async def cancel(self, run_id: UUID, user_id: UUID) -> OrchestrationRecord:
        await self.get(run_id, user_id)
        job = self._jobs.pop(run_id, None)
        if job is not None:
            job.cancel()
        await self._record_event(run_id, "orchestration_cancelled", {})
        return await self._repository.update_run(
            run_id, user_id, status=OrchestrationStatus.CANCELLED, cancelled_at=datetime.now(UTC)
        ) or await self.get(run_id, user_id)

    async def events(self, run_id: UUID, user_id: UUID) -> tuple[OrchestrationEvent, ...]:
        await self.get(run_id, user_id)
        persisted = await self._repository.list_events(run_id, user_id)
        in_memory = self._events[run_id].list()
        # Merge durable replay with the local tail by sequence.  A client can
        # read while the final event commit is still settling; de-duplicating
        # by sequence keeps replay ordered and prevents gaps or duplicates.
        merged = {item.sequence: item for item in persisted}
        merged.update({item.sequence: item for item in in_memory})
        return tuple(merged[key] for key in sorted(merged))

    async def conflicts(self, run_id: UUID, user_id: UUID) -> tuple[ConflictRecord, ...]:
        return await self._repository.list_conflicts(run_id, user_id)

    async def resolve_conflict(
        self, conflict_id: UUID, user_id: UUID, resolution: str
    ) -> ConflictRecord:
        result = await self._repository.resolve_conflict(conflict_id, user_id, resolution)
        if result is None:
            raise ResourceNotFoundError("AgentConflict", str(conflict_id))
        remaining = await self._repository.list_conflicts(result.orchestration_run_id, user_id)
        if remaining and all(item.conflict.status.value == "resolved" for item in remaining):
            await self._record_event(
                result.orchestration_run_id, "conflict_resolved", {"conflict_id": str(conflict_id)}
            )
            await self._repository.update_run(
                result.orchestration_run_id,
                user_id,
                status=OrchestrationStatus.COMPLETED,
                completed_at=datetime.now(UTC),
            )
        return result

    async def results(self, run_id: UUID, user_id: UUID) -> tuple[ResultRecord, ...]:
        await self.get(run_id, user_id)
        persisted = await self._repository.list_results(run_id, user_id)
        return persisted or tuple(self._results.get(run_id, ()))

    async def unified_result(self, run_id: UUID, user_id: UUID) -> UnifiedResult | None:
        await self.get(run_id, user_id)
        result = self._unified.get(run_id)
        if result is not None:
            return result
        outputs = tuple(item.output for item in await self.results(run_id, user_id))
        if not outputs:
            return None
        conflicts = tuple(item.conflict for item in await self.conflicts(run_id, user_id))
        return self._assembler.assemble(outputs, conflicts)

    async def retry_task(self, task_id: UUID, user_id: UUID) -> TaskRecord:
        record = await self._repository.update_task(
            task_id, user_id, TaskStatus.READY, retry_count=0
        )
        if record is None:
            raise ResourceNotFoundError("AgentTask", str(task_id))
        return record

    async def reassign_task(self, task_id: UUID, user_id: UUID, agent_id: UUID) -> TaskRecord:
        agent = self._registry.get(agent_id)
        if not agent.enabled:
            raise ValueError("cannot assign a disabled agent")
        task: TaskRecord | None = None
        for run in await self.list(user_id):
            for item in await self.tasks(run.id, user_id):
                if item.spec.task_id == task_id:
                    task = item
                    break
            if task is not None:
                break
        if task is None:
            raise ResourceNotFoundError("AgentTask", str(task_id))
        if not set(task.spec.required_capabilities).issubset(agent.capabilities):
            raise ValueError("replacement agent does not support the task capabilities")
        record = await self._repository.update_task_assignment(task_id, user_id, agent_id)
        if record is None:
            raise ResourceNotFoundError("AgentTask", str(task_id))
        return record

    async def shutdown(self) -> None:
        jobs = tuple(self._jobs.values())
        for job in jobs:
            job.cancel()
        if jobs:
            await asyncio.gather(*jobs, return_exceptions=True)
        self._jobs.clear()

    async def _execute(self, run_id: UUID, user_id: UUID) -> None:
        graph: TaskGraph | None = None
        try:
            started = time.monotonic()
            task_records = await self.tasks(run_id, user_id)
            graph = TaskGraph(tuple(record.spec for record in task_records))
            run = await self.get(run_id, user_id)
            scheduler = BoundedScheduler(
                maximum_concurrent=min(
                    self._maximum_concurrent_agents, run.maximum_concurrent_agents
                )
            )
            while True:
                if time.monotonic() - started > self._maximum_duration_seconds:
                    raise TimeoutError("orchestration duration exceeded")
                run = await self.get(run_id, user_id)
                if run.status is OrchestrationStatus.CANCELLED:
                    return
                if run.status is OrchestrationStatus.PAUSED:
                    await asyncio.sleep(0.05)
                    continue
                ready = graph.ready()
                if not ready:
                    if all(
                        task.status
                        in {TaskStatus.COMPLETED, TaskStatus.CANCELLED, TaskStatus.SUPERSEDED}
                        for task in graph.tasks.values()
                    ):
                        break
                    await asyncio.sleep(0.05)
                    continue
                for task in ready:
                    graph.mark(task.task_id, TaskStatus.IN_PROGRESS)
                    await self._repository.update_task(
                        task.task_id, user_id, TaskStatus.IN_PROGRESS
                    )
                    await self._record_event(
                        run_id, "task_started", {"task_id": str(task.task_id), "title": task.title}
                    )
                jobs = tuple(
                    lambda task=task: self._run_task(task, run_id, user_id) for task in ready
                )
                outputs = await scheduler.run(jobs)
                for task, output in zip(ready, outputs, strict=True):
                    for path in output.affected_files:
                        normalized = self._validate_relative_path(path)
                        ownership = FileOwnership(run_id, task.task_id, normalized)
                        if not self._ownership.acquire(ownership):
                            await self._record_event(
                                run_id,
                                "conflict_detected",
                                {"task_id": str(task.task_id), "path": normalized},
                            )
                            raise ValueError(f"file ownership conflict for {normalized}")
                        await self._repository.save_ownership(run_id, task.task_id, normalized)
                    graph.mark(task.task_id, TaskStatus.COMPLETED)
                    await self._repository.update_task(task.task_id, user_id, TaskStatus.COMPLETED)
                    result = ResultRecord(
                        uuid4(), task.task_id, self._matcher.select(task).agent.id, output
                    )
                    self._results[run_id].append(result)
                    await self._repository.save_result(result)
                    await self._review_result(run_id, task, result)
                    await self._record_event(
                        run_id,
                        "task_completed",
                        {"task_id": str(task.task_id), "agent_role": output.agent_role.value},
                    )
            outputs = tuple(item.output for item in self._results.get(run_id, ()))
            # Reconcile the durable task state before publishing a terminal run
            # state. This keeps API readers from observing a completed run while
            # a task update is still being committed on a separate session.
            for task in graph.tasks.values():
                if task.status is TaskStatus.COMPLETED:
                    await self._repository.update_task(task.task_id, user_id, TaskStatus.COMPLETED)
            conflicts = self._conflicts.detect_overlapping_files(outputs)
            conflicts += self._conflicts.detect_incompatible_recommendations(outputs)
            for conflict in conflicts:
                await self._repository.save_conflict(run_id, conflict)
                await self._record_event(
                    run_id,
                    "conflict_detected",
                    {"conflict_id": str(conflict.conflict_id), "title": conflict.title},
                )
            self._unified[run_id] = self._assembler.assemble(outputs, conflicts)
            for task in graph.tasks.values():
                self._ownership.release_task(task.task_id)
                await self._repository.release_ownership(run_id, task.task_id)
            status = (
                OrchestrationStatus.WAITING_FOR_USER if conflicts else OrchestrationStatus.COMPLETED
            )
            event = "user_decision_required" if conflicts else "orchestration_completed"
            await self._record_event(run_id, event, {"proposal_ready": not conflicts})
            await self._repository.update_run(
                run_id, user_id, status=status, completed_at=datetime.now(UTC)
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("orchestration_failed", extra={"run_id": str(run_id)})
            await self._record_event(run_id, "task_failed", {"error": type(exc).__name__})
            await self._repository.update_run(
                run_id,
                user_id,
                status=OrchestrationStatus.FAILED,
                failure_reason=type(exc).__name__,
            )
        finally:
            if graph is not None:
                for task in graph.tasks.values():
                    self._ownership.release_task(task.task_id)
                    try:
                        await self._repository.release_ownership(run_id, task.task_id)
                    except Exception:
                        # Cleanup must not hide the original task failure.
                        logger.warning(
                            "orchestration_ownership_cleanup_failed",
                            extra={"run_id": str(run_id), "task_id": str(task.task_id)},
                        )
            self._jobs.pop(run_id, None)

    async def _review_result(self, run_id: UUID, task: Any, result: ResultRecord) -> None:
        reviewers = self._review_manager.required_reviewers(
            task.review_requirements, self._registry.list(enabled_only=True)
        )
        for reviewer in reviewers:
            await self._record_event(
                run_id,
                "review_requested",
                {
                    "task_id": str(task.task_id),
                    "result_id": str(result.id),
                    "reviewer_agent_id": str(reviewer.id),
                },
            )
            review = await self._generate_review(reviewer, result)
            review.update({"result_id": result.id, "reviewer_agent_id": reviewer.id})
            self._reviews[run_id].append(review)
            await self._repository.save_review(review)
            await self._record_event(
                run_id,
                "review_completed",
                {
                    "task_id": str(task.task_id),
                    "result_id": str(result.id),
                    "outcome": review["outcome"],
                },
            )

    async def _generate_review(
        self, reviewer: AgentDefinitionRecord, result: ResultRecord
    ) -> dict[str, object]:
        if self._gateway is None or self._gateway.provider_name == "mock":
            return {
                "outcome": ReviewOutcome.APPROVED_WITH_NOTES.value,
                "comments": "Deterministic review passed in mock mode.",
                "requested_changes": [],
            }
        payload = json.dumps(
            {
                "summary": result.output.summary,
                "findings": result.output.findings,
                "risks": result.output.risks,
                "affected_files": result.output.affected_files,
                "required_tests": result.output.required_tests,
            },
            separators=(",", ":"),
        )
        contract = (
            "Return ONLY JSON with outcome (approved, approved_with_notes, changes_requested, "
            "rejected, or user_decision_required), comments, and requested_changes."
        )
        response = await self._gateway.generate_for_model(
            (
                ProviderMessage(
                    MessageRole.SYSTEM,
                    f"You are the {reviewer.name}. Review a specialist result. {contract}",
                ),
                ProviderMessage(MessageRole.USER, payload),
            ),
            reviewer.model_name,
        )
        try:
            return self._parse_review(self._parse_agent_json(response.content))
        except (ValueError, TypeError, KeyError) as first_error:
            repair = await self._gateway.generate_for_model(
                (
                    ProviderMessage(MessageRole.SYSTEM, contract),
                    ProviderMessage(
                        MessageRole.USER,
                        "Repair this invalid review result. "
                        f"Error: {type(first_error).__name__}\n"
                        f"Original result:\n{response.content[:12000]}",
                    ),
                ),
                reviewer.model_name,
            )
            return self._parse_review(self._parse_agent_json(repair.content))

    @staticmethod
    def _parse_review(value: dict[str, object]) -> dict[str, object]:
        outcome = ReviewOutcome(
            str(value.get("outcome", ReviewOutcome.USER_DECISION_REQUIRED.value))
        )
        requested_changes = value.get("requested_changes", [])
        if not isinstance(requested_changes, list):
            raise TypeError("requested_changes must be a list")
        return {
            "outcome": outcome.value,
            "comments": str(value.get("comments", "No review comments supplied.")),
            "requested_changes": [str(item) for item in requested_changes],
        }

    async def _run_task(self, task: Any, run_id: UUID, user_id: UUID) -> AgentOutput:
        assignment = self._matcher.select(task)
        context = self._context_builder.build(
            task, user_request=task.description, allowed_tools=()
        ).text
        if self._gateway is not None and self._gateway.provider_name != "mock":
            return await self._run_provider_task(task, assignment.agent, context)
        del context, run_id, user_id
        payload = {
            "task_id": str(task.task_id),
            "agent_role": assignment.agent.role.value,
            "summary": f"{assignment.agent.name} completed: {task.title}",
            "findings": [assignment.reason],
            "recommendations": [task.expected_output],
            "required_tests": ["Run the project test suite"],
            "confidence": 0.75,
            "status": TaskStatus.COMPLETED.value,
            "model_name": assignment.agent.model_name,
        }
        return self._validator.validate({key: value for key, value in payload.items()})

    async def _run_provider_task(
        self, task: Any, agent: AgentDefinitionRecord, context: str
    ) -> AgentOutput:
        if self._gateway is None:
            raise RuntimeError("agent gateway is not configured")
        contract = (
            "Return ONLY a JSON object with keys task_id, agent_role, summary, findings, "
            "assumptions, recommendations, alternatives, tradeoffs, risks, proposed_changes, "
            "affected_files, required_tests, dependencies, confidence, unresolved_questions, "
            "status, model_name. proposed_changes may contain a complete proposal object "
            "with proposal_id, operations, files, rationale, and testing_recommendations. "
            "Do not include markdown or hidden reasoning."
        )
        messages = (
            ProviderMessage(
                MessageRole.SYSTEM,
                f"You are the {agent.name}. Work as a bounded specialist. {contract}",
            ),
            ProviderMessage(MessageRole.USER, context),
        )
        response = await self._gateway.generate_for_model(messages, agent.model_name)
        parsed = self._parse_agent_json(response.content)
        parsed.setdefault("task_id", str(task.task_id))
        parsed.setdefault("agent_role", agent.role.value)
        parsed.setdefault("model_name", response.model)
        try:
            return self._validator.validate(parsed)
        except Exception as first_error:
            repair = await self._gateway.generate_for_model(
                (
                    ProviderMessage(MessageRole.SYSTEM, contract),
                    ProviderMessage(
                        MessageRole.USER,
                        "Repair this invalid specialist result. "
                        f"Error: {type(first_error).__name__}\n"
                        f"Original result:\n{response.content[:12000]}",
                    ),
                ),
                agent.model_name,
            )
            repaired = self._parse_agent_json(repair.content)
            repaired.setdefault("task_id", str(task.task_id))
            repaired.setdefault("agent_role", agent.role.value)
            repaired.setdefault("model_name", repair.model)
            return self._validator.validate(repaired)

    @staticmethod
    def _parse_agent_json(content: str) -> dict[str, object]:
        value = content.strip()
        if value.startswith("```"):
            value = value.split("\n", 1)[1] if "\n" in value else value
            value = value.rsplit("```", 1)[0].strip()
        parsed = json.loads(value)
        if not isinstance(parsed, dict):
            raise ValueError("agent response must be a JSON object")
        return {str(key): item for key, item in parsed.items()}

    @staticmethod
    def _validate_relative_path(path: str) -> str:
        normalized = path.replace("\\", "/")
        value = PurePosixPath(normalized)
        if value.is_absolute() or ".." in value.parts or not normalized.strip():
            raise ValueError("agent output contains an unsafe workspace path")
        return str(value)
