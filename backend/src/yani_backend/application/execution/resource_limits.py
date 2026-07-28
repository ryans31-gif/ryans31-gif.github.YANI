"""Validated resource-limit policy."""

from yani_backend.application.execution.exceptions import ExecutionValidationError
from yani_backend.application.execution.schemas import ResourceLimits


def validate_resource_limits(limits: ResourceLimits) -> ResourceLimits:
    if not 0.1 <= limits.cpu_count <= 4:
        raise ExecutionValidationError("CPU limit must be between 0.1 and 4 cores")
    if not 64 <= limits.memory_mb <= 4096:
        raise ExecutionValidationError("Memory limit must be between 64 and 4096 MB")
    if not 16 <= limits.process_count <= 512:
        raise ExecutionValidationError("Process limit must be between 16 and 512")
    if not 1024 <= limits.output_bytes <= 10_000_000:
        raise ExecutionValidationError("Output limit must be between 1 KB and 10 MB")
    return limits
