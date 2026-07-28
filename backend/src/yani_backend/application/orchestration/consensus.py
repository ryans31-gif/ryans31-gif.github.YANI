"""Advisory consensus; mandatory policies always win."""

from collections.abc import Iterable

from yani_backend.application.agents.schemas import ReviewOutcome


def consensus(outcomes: Iterable[ReviewOutcome], *, policy_blocked: bool = False) -> str:
    if policy_blocked:
        return "policy_blocked"
    values = tuple(outcomes)
    if not values:
        return "unresolved"
    if all(item is ReviewOutcome.APPROVED for item in values):
        return "unanimous"
    approvals = sum(
        item in {ReviewOutcome.APPROVED, ReviewOutcome.APPROVED_WITH_NOTES} for item in values
    )
    if approvals * 2 > len(values):
        return "majority" if approvals * 2 < len(values) * 3 else "strong_majority"
    return "user_decision_required"
