"""Typed failures for operations workflows."""

from yani_backend.application.errors import ApplicationError


class OperationsError(ApplicationError):
    code = "operations_error"


class DeploymentApprovalRequiredError(OperationsError):
    code = "deployment_approval_required"


class DeploymentNotFoundError(OperationsError):
    code = "deployment_not_found"


class ProductionAccessDeniedError(OperationsError):
    code = "production_access_denied"


class DeploymentHealthError(OperationsError):
    code = "deployment_health_failed"


class BackupVerificationError(OperationsError):
    code = "backup_verification_failed"
