"""Dependency and conflict planning without implicit installation."""

from dataclasses import dataclass

from yani_backend.application.plugins.exceptions import PluginConflictError
from yani_backend.application.plugins.schemas import PluginManifest


@dataclass(frozen=True, slots=True)
class DependencyPlan:
    to_install: tuple[str, ...]
    unresolved: tuple[str, ...]
    conflicts: tuple[str, ...]


def _version(value: str) -> tuple[int, int, int]:
    try:
        parts = value.split("-", 1)[0].split(".")
        return int(parts[0]), int(parts[1]), int(parts[2])
    except (IndexError, ValueError):
        return (-1, -1, -1)


def _satisfies(actual: str, constraint: str) -> bool:
    if constraint == "*":
        return True
    current = _version(actual)
    for item in constraint.split(","):
        token = item.strip()
        operator = "="
        for candidate in (">=", "<=", "^", "~", ">", "<"):
            if token.startswith(candidate):
                operator, token = candidate, token[len(candidate) :]
                break
        expected = _version(token)
        if operator == "^" and current[0] != expected[0]:
            return False
        if operator == "~" and current[:2] != expected[:2]:
            return False
        if operator == ">=" and current < expected:
            return False
        if operator == "<=" and current > expected:
            return False
        if operator == ">" and current <= expected:
            return False
        if operator == "<" and current >= expected:
            return False
        if operator == "=" and current != expected:
            return False
    return True


def resolve_dependencies(
    manifest: PluginManifest,
    installed: dict[str, str],
    available: dict[str, PluginManifest] | None = None,
) -> DependencyPlan:
    available = available or {}
    pending: list[str] = []
    unresolved: list[str] = []
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(plugin_id: str, required: bool, constraint: str = "*") -> None:
        if plugin_id in visiting:
            raise PluginConflictError("plugin dependency cycle detected")
        if plugin_id in visited:
            return
        if plugin_id in installed:
            if not _satisfies(installed[plugin_id], constraint) and required:
                unresolved.append(plugin_id)
            return
        dependency = available.get(plugin_id)
        if dependency is None:
            (unresolved if required else pending).append(plugin_id)
            return
        visiting.add(plugin_id)
        for child in dependency.dependencies:
            visit(child.plugin_id, child.required, child.version_constraint)
        visiting.remove(plugin_id)
        visited.add(plugin_id)
        pending.append(plugin_id)

    for dependency in manifest.dependencies:
        if dependency.plugin_id == manifest.plugin_id:
            raise PluginConflictError("plugin dependency cycle detected")
        visit(dependency.plugin_id, dependency.required, dependency.version_constraint)
    conflicts = tuple(item for item in manifest.conflicts if item in installed or item in visited)
    return DependencyPlan(
        tuple(dict.fromkeys(pending)), tuple(dict.fromkeys(unresolved)), conflicts
    )
