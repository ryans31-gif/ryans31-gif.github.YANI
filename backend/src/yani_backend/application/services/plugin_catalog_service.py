"""Private catalog operations with an injected signing key/KMS adapter."""

import base64
from typing import Any

from yani_backend.application.errors import FeatureUnavailableError
from yani_backend.application.plugins.catalog import CatalogSigner, PrivatePluginCatalog


class PluginCatalogService:
    def __init__(self, signer: CatalogSigner | None = None) -> None:
        self._catalog = PrivatePluginCatalog(signer) if signer is not None else None

    def _require_catalog(self) -> PrivatePluginCatalog:
        if self._catalog is None:
            raise FeatureUnavailableError("private plugin catalog signing is not configured")
        return self._catalog

    def publish(
        self, plugin_id: str, package_base64: str, manifest: dict[str, Any]
    ) -> dict[str, Any]:
        catalog = self._require_catalog()
        try:
            package = base64.b64decode(package_base64, validate=True)
        except Exception as exc:
            raise ValueError("package payload is not valid base64") from exc
        catalog.publish(
            plugin_id,
            package,
            version=str(manifest.get("version", "")),
            publisher=str(manifest.get("publisher", "")),
            release_notes=str(manifest.get("release_notes", "")),
            security_notice=manifest.get("security_notice"),
            manifest=manifest,
        )
        return catalog.metadata()

    def yank(self, plugin_id: str, reason: str) -> dict[str, Any]:
        catalog = self._require_catalog()
        catalog.yank(plugin_id, reason)
        return catalog.metadata()

    def metadata(self) -> dict[str, dict[str, Any]]:
        return self._require_catalog().metadata()
