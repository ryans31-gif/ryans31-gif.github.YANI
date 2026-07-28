"""Manifest parsing and declaration-level safety checks."""

from pathlib import PurePosixPath
from typing import Any

from yani_backend.application.plugins.exceptions import PluginManifestError
from yani_backend.application.plugins.schemas import PluginManifest

KNOWN_PERMISSIONS = frozenset(
    {
        "workspace.read_selection",
        "workspace.read_approved_files",
        "workspace.propose_patch",
        "workspace.create_files",
        "workspace.modify_files",
        "workspace.rename_files",
        "workspace.delete_files",
        "execution.propose_test",
        "execution.propose_lint",
        "execution.propose_build",
        "execution.propose_dependency_change",
        "execution.request_sandbox",
        "memory.search_project",
        "memory.suggest",
        "knowledge.index_approved",
        "knowledge.read_citations",
        "network.none",
        "network.approved_hosts",
        "network.package_registry",
        "network.provider_endpoint",
        "network.documentation_hosts",
        "ui.web_panel",
        "ui.vscode_view",
        "ui.command",
        "ui.settings",
        "models.register_provider",
        "embeddings.register_provider",
        "vectorstores.register_provider",
    }
)
FORBIDDEN_PREFIXES = ("auth.", "secrets.", "execution.approve", "plugin.grant", "core.")
KNOWN_EVENTS = frozenset(
    {
        "project.opened",
        "project.updated",
        "conversation.started",
        "proposal.created",
        "execution.completed",
        "document.indexed",
        "memory.confirmed",
        "orchestration.started",
        "orchestration.completed",
    }
)


def _safe_relative(path: str) -> bool:
    value = PurePosixPath(path.replace("\\", "/"))
    return not value.is_absolute() and ".." not in value.parts and not path.startswith("~")


def parse_manifest(raw: dict[str, Any]) -> PluginManifest:
    try:
        manifest = PluginManifest.model_validate(raw)
    except Exception as exc:
        raise PluginManifestError(f"invalid plugin manifest: {type(exc).__name__}") from exc
    if not _safe_relative(manifest.entrypoint):
        raise PluginManifestError("entrypoint must be package-relative")
    if len(set(manifest.capabilities)) != len(manifest.capabilities):
        raise PluginManifestError("duplicate capability declarations are not allowed")
    permission_names = [permission.name for permission in manifest.permissions]
    if len(set(permission_names)) != len(permission_names):
        raise PluginManifestError("duplicate permission declarations are not allowed")
    forbidden = [
        permission.name
        for permission in manifest.permissions
        if permission.name not in KNOWN_PERMISSIONS
        or permission.name.startswith(FORBIDDEN_PREFIXES)
    ]
    if forbidden:
        raise PluginManifestError("plugin requests forbidden or unknown permissions")
    if any(event not in KNOWN_EVENTS for event in manifest.subscriptions):
        raise PluginManifestError("plugin subscribes to an unsupported event")
    if manifest.runtime.value in {"process", "container", "wasm"} and not manifest.entrypoint:
        raise PluginManifestError("executable runtimes require an entrypoint")
    return manifest
