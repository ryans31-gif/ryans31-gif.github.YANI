"""Typed failures for controlled execution workflows."""

from yani_backend.application.errors import ApplicationError


class ExecutionError(ApplicationError):
    code = "execution_error"


class ExecutionValidationError(ExecutionError):
    code = "execution_validation_failed"


class ExecutionDeniedError(ExecutionError):
    code = "execution_denied"


class ApprovalRequiredError(ExecutionError):
    code = "execution_approval_required"


class ExecutionNotFoundError(ExecutionError):
    code = "execution_not_found"


class ExecutionConflictError(ExecutionError):
    code = "execution_conflict"


class RunnerUnavailableError(ExecutionError):
    code = "execution_runner_unavailable"
