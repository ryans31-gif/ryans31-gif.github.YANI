"""Bounded health-failure policy independent from plugin runtime code."""


class PluginHealthMonitor:
    def __init__(self, *, failure_threshold: int = 3) -> None:
        self.failure_threshold = max(1, failure_threshold)

    def should_quarantine(self, failures: int, *, policy_violations: int = 0) -> bool:
        return failures >= self.failure_threshold or policy_violations >= self.failure_threshold
