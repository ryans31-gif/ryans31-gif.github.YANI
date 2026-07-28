"""SDK-side manifest validation matching the backend's safe subset."""

import json
import re
from pathlib import Path
from typing import Any

PLUGIN_ID = re.compile(r"^[a-z0-9]+(?:[.-][a-z0-9]+)+$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")


def validate_manifest(value: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required = ("manifest_version", "plugin_id", "name", "version", "description", "publisher", "license", "entrypoint", "runtime")
    errors.extend(f"missing required field: {key}" for key in required if not value.get(key))
    if value.get("plugin_id") and not PLUGIN_ID.fullmatch(str(value["plugin_id"])):
        errors.append("plugin_id must be namespaced")
    if value.get("version") and not SEMVER.fullmatch(str(value["version"])):
        errors.append("version must be semantic")
    entrypoint = str(value.get("entrypoint", ""))
    if entrypoint.startswith(("/", "\\")) or ".." in entrypoint.replace("\\", "/").split("/"):
        errors.append("entrypoint must stay inside the package")
    if value.get("runtime") not in {"declarative", "process", "container", "wasm"}:
        errors.append("unsupported runtime")
    return errors


def load_manifest(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))
