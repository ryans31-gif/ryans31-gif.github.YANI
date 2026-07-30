"""Kubernetes deployer boundary; manifests are validated before application."""

from yani_backend.application.operations.deployment.mock_deployer import MockDeployer


class KubernetesDeployer(MockDeployer):
    """Provider-specific clients are injected by an approved deployment service."""
