"""In-process registry for core-owned plugin definitions."""

from dataclasses import dataclass

from yani_backend.application.plugins.schemas import PluginManifest


@dataclass(slots=True)
class PluginRegistry:
    """Keeps validated manifests separate from runtime and persistence concerns."""

    _manifests: dict[str, PluginManifest]

    def __init__(self) -> None:
        self._manifests = {}

    def register(self, manifest: PluginManifest) -> None:
        self._manifests[manifest.plugin_id] = manifest

    def get(self, plugin_id: str) -> PluginManifest | None:
        return self._manifests.get(plugin_id)

    def list(self) -> tuple[PluginManifest, ...]:
        return tuple(self._manifests.values())
