"""Replaceable deterministic intent classification."""

from enum import StrEnum
from typing import Protocol


class Intent(StrEnum):
    EXPLANATION = "explanation"
    DEBUGGING = "debugging"
    CODE_GENERATION = "code_generation"
    PROJECT_PLANNING = "project_planning"
    ARCHITECTURE = "architecture"
    NETWORKING = "networking"
    DATABASE = "database"
    MACHINE_LEARNING = "machine_learning"
    TESTING = "testing"
    DOCUMENTATION = "documentation"
    GENERAL_COMPUTING = "general_computing"


class IntentClassifierPort(Protocol):
    def classify(self, text: str) -> Intent: ...


class IntentClassifier:
    """Classify common engineering requests using ordered keyword rules."""

    _RULES: tuple[tuple[Intent, tuple[str, ...]], ...] = (
        (Intent.DEBUGGING, ("debug", "bug", "exception", "traceback", "not working", "fix")),
        (Intent.TESTING, ("test", "pytest", "coverage", "mock", "assertion")),
        (Intent.DATABASE, ("database", "postgres", "sql", "query", "migration", "index")),
        (Intent.NETWORKING, ("network", "tcp", "udp", "dns", "http", "subnet", "router")),
        (
            Intent.MACHINE_LEARNING,
            ("machine learning", "neural", "model training", "embedding", "llm"),
        ),
        (
            Intent.ARCHITECTURE,
            ("architecture", "design pattern", "microservice", "clean architecture"),
        ),
        (Intent.PROJECT_PLANNING, ("plan", "milestone", "roadmap", "estimate", "requirements")),
        (Intent.DOCUMENTATION, ("documentation", "readme", "docstring", "adr", "document")),
        (
            Intent.CODE_GENERATION,
            ("write code", "implement", "create a function", "generate code", "scaffold"),
        ),
        (Intent.EXPLANATION, ("explain", "why", "what is", "how does", "teach")),
    )

    def classify(self, text: str) -> Intent:
        normalized = " ".join(text.lower().split())
        for intent, keywords in self._RULES:
            if any(keyword in normalized for keyword in keywords):
                return intent
        return Intent.GENERAL_COMPUTING
