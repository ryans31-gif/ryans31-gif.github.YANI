"""Review policy seam; specialist reviews never grant execution permissions."""

from yani_backend.application.orchestration.review_manager import ReviewManager


class AgentReviewService(ReviewManager):
    pass
