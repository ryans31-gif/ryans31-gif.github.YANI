"""Small dependency-free SDK for Yani declarative plugins."""

from yani_plugin_sdk.manifest import validate_manifest
from yani_plugin_sdk.types import Capability

__all__ = ["Capability", "validate_manifest"]
