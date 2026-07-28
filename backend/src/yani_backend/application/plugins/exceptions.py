"""Typed plugin failures exposed without leaking package internals."""

from yani_backend.application.errors import ApplicationError


class PluginError(ApplicationError):
    """Base plugin platform error."""


class PluginManifestError(PluginError):
    """Manifest failed schema or policy validation."""


class PluginPackageError(PluginError):
    """Package failed archive, size, or path validation."""


class PluginVerificationError(PluginError):
    """Checksum, signature, or provenance verification failed."""


class PluginCompatibilityError(PluginError):
    """Plugin cannot run in this Yani environment."""


class PluginPermissionError(PluginError):
    """Requested permission is invalid or was not approved."""


class PluginConflictError(PluginError):
    """Plugin conflicts with another package or capability."""


class PluginStateError(PluginError):
    """Requested lifecycle transition is not allowed."""
