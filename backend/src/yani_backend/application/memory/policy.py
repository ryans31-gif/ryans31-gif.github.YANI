"""User-controlled memory storage policy and candidate extraction."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from yani_backend.application.memory.exceptions import MemoryPolicyError, SecretContentRejectedError
from yani_backend.application.memory.schemas import (
    MemoryCandidate,
    MemoryScope,
    MemorySourceType,
    MemoryType,
)
from yani_backend.application.memory.secret_scanner import contains_secret, redact_secrets


@dataclass(frozen=True, slots=True)
class MemoryPolicyDecision:
    action: str
    content: str
    reason: str
    expires_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class MemoryPolicyOptions:
    memory_enabled: bool = True
    session_only: bool = False
    allow_project_memory: bool = True
    allow_cross_project_preferences: bool = False
    automatic_low_risk_memory: bool = False
    require_confirmation: bool = True
    retention_days: int | None = None
    allow_document_ingestion: bool = True


class MemoryPolicyEngine:
    def decide(
        self,
        *,
        content: str,
        scope: MemoryScope,
        source_type: MemorySourceType,
        explicit_remember: bool = False,
        policy: MemoryPolicyOptions | None = None,
    ) -> MemoryPolicyDecision:
        active_policy = policy or MemoryPolicyOptions()
        if contains_secret(content):
            if source_type in {MemorySourceType.USER_STATEMENT, MemorySourceType.IMPORTED_DOCUMENT}:
                raise SecretContentRejectedError("Potential secret content cannot be stored")
            return MemoryPolicyDecision(
                "redact", redact_secrets(content), "Sensitive values were redacted"
            )
        if not active_policy.memory_enabled:
            return MemoryPolicyDecision("session_only", content, "Memory is disabled by policy")
        if scope is MemoryScope.ORGANIZATION:
            raise MemoryPolicyError("Organization memory is reserved and disabled")
        if scope is MemoryScope.PROJECT and (
            active_policy.session_only or not active_policy.allow_project_memory
        ):
            return MemoryPolicyDecision(
                "session_only", content, "Project memory is disabled by policy"
            )
        if (
            scope is MemoryScope.USER_PREFERENCE
            and not active_policy.allow_cross_project_preferences
        ):
            return MemoryPolicyDecision(
                "session_only",
                content,
                "User-preference memory is disabled unless explicitly enabled",
            )
        if active_policy.require_confirmation and not explicit_remember:
            return MemoryPolicyDecision("confirm", content, "User confirmation is required")
        expires_at = None
        if active_policy.retention_days:
            expires_at = datetime.now(UTC) + timedelta(days=active_policy.retention_days)
        return MemoryPolicyDecision("store", content, "Policy permits storage", expires_at)


class MemoryCandidateExtractor:
    """Conservative extraction: only explicit decisions and low-risk facts."""

    def from_explicit_text(
        self, content: str, *, scope: MemoryScope = MemoryScope.PROJECT
    ) -> MemoryCandidate:
        if contains_secret(content):
            raise SecretContentRejectedError("Potential secret content cannot be suggested")
        return MemoryCandidate(
            proposed_type=MemoryType.SUMMARY,
            title="Remembered engineering note",
            content=content.strip(),
            source=MemorySourceType.USER_STATEMENT,
            scope=scope,
            confidence=0.9,
            importance=0.6,
            retention_recommendation="retain until changed or archived",
            reason="The user explicitly requested that this information be remembered.",
        )

    def low_risk_project_facts(
        self, files: dict[str, str], *, project_scope: MemoryScope = MemoryScope.PROJECT
    ) -> tuple[MemoryCandidate, ...]:
        candidates: list[MemoryCandidate] = []
        facts: list[tuple[MemoryType, str, str, str]] = []
        if "pyproject.toml" in files or "requirements.txt" in files:
            facts.append(
                (
                    MemoryType.TECHNOLOGY_CHOICE,
                    "Backend language",
                    "Python",
                    "A Python project manifest was detected.",
                )
            )
        if "package.json" in files:
            facts.append(
                (
                    MemoryType.TECHNOLOGY_CHOICE,
                    "JavaScript package manager",
                    "Node.js project",
                    "package.json is present.",
                )
            )
        for memory_type, title, content, reason in facts:
            candidates.append(
                MemoryCandidate(
                    memory_type,
                    title,
                    content,
                    MemorySourceType.PROJECT_FILE,
                    project_scope,
                    0.85,
                    0.35,
                    "verify on next index",
                    reason,
                    True,
                )
            )
        return tuple(candidates)
