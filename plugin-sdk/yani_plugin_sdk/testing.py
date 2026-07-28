"""Small helpers for deterministic plugin package tests."""

from pathlib import Path

from yani_plugin_sdk.manifest import load_manifest, validate_manifest


def assert_valid_plugin(path: str | Path) -> None:
    manifest = load_manifest(Path(path) / "plugin.json")
    errors = validate_manifest(manifest)
    if errors:
        raise AssertionError("; ".join(errors))

