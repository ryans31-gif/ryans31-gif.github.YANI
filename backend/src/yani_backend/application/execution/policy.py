"""Permission decisions independent of runner behavior."""

from datetime import UTC, datetime

from yani_backend.application.execution.schemas import (
    ExecutionCommandSpec,
    PermissionDecision,
    PermissionGrantRecord,
    PermissionScope,
    RiskLevel,
)


class ExecutionPolicy:
    def decide(
        self,
        command: ExecutionCommandSpec,
        grants: tuple[PermissionGrantRecord, ...] = (),
        *,
        now: datetime | None = None,
    ) -> PermissionDecision:
        current = now or datetime.now(UTC)
        if command.risk_level is RiskLevel.CRITICAL:
            return PermissionDecision.DENY
        if command.risk_level is RiskLevel.HIGH:
            return PermissionDecision.ASK
        for grant in grants:
            if not grant.is_available(now=current):
                continue
            if (
                grant.scope is PermissionScope.GLOBAL_LOW_RISK
                and command.risk_level is not RiskLevel.LOW
            ):
                continue
            if grant.allowed_categories and command.category not in grant.allowed_categories:
                continue
            if (
                grant.allowed_directories
                and command.working_directory not in grant.allowed_directories
            ):
                continue
            if command.network.required and not grant.network_allowed:
                continue
            if command.expected_changes and not grant.modifications_allowed:
                continue
            return PermissionDecision.ALLOW
        return PermissionDecision.ASK
