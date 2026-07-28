"""Dependency-free ``yani-plugin`` developer commands."""

import argparse
import json
import sys
import zipfile
from pathlib import Path

from yani_plugin_sdk.manifest import load_manifest, validate_manifest


def _init(path: Path) -> int:
    path.mkdir(parents=True, exist_ok=True)
    manifest = {"manifest_version": "1.0", "plugin_id": "com.example.yani-plugin", "name": "Yani Plugin", "version": "0.1.0", "description": "A declarative Yani plugin", "publisher": "local", "license": "UNLICENSED", "entrypoint": "plugin.json", "runtime": "declarative", "categories": ["language_pack"], "capabilities": [], "permissions": []}
    (path / "plugin.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"created {path / 'plugin.json'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="yani-plugin")
    parser.add_argument("command", choices=("init", "validate", "test", "package", "inspect"))
    parser.add_argument("path", nargs="?", default=".")
    args = parser.parse_args(argv)
    path = Path(args.path).resolve()
    if args.command == "init":
        return _init(path)
    manifest_path = path if path.name == "plugin.json" else path / "plugin.json"
    if not manifest_path.exists():
        print("plugin.json was not found", file=sys.stderr)
        return 2
    value = load_manifest(manifest_path)
    errors = validate_manifest(value)
    if args.command == "validate":
        print("valid" if not errors else "\n".join(errors))
        return 0 if not errors else 2
    if args.command == "inspect":
        print(json.dumps({"manifest": value, "validation_errors": errors}, indent=2))
        return 0 if not errors else 2
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 2
    if args.command == "test":
        print("declarative SDK checks passed")
        return 0
    if args.command == "package":
        output = path.with_suffix(".yani-plugin.zip")
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for item in path.rglob("*"):
                if item.is_file() and ".yani-plugin" not in item.name:
                    archive.write(item, item.relative_to(path).as_posix())
        print(output)
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
