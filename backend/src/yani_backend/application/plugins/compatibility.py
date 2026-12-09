"""Environment compatibility checks kept independent of installation."""

from dataclasses import dataclass

from yani_backend.application.plugins.schemas import CompatibilityResult, PluginManifest


@dataclass(frozen=True, slots=True)
class PluginEnvironment:
    yani_version: str = "1.0.0"
    backend_api_version: str = "1"
    react_api_version: str = "1"
    vscode_api_version: str = "1"
    python_version: str = "3.12"
    node_version: str = "24"
    operating_system: str = "windows"
    architecture: str = "x64"


def _major(version: str) -> int:
    try:
        return int(version.split(".", 1)[0])
    except ValueError:
        return -1


def _version(version: str) -> tuple[int, int, int]:
    parts = version.split("-", 1)[0].split(".")
    try:
        return tuple(int(parts[index]) for index in range(3))  # type: ignore[return-value]
    except (IndexError, ValueError):
        return (-1, -1, -1)


def check_compatibility(
    manifest: PluginManifest, environment: PluginEnvironment | None = None
) -> CompatibilityResult:
    env = environment or PluginEnvironment()
    reasons: list[str] = []
    if _major(manifest.minimum_yani_version) > _major(env.yani_version):
        reasons.append("minimum Yani version is newer than this server")
    if manifest.maximum_yani_version and _major(manifest.maximum_yani_version) < _major(
        env.yani_version
    ):
        reasons.append("maximum Yani version excludes this server")
    requirements = manifest.compatibility
    if (
        requirements.get("backend_api_version")
        and requirements["backend_api_version"] != env.backend_api_version
    ):
        reasons.append("backend plugin API version is not supported")
    if (
        requirements.get("react_api_version")
        and requirements["react_api_version"] != env.react_api_version
    ):
        reasons.append("React plugin API version is not supported")
    if (
        requirements.get("vscode_api_version")
        and requirements["vscode_api_version"] != env.vscode_api_version
    ):
        reasons.append("VS Code plugin API version is not supported")
    for key, actual in (
        ("python_version", env.python_version),
        ("node_version", env.node_version),
    ):
        minimum = requirements.get(key)
        if minimum and _version(actual) < _version(str(minimum)):
            reasons.append(f"{key} requirement is not met")
    required_os = requirements.get(
        "operating_systems", manifest.contributions.get("operating_systems", [])
    )
    if required_os and env.operating_system not in required_os:
        reasons.append("operating system is not supported")
    required_arch = requirements.get(
        "architectures", manifest.contributions.get("architectures", [])
    )
    if required_arch and env.architecture not in required_arch:
        reasons.append("CPU architecture is not supported")
    required_capabilities = set(requirements.get("capabilities", []))
    available_capabilities = set(requirements.get("available_capabilities", []))
    missing = sorted(required_capabilities - available_capabilities)
    if missing:
        reasons.append(f"required capabilities are unavailable: {', '.join(missing)}")
    return CompatibilityResult(compatible=not reasons, reasons=reasons)
