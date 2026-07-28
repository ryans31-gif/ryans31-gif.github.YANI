"""Typed AI and conversation failures."""

from yani_backend.application.errors import ApplicationError


class AIError(ApplicationError):
    """Base class for expected AI subsystem failures."""

    code = "ai_error"


class MissingProviderConfigurationError(AIError):
    code = "missing_provider_configuration"

    def __init__(self, detail: str = "The configured AI provider is incomplete") -> None:
        super().__init__(detail)


class ProviderAuthenticationError(AIError):
    code = "provider_authentication_failed"

    def __init__(self) -> None:
        super().__init__("The AI provider rejected its configured credentials")


class ProviderTimeoutError(AIError):
    code = "provider_timeout"

    def __init__(self) -> None:
        super().__init__("The AI provider did not respond before the timeout")


class ProviderRequestError(AIError):
    code = "provider_request_failed"

    def __init__(self, detail: str = "The AI provider request failed") -> None:
        super().__init__(detail)


class InvalidModelResponseError(AIError):
    code = "invalid_model_response"

    def __init__(self) -> None:
        super().__init__("The AI provider returned an invalid response")


class ContextLengthExceededError(AIError):
    code = "context_length_exceeded"

    def __init__(self, limit: int) -> None:
        self.limit = limit
        super().__init__(f"The constructed model context exceeds the {limit}-character limit")


class StreamingFailureError(AIError):
    code = "streaming_failed"

    def __init__(self) -> None:
        super().__init__("The AI response stream failed")


class ConversationNotFoundError(ApplicationError):
    code = "conversation_not_found"

    def __init__(self) -> None:
        super().__init__("Conversation not found")


class UnauthorizedConversationAccessError(ApplicationError):
    code = "conversation_access_denied"

    def __init__(self) -> None:
        super().__init__("The authenticated user cannot access this conversation")
