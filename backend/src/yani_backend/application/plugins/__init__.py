"""Secure, core-controlled plugin platform primitives.

The manager is imported lazily so low-level runtimes and event transports can
be used without creating an application-service/repository import cycle.
"""

from typing import TYPE_CHECKING, Any

from yani_backend.application.plugins.manifest import parse_manifest
from yani_backend.application.plugins.schemas import PluginManifest

if TYPE_CHECKING:
    from yani_backend.application.plugins.manager import PluginManager

__all__ = ["PluginManager", "PluginManifest", "parse_manifest"]


def __getattr__(name: str) -> Any:
    if name == "PluginManager":
        from yani_backend.application.plugins.manager import PluginManager

        return PluginManager
    raise AttributeError(name)
