"""Deterministic specialist-agent orchestration contracts."""

from uuid import uuid4

import pytest

from yani_backend.application.agents.capability_matcher import CapabilityMatcher
from yani_backend.application.agents.definitions import builtin_agent_definitions
from yani_backend.application.agents.exceptions import InvalidTaskGraphError
from yani_backend.application.agents.output_validator import AgentOutputValidator
from yani_backend.application.agents.registry import AgentRegistry
from yani_backend.application.agents.schemas import (
    AgentCapability,
    AgentOutput,
    AgentRole,
    ReviewOutcome,
    TaskSpec,
    TaskStatus,
)
from yani_backend.application.orchestration.conflict_detector import OrchestrationConflictDetector
from yani_backend.application.orchestration.consensus import consensus
from yani_backend.application.orchestration.file_ownership import (
    FileOwnership,
    FileOwnershipManager,
)
from yani_backend.application.orchestration.task_graph import TaskGraph


def test_capability_matching_skips_disabled_agents() -> None:
    registry = AgentRegistry(builtin_agent_definitions())
    backend = registry.by_role(AgentRole.BACKEND_ENGINEER)
    assert backend is not None
    registry.update(backend.id, enabled=False)
    task = TaskSpec(
        title="API",
        expected_output="contract",
        required_capabilities=(AgentCapability.BACKEND_DEVELOPMENT,),
    )
    with pytest.raises(LookupError):
        CapabilityMatcher(registry).select(task)


def test_task_graph_rejects_cycles_and_finds_ready_tasks() -> None:
    first = TaskSpec(title="first", expected_output="one")
    second = TaskSpec(title="second", expected_output="two", dependencies=(first.task_id,))
    graph = TaskGraph((first, second))
    assert [item.task_id for item in graph.ready()] == [first.task_id]
    graph.mark(first.task_id, TaskStatus.COMPLETED)
    assert [item.task_id for item in graph.ready()] == [second.task_id]
    cycle_a_id, cycle_b_id = uuid4(), uuid4()
    cycle_a = TaskSpec(
        task_id=cycle_a_id, title="cycle-a", expected_output="x", dependencies=(cycle_b_id,)
    )
    cycle_b = TaskSpec(
        task_id=cycle_b_id, title="cycle-b", expected_output="y", dependencies=(cycle_a_id,)
    )
    with pytest.raises(InvalidTaskGraphError):
        TaskGraph((cycle_a, cycle_b))


def test_file_ownership_prevents_overlapping_writes() -> None:
    manager = FileOwnershipManager()
    run_id, first, second = uuid4(), uuid4(), uuid4()
    assert manager.acquire(FileOwnership(run_id, first, "src/api.py"))
    assert not manager.acquire(FileOwnership(run_id, second, "src/api.py"))
    manager.release_task(first)
    assert manager.acquire(FileOwnership(run_id, second, "src/api.py"))


def test_output_contract_validation_and_conflict_detection() -> None:
    task_one, task_two = uuid4(), uuid4()
    validator = AgentOutputValidator()
    first = validator.validate(
        {
            "task_id": str(task_one),
            "agent_role": "backend_engineer",
            "summary": "one",
            "affected_files": ["src/api.py"],
        }
    )
    second = AgentOutput(
        task_two, AgentRole.FRONTEND_ENGINEER, "two", affected_files=("src/api.py",)
    )
    conflicts = OrchestrationConflictDetector().detect_overlapping_files((first, second))
    assert conflicts and conflicts[0].user_decision_required


def test_incompatible_recommendations_require_user_decision() -> None:
    first = AgentOutput(uuid4(), AgentRole.BACKEND_ENGINEER, "one", recommendations=("Use REST",))
    second = AgentOutput(
        uuid4(), AgentRole.FRONTEND_ENGINEER, "two", recommendations=("Use GraphQL",)
    )
    conflicts = OrchestrationConflictDetector().detect_incompatible_recommendations((first, second))
    assert conflicts and conflicts[0].user_decision_required


def test_consensus_is_advisory_and_policy_can_block() -> None:
    assert consensus((ReviewOutcome.APPROVED, ReviewOutcome.APPROVED_WITH_NOTES)) == "majority"
    assert consensus((ReviewOutcome.APPROVED,), policy_blocked=True) == "policy_blocked"
