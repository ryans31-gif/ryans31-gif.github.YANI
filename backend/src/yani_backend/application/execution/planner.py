"""Structured plan construction and passive tool discovery."""

import json
import re
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from yani_backend.application.execution.exceptions import ExecutionDeniedError
from yani_backend.application.execution.policy import ExecutionPolicy
from yani_backend.application.execution.risk_classifier import RiskClassifier, maximum_risk
from yani_backend.application.execution.schemas import (
    ApprovalStatus,
    ExecutionCommandSpec,
    ExecutionPlanSpec,
    ExecutionStatus,
    NetworkRequirement,
    PermissionDecision,
    ResourceLimits,
    RiskLevel,
    RunnerType,
)
from yani_backend.application.execution.validator import ExecutionValidator


@dataclass(frozen=True, slots=True)
class CommandDraft:
    executable: str
    arguments: tuple[str, ...] = ()
    working_directory: str = "."
    environment_variable_names: tuple[str, ...] = ()
    expected_output: str = "Command completes with a clear exit status"
    expected_changes: tuple[str, ...] = ()
    timeout_seconds: int = 300
    network: NetworkRequirement = field(default_factory=NetworkRequirement)
    execution_order: int = 0
    stop_plan_on_failure: bool = True


@dataclass(frozen=True, slots=True)
class DiscoveredCommand:
    title: str
    source: str
    command: CommandDraft


class ExecutionPlanner:
    def __init__(
        self,
        *,
        validator: ExecutionValidator,
        risk_classifier: RiskClassifier | None = None,
        policy: ExecutionPolicy | None = None,
        plan_ttl: timedelta = timedelta(minutes=30),
    ) -> None:
        self.validator = validator
        self.risk_classifier = risk_classifier or RiskClassifier()
        self.policy = policy or ExecutionPolicy()
        self.plan_ttl = plan_ttl

    def create(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        conversation_id: UUID | None,
        title: str,
        purpose: str,
        drafts: tuple[CommandDraft, ...],
        resource_limits: ResourceLimits | None = None,
        runner_type: RunnerType = RunnerType.DOCKER,
        now: datetime | None = None,
    ) -> ExecutionPlanSpec:
        created_at = now or datetime.now(UTC)
        resolved_limits = resource_limits or ResourceLimits()
        commands: list[ExecutionCommandSpec] = []
        for index, draft in enumerate(drafts):
            executable, default_category = self.validator.executable_policy.validate(
                draft.executable
            )
            category = self.validator.argument_inspector.infer_category(
                executable, draft.arguments, default_category
            )
            risk = self.risk_classifier.classify(
                category=category,
                executable=executable,
                arguments=draft.arguments,
                working_directory=draft.working_directory,
                expected_changes=draft.expected_changes,
                network=draft.network,
                runner_type=runner_type,
            )
            command = ExecutionCommandSpec(
                id=uuid4(),
                executable=executable,
                arguments=draft.arguments,
                working_directory=draft.working_directory,
                environment_variable_names=draft.environment_variable_names,
                expected_output=draft.expected_output,
                expected_changes=draft.expected_changes,
                timeout_seconds=draft.timeout_seconds,
                network=draft.network,
                risk_level=risk,
                category=category,
                execution_order=draft.execution_order if draft.execution_order else index,
                stop_plan_on_failure=draft.stop_plan_on_failure,
            )
            commands.append(self.validator.normalize_command(command))
        risks = tuple(command.risk_level for command in commands)
        if RiskLevel.CRITICAL in risks:
            raise ExecutionDeniedError("Critical execution plans are always denied")
        decisions = tuple(self.policy.decide(command) for command in commands)
        if PermissionDecision.DENY in decisions:
            raise ExecutionDeniedError("Execution plan violates command policy")
        expected_changes = tuple(
            dict.fromkeys(path for command in commands for path in command.expected_changes)
        )
        network_commands = tuple(command for command in commands if command.network.required)
        network = NetworkRequirement(
            required=bool(network_commands),
            reason="; ".join(
                command.network.reason or "network requested" for command in network_commands
            )
            or None,
            allowed_hosts=tuple(
                dict.fromkeys(
                    host for command in network_commands for host in command.network.allowed_hosts
                )
            ),
            credentials_required=any(
                command.network.credentials_required for command in network_commands
            ),
        )
        plan = ExecutionPlanSpec(
            id=uuid4(),
            user_id=user_id,
            project_id=project_id,
            conversation_id=conversation_id,
            title=title.strip(),
            purpose=purpose.strip(),
            commands=tuple(commands),
            risk_level=maximum_risk(risks),
            expected_changes=expected_changes,
            network=network,
            environment_requirements=tuple(
                dict.fromkeys(
                    name for command in commands for name in command.environment_variable_names
                )
            ),
            timeout_seconds=sum(command.timeout_seconds for command in commands),
            resource_limits=resolved_limits,
            approval_status=ApprovalStatus.PENDING,
            status=ExecutionStatus.APPROVAL_REQUIRED,
            created_at=created_at,
            expires_at=created_at + self.plan_ttl,
            updated_at=created_at,
        )
        return self.validator.validate_plan(plan)


class ToolDiscovery:
    """Read configuration and return proposals; never execute discovered commands."""

    def discover(self, workspace_root: Path) -> tuple[DiscoveredCommand, ...]:
        proposals: list[DiscoveredCommand] = []
        package_json = workspace_root / "package.json"
        if package_json.is_file():
            try:
                data = json.loads(package_json.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                data = {}
            scripts = data.get("scripts") if isinstance(data, dict) else None
            if isinstance(scripts, dict):
                for name in sorted(key for key in scripts if isinstance(key, str)):
                    proposals.append(
                        DiscoveredCommand(
                            title=f"Run package script: {name}",
                            source="package.json",
                            command=CommandDraft(executable="npm", arguments=("run", name)),
                        )
                    )
        pyproject = workspace_root / "pyproject.toml"
        if pyproject.is_file():
            try:
                data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            except (OSError, tomllib.TOMLDecodeError):
                data = {}
            tools = data.get("tool") if isinstance(data, dict) else None
            if isinstance(tools, dict):
                for tool, command in (("pytest", "pytest"), ("ruff", "ruff"), ("mypy", "mypy")):
                    if tool in tools:
                        proposals.append(
                            DiscoveredCommand(
                                title=f"Run configured {tool}",
                                source="pyproject.toml",
                                command=CommandDraft(executable=command),
                            )
                        )
        makefile = workspace_root / "Makefile"
        if makefile.is_file():
            try:
                lines = makefile.read_text(encoding="utf-8").splitlines()
            except OSError:
                lines = []
            for target in sorted(
                {
                    match.group(1)
                    for line in lines
                    if (match := re.match(r"^([A-Za-z0-9_.-]+):(?:\s|$)", line))
                    and not match.group(1).startswith(".")
                }
            ):
                proposals.append(
                    DiscoveredCommand(
                        title=f"Run Make target: {target}",
                        source="Makefile",
                        command=CommandDraft(executable="make", arguments=(target,)),
                    )
                )
        return tuple(proposals)
