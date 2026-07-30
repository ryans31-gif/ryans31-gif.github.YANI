"""Compose deployer boundary; command execution remains approval-controlled."""

from yani_backend.application.operations.deployment.mock_deployer import MockDeployer


class ComposeDeployer(MockDeployer):
    """Use the controlled execution engine to implement a real deployment."""
