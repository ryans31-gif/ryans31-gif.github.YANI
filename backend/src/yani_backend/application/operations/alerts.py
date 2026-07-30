"""Declarative alert rules; delivery is supplied by the deployment environment."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AlertRule:
    name: str
    severity: str
    condition: str
    route: str


DEFAULT_ALERT_RULES: tuple[AlertRule, ...] = (
    AlertRule("service_unavailable", "critical", "health.status != ok", "on-call"),
    AlertRule("queue_backlog", "warning", "queue.depth > configured_limit", "on-call"),
    AlertRule("backup_failed", "critical", "backup.status == failed", "on-call"),
    AlertRule("certificate_expiring", "warning", "certificate.days_remaining < 30", "security"),
    AlertRule("deployment_failed", "critical", "deployment.status == failed", "on-call"),
)
