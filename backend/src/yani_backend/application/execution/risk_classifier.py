"""Deterministic command risk classification."""

from yani_backend.application.execution.schemas import (
    CommandCategory,
    NetworkRequirement,
    RiskLevel,
    RunnerType,
)

_ORDER = {
    RiskLevel.LOW: 0,
    RiskLevel.MEDIUM: 1,
    RiskLevel.HIGH: 2,
    RiskLevel.CRITICAL: 3,
}


def maximum_risk(levels: tuple[RiskLevel, ...]) -> RiskLevel:
    return max(levels, key=_ORDER.__getitem__, default=RiskLevel.LOW)


class RiskClassifier:
    def classify(
        self,
        *,
        category: CommandCategory,
        executable: str,
        arguments: tuple[str, ...],
        working_directory: str,
        expected_changes: tuple[str, ...],
        network: NetworkRequirement,
        runner_type: RunnerType = RunnerType.DOCKER,
    ) -> RiskLevel:
        text = " ".join((executable, *arguments, working_directory)).lower()
        if any(
            marker in text
            for marker in (
                "--privileged",
                "--network=host",
                "docker.sock",
                "system32",
                "diskpart",
                "mkfs",
                "regedit",
                "sudo ",
                " /etc/",
                "../",
            )
        ):
            return RiskLevel.CRITICAL
        if category in {CommandCategory.DEPENDENCY_INSTALL, CommandCategory.MIGRATION}:
            return RiskLevel.HIGH
        if network.required or len(expected_changes) > 20:
            return RiskLevel.HIGH
        if category in {
            CommandCategory.FORMAT,
            CommandCategory.CODE_GENERATION,
            CommandCategory.DEVELOPMENT_SERVICE,
        }:
            return RiskLevel.MEDIUM
        if any(argument in {"--fix", "--write"} for argument in arguments):
            return RiskLevel.MEDIUM
        if expected_changes:
            risk = RiskLevel.LOW if category is CommandCategory.BUILD else RiskLevel.MEDIUM
        else:
            risk = RiskLevel.LOW
        if runner_type is RunnerType.LOCAL and _ORDER[risk] < _ORDER[RiskLevel.MEDIUM]:
            return RiskLevel.MEDIUM
        return risk
