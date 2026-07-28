"""Plan, policy, grant, and tool-discovery tests."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from yani_backend.application.execution import (
    CommandCategory,
    ExecutionPlanner,
    ExecutionPolicy,
    PermissionDecision,
    PermissionGrantRecord,
    PermissionScope,
    RiskLevel,
    ToolDiscovery,
)
from yani_backend.application.execution.planner import CommandDraft
from yani_backend.application.execution.schemas import NetworkRequirement
from yani_backend.application.execution.security import PathGuard
from yani_backend.application.execution.validator import ExecutionValidator


def planner(workspace: Path) -> ExecutionPlanner:
    return ExecutionPlanner(validator=ExecutionValidator(path_guard=PathGuard(workspace)))


def test_plan_is_structured_validated_and_requires_approval(tmp_path: Path) -> None:
    plan = planner(tmp_path).create(
        user_id=uuid4(),
        project_id=uuid4(),
        conversation_id=None,
        title="Run backend tests",
        purpose="Verify the service",
        drafts=(CommandDraft(executable="pytest", arguments=("-q",)),),
    )
    assert plan.commands[0].executable == "pytest"
    assert plan.commands[0].arguments == ("-q",)
    assert plan.risk_level is RiskLevel.LOW
    assert plan.status.value == "approval_required"


def test_dependency_install_is_high_risk_and_network_is_explicit(tmp_path: Path) -> None:
    plan = planner(tmp_path).create(
        user_id=uuid4(),
        project_id=uuid4(),
        conversation_id=None,
        title="Install locked dependencies",
        purpose="Restore the frontend dependency graph",
        drafts=(
            CommandDraft(
                executable="npm",
                arguments=("ci",),
                working_directory=".",
                network=NetworkRequirement(
                    required=True,
                    reason="Download locked packages",
                    allowed_hosts=("registry.npmjs.org",),
                ),
            ),
        ),
    )
    assert plan.risk_level is RiskLevel.HIGH
    assert plan.network.required is True


def test_grants_expire_revoke_and_enforce_maximum_use(tmp_path: Path) -> None:
    command = (
        planner(tmp_path)
        .create(
            user_id=uuid4(),
            project_id=uuid4(),
            conversation_id=None,
            title="Test",
            purpose="Test",
            drafts=(CommandDraft(executable="pytest"),),
        )
        .commands[0]
    )
    now = datetime.now(UTC)

    def build_grant(
        *, expires_at: datetime | None, use_count: int, revoked_at: datetime | None
    ) -> PermissionGrantRecord:
        return PermissionGrantRecord(
            id=uuid4(),
            user_id=uuid4(),
            project_id=None,
            capability="execute",
            scope=PermissionScope.GLOBAL_LOW_RISK,
            allowed_categories=(CommandCategory.TEST,),
            allowed_directories=(".",),
            network_allowed=False,
            modifications_allowed=False,
            expires_at=expires_at,
            maximum_uses=1,
            use_count=use_count,
            revoked_at=revoked_at,
            created_at=now,
        )

    active = build_grant(expires_at=now + timedelta(minutes=5), use_count=0, revoked_at=None)
    exhausted = build_grant(expires_at=now + timedelta(minutes=5), use_count=1, revoked_at=None)
    expired = build_grant(expires_at=now - timedelta(seconds=1), use_count=0, revoked_at=None)
    revoked = build_grant(expires_at=None, use_count=0, revoked_at=now)
    policy = ExecutionPolicy()
    assert policy.decide(command, (active,), now=now) is PermissionDecision.ALLOW
    for item in (exhausted, expired, revoked):
        assert policy.decide(command, (item,), now=now) is PermissionDecision.ASK


def test_tool_discovery_only_returns_proposals(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text(
        json.dumps({"scripts": {"test": "vitest", "build": "vite build"}}),
        encoding="utf-8",
    )
    proposals = ToolDiscovery().discover(tmp_path)
    assert [item.command.arguments for item in proposals] == [("run", "build"), ("run", "test")]
    assert all(item.command.executable == "npm" for item in proposals)
