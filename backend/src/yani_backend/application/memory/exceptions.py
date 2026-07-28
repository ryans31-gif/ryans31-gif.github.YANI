"""Typed memory and knowledge failures."""

from yani_backend.application.errors import ApplicationError


class MemoryError(ApplicationError):
    code = "memory_error"


class MemoryPolicyError(MemoryError):
    code = "memory_policy_denied"


class SecretContentRejectedError(MemoryError):
    code = "secret_content_rejected"


class MemoryNotFoundError(MemoryError):
    code = "memory_not_found"


class KnowledgeDocumentNotFoundError(MemoryError):
    code = "knowledge_document_not_found"


class UnauthorizedMemoryAccessError(MemoryError):
    code = "unauthorized_memory_access"


class UnsupportedDocumentError(MemoryError):
    code = "unsupported_document"


class VectorDimensionMismatchError(MemoryError):
    code = "vector_dimension_mismatch"


class VectorStoreUnavailableError(MemoryError):
    code = "vector_store_unavailable"
