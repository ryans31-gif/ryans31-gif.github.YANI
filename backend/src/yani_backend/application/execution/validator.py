"""Whole-command and whole-plan validation."""

import re
from dataclasses import replace

from yani_backend.application.execution.exceptions import ExecutionValidationError
from yani_backend.application.execution.resource_limits import validate_resource_limits
from yani_backend.application.execution.schemas import (
    CommandCategory,
    ExecutionCommandSpec,
    ExecutionPlanSpec,
    RiskLevel,
)
from yani_backend.application.execution.security import (
    ArgumentInspector,
    EnvironmentFilter,
    ExecutablePolicy,
    PathGuard,
)

_HOST = re.compile(r"^[A-Za-z0-9.-]+(?::[0-9]{1,5})?$")


class ExecutionValidator:
    def __init__(
        self,
        *,
        path_guard: PathGuard,
        executable_policy: ExecutablePolicy | None = None,
        argument_inspector: ArgumentInspector | None = None,
        environment_filter: EnvironmentFilter | None = None,
    ) -> None:
        self.path_guard = path_guard
        self.executable_policy = executable_policy or ExecutablePolicy()
        self.argument_inspector = argument_inspector or ArgumentInspector()
        self.environment_filter = environment_filter or EnvironmentFilter()

    def normalize_command(self, command: ExecutionCommandSpec) -> ExecutionCommandSpec:
        executable, default_category = self.executable_policy.validate(command.executable)
        self.argument_inspector.validate(executable, command.arguments)
        category = self.argument_inspector.infer_category(
            executable, command.arguments, default_category
        )
        working_directory = self.path_guard.validate_relative(command.working_directory)
        environment_names = self.environment_filter.validate_names(
            command.environment_variable_names
        )
        expected_changes = tuple(
            self.path_guard.validate_relative(path, allow_current=False)
            for path in command.expected_changes
        )
        if not 1 <= command.timeout_seconds <= 7200:
            raise ExecutionValidationError("Command timeout must be between 1 and 7200 seconds")
        if command.execution_order < 0:
            raise ExecutionValidationError("Execution order cannot be negative")
        if command.network.required:
            if not command.network.reason or not command.network.reason.strip():
                raise ExecutionValidationError("Network access requires an explicit reason")
            if not command.network.allowed_hosts:
                raise ExecutionValidationError("Network access requires expected hosts")
            if any(not _HOST.fullmatch(host) for host in command.network.allowed_hosts):
                raise ExecutionValidationError("Network hosts must be explicit host names")
        if category is CommandCategory.MIGRATION:
            target = " ".join(command.arguments).lower()
            if "production" in target or "prod" in target.split():
                raise ExecutionValidationError("Production database migrations are forbidden")
        if command.risk_level is RiskLevel.CRITICAL:
            raise ExecutionValidationError("Critical commands cannot be planned")
        return replace(
            command,
            executable=executable,
            category=category,
            working_directory=working_directory,
            environment_variable_names=environment_names,
            expected_changes=expected_changes,
        )

    def validate_plan(self, plan: ExecutionPlanSpec) -> ExecutionPlanSpec:
        if not plan.title.strip() or not plan.purpose.strip():
            raise ExecutionValidationError("Execution plan title and purpose are required")
        if not plan.commands:
            raise ExecutionValidationError("Execution plan must contain at least one command")
        if len(plan.commands) > 25:
            raise ExecutionValidationError("Execution plan exceeds the 25-command limit")
        validate_resource_limits(plan.resource_limits)
        normalized = tuple(self.normalize_command(command) for command in plan.commands)
        order = [command.execution_order for command in normalized]
        if len(order) != len(set(order)):
            raise ExecutionValidationError("Execution order values must be unique")
        if plan.expires_at <= plan.created_at:
            raise ExecutionValidationError("Execution plan expiry must follow creation")
        return replace(
            plan, commands=tuple(sorted(normalized, key=lambda item: item.execution_order))
        )
