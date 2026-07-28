"""Review requirements for specialist outputs."""

from yani_backend.application.agents.schemas import (
    AgentCapability,
    AgentDefinitionRecord,
    AgentReviewRecord,
    ReviewOutcome,
)


class ReviewManager:
    def required_reviewers(
        self, requirements: tuple[AgentCapability, ...], agents: tuple[AgentDefinitionRecord, ...]
    ) -> tuple[AgentDefinitionRecord, ...]:
        return tuple(
            agent
            for agent in agents
            if agent.enabled and any(item in agent.capabilities for item in requirements)
        )

    def accepted(self, reviews: tuple[AgentReviewRecord, ...], requirements: int) -> bool:
        if len(reviews) < requirements:
            return False
        return all(
            item.outcome in {ReviewOutcome.APPROVED, ReviewOutcome.APPROVED_WITH_NOTES}
            for item in reviews
        )
