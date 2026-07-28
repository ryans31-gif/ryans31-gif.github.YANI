"""Core-owned permission review; plugins cannot self-grant."""

from datetime import UTC, datetime, timedelta

from yani_backend.application.plugins.exceptions import PluginPermissionError
from yani_backend.application.plugins.manifest import FORBIDDEN_PREFIXES, KNOWN_PERMISSIONS
from yani_backend.application.plugins.schemas import (
    PermissionDecision,
    PermissionReview,
    PluginManifest,
)


def review_permissions(
    manifest: PluginManifest, decisions: dict[str, PermissionDecision] | None = None
) -> PermissionReview:
    decisions = decisions or {}
    forbidden: list[str] = []
    normalized: dict[str, PermissionDecision] = {}
    for permission in manifest.permissions:
        if permission.name not in KNOWN_PERMISSIONS or permission.name.startswith(
            FORBIDDEN_PREFIXES
        ):
            forbidden.append(permission.name)
            continue
        decision = decisions.get(permission.name, PermissionDecision.ASK)
        if permission.required and decision is PermissionDecision.DENY:
            raise PluginPermissionError("required plugin permission was denied")
        normalized[permission.name] = decision
    return PermissionReview(
        requested=list(manifest.permissions), forbidden=forbidden, decisions=normalized
    )


def expiration(permission_expiration_seconds: int | None) -> datetime | None:
    if permission_expiration_seconds is None:
        return None
    return datetime.now(UTC) + timedelta(seconds=permission_expiration_seconds)
