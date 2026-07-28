"""Named role modules remain thin; capability data lives in the registry."""

from yani_backend.application.agents.definitions import builtin_agent_definitions

__all__ = ["builtin_agent_definitions"]
