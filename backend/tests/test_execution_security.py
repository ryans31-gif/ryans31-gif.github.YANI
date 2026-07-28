"""Security-policy tests for the controlled execution boundary."""

from pathlib import Path
from uuid import uuid4

import pytest

from yani_backend.application.execution import (
    ApprovalStatus,
    CommandCategory,
    ExecutionCommandSpec,
    ExecutionStatus,
    NetworkRequirement,
    ResourceLimits,
    RiskClassifier,
    RiskLevel,
    RunnerType,
)
from yani_backend.application.execution.exceptions import ExecutionValidationError
from yani_backend.application.execution.runners import DockerRunner, RunnerRequest
from yani_backend.application.execution.security import (
    ArgumentInspector,
    EnvironmentFilter,
    ExecutablePolicy,
    PathGuard,
    SecretFilter,
)


def command(
    *,
    executable: str = "pytest",
    arguments: tuple[str, ...] = (),
    network: NetworkRequirement | None = None,
    expected_changes: tuple[str, ...] = (),
    approval: ApprovalStatus = ApprovalStatus.APPROVED,
) -> ExecutionCommandSpec:
    return ExecutionCommandSpec(
        id=uuid4(),
        executable=executable,
        arguments=arguments,
        working_directory=".",
        environment_variable_names=(),
        expected_output="test results",
        expected_changes=expected_changes,
        timeout_seconds=60,
        network=network or NetworkRequirement(),
        risk_level=RiskLevel.LOW,
        category=CommandCategory.TEST,
        execution_order=0,
        stop_plan_on_failure=True,
        approval_status=approval,
        execution_status=ExecutionStatus.APPROVED,
    )


@pytest.mark.parametrize(
    "value",
    ("../outside", "src/../../outside", "C:/Windows", "/etc", "file:///tmp/x"),
)
def test_path_guard_rejects_workspace_escape(tmp_path: Path, value: str) -> None:
    with pytest.raises(ExecutionValidationError):
        PathGuard(tmp_path).validate_relative(value)


@pytest.mark.parametrize("executable", ("powershell", "bash", "sudo", "curl", "unknown"))
def test_executable_policy_rejects_unauthorized_tools(executable: str) -> None:
    with pytest.raises(ExecutionValidationError):
        ExecutablePolicy().validate(executable)


@pytest.mark.parametrize(
    ("executable", "arguments"),
    (
        ("npm", ("test && whoami",)),
        ("python", ("-c", "print(1)")),
        ("git", ("clean", "-fd")),
        ("docker", ("run", "--privileged", "image")),
        ("npm", ("install", "--global", "thing")),
        ("pytest", ("../../private",)),
    ),
)
def test_argument_inspector_rejects_hidden_or_destructive_behavior(
    executable: str, arguments: tuple[str, ...]
) -> None:
    with pytest.raises(ExecutionValidationError):
        ArgumentInspector().validate(executable, arguments)


def test_environment_filter_rejects_secret_names(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "safe")
    assert EnvironmentFilter().filtered(("PATH",)) == {"PATH": "safe"}
    with pytest.raises(ExecutionValidationError):
        EnvironmentFilter().validate_names(("API_TOKEN",))


def test_secret_filter_redacts_output_values() -> None:
    content = "Authorization: Bearer abc.def.ghi\npassword=hunter2\napi_key=sk-secret"
    redacted = SecretFilter().redact(content)
    assert "abc.def.ghi" not in redacted
    assert "hunter2" not in redacted
    assert "sk-secret" not in redacted
    assert "[REDACTED]" in redacted


def test_risk_classifier_considers_changes_network_and_runner() -> None:
    classifier = RiskClassifier()
    assert (
        classifier.classify(
            category=CommandCategory.TEST,
            executable="pytest",
            arguments=(),
            working_directory=".",
            expected_changes=(),
            network=NetworkRequirement(),
            runner_type=RunnerType.DOCKER,
        )
        is RiskLevel.LOW
    )
    assert (
        classifier.classify(
            category=CommandCategory.DEPENDENCY_INSTALL,
            executable="npm",
            arguments=("ci",),
            working_directory="frontend",
            expected_changes=("frontend/node_modules",),
            network=NetworkRequirement(
                required=True,
                reason="install locked dependencies",
                allowed_hosts=("registry.npmjs.org",),
            ),
            runner_type=RunnerType.DOCKER,
        )
        is RiskLevel.HIGH
    )


def test_docker_arguments_enforce_non_root_limits_and_no_network(tmp_path: Path) -> None:
    runner = DockerRunner(image="approved:local", approved_images=("approved:local",))
    request = RunnerRequest(
        job_id=uuid4(),
        command=command(),
        workspace_root=tmp_path,
        resource_limits=ResourceLimits(
            cpu_count=0.5, memory_mb=256, process_count=32, output_bytes=4096
        ),
        environment={"CI": "true"},
        modifications_approved=False,
    )
    arguments = runner.build_arguments(
        request,
        container_name="yani-test",
        environment={"CI": "true"},
    )
    joined = " ".join(arguments)
    assert "--network none" in joined
    assert "--user 65532:65532" in joined
    assert "--cpus 0.5" in joined
    assert "--memory 256m" in joined
    assert "--pids-limit 32" in joined
    assert "--cap-drop ALL" in joined
    assert "no-new-privileges:true" in joined
    assert "readonly" in joined
    assert "--privileged" not in joined
    assert "docker.sock" not in joined


def test_docker_network_requires_structured_request_and_approval(tmp_path: Path) -> None:
    runner = DockerRunner(image="approved:local", approved_images=("approved:local",))
    request = RunnerRequest(
        job_id=uuid4(),
        command=command(
            network=NetworkRequirement(
                required=True,
                reason="fetch packages",
                allowed_hosts=("registry.npmjs.org",),
            )
        ),
        workspace_root=tmp_path,
        resource_limits=ResourceLimits(),
        environment={},
        modifications_approved=False,
    )
    assert "bridge" in runner.build_arguments(
         request,
         container_name="yani-test",
         environment={},
     )
