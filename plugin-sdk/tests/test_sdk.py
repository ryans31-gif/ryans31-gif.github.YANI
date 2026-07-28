from pathlib import Path

from yani_plugin_sdk.manifest import validate_manifest
from yani_plugin_sdk.runtime import MockRuntime
from yani_plugin_sdk.testing import assert_valid_plugin


def test_manifest_validation() -> None:
    assert validate_manifest({"plugin_id": "bad id", "version": "nope"})
    assert not validate_manifest({"manifest_version": "1.0", "plugin_id": "com.example.pack", "name": "Pack", "version": "1.0.0", "description": "d", "publisher": "p", "license": "MIT", "entrypoint": "plugin.json", "runtime": "declarative"})


def test_mock_runtime_and_example_plugin() -> None:
    example = Path(__file__).parents[1] / "examples" / "declarative-language-pack"
    assert_valid_plugin(str(example))
    runtime = MockRuntime()
    assert runtime.activate({"prompts": {}})["healthy"]
    runtime.shutdown()
    assert not runtime.active
