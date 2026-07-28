"""Deterministic offline provider used in development and tests."""

import base64
import json
import re
from collections.abc import AsyncIterator
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from yani_backend.application.ai.providers import (
    AIProvider,
    AIResponse,
    AIStreamChunk,
    GenerationRequest,
    TokenUsage,
)
from yani_backend.domain.value_objects import MessageRole


class MockProvider(AIProvider):
    _PROPOSAL_REQUEST = re.compile(
        r'<yani_extension_proposal_request encoding="base64">([^<]+)'
        r"</yani_extension_proposal_request>"
    )

    @property
    def name(self) -> str:
        return "mock"

    @property
    def supports_streaming(self) -> bool:
        return True

    @staticmethod
    def _content(request: GenerationRequest) -> str:
        user_text = next(
            (
                message.content
                for message in reversed(request.messages)
                if message.role is MessageRole.USER
            ),
            "No user question was supplied.",
        )
        proposal = MockProvider._proposal_content(user_text)
        if proposal is not None:
            return proposal
        return (
            "Mock engineering response: I received your request: "
            f"{user_text}\n\nAssumption: mock mode is active, so no external model was called."
        )

    @staticmethod
    def _proposal_content(user_text: str) -> str | None:
        """Return a safe structured proposal for the extension's offline workflow."""
        match = MockProvider._PROPOSAL_REQUEST.search(user_text)
        if match is None:
            return None
        try:
            decoded = base64.b64decode(match.group(1), validate=True).decode("utf-8")
            request: dict[str, Any] = json.loads(decoded)
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return None
        path = request.get("path")
        task = request.get("task")
        selected = request.get("selected")
        range_value = request.get("range")
        language = request.get("language")
        if not isinstance(path, str) or not isinstance(task, str):
            return None
        if isinstance(selected, str) and selected and isinstance(range_value, dict):
            comment = MockProvider._comment_for_language(language, task)
            operation: dict[str, Any] = {
                "kind": "update",
                "path": path,
                "expectedContent": selected,
                "content": f"{selected}\n{comment}",
                "range": range_value,
                "reason": (
                    "Demonstrate the approval-gated selected-code patch workflow in mock mode."
                ),
            }
            files = [path]
        else:
            path = "yani-mock-proposal.md"
            operation = {
                "kind": "create",
                "path": path,
                "content": f"# Yani AI mock proposal\n\nRequested change: {task}\n",
                "reason": (
                    "Provide a deterministic offline proposal without changing existing code."
                ),
            }
            files = [path]
        proposal = {
            "proposal_id": str(uuid5(NAMESPACE_URL, f"yani:{path}:{task}")),
            "title": "Mock selected-code change",
            "summary": "A deterministic proposal generated without contacting a paid model.",
            "rationale": (
                "Mock mode exercises validation, diff preview, approval, apply, and revert safely."
            ),
            "assumptions": ["The user will inspect the native diff before approval."],
            "risks": ["The mock edit is illustrative and may need modification before real use."],
            "files": files,
            "operations": [operation],
            "expected_result": "The approved mock change is visible and can be reverted.",
            "testing_recommendations": ["Review the diff and run the relevant project checks."],
            "status": "proposed",
        }
        return json.dumps(proposal, separators=(",", ":"))

    @staticmethod
    def _comment_for_language(language: Any, task: str) -> str:
        summary = " ".join(task.split())[:120]
        if language in {"python", "ruby", "shellscript", "yaml"}:
            return f"# Yani mock proposal: {summary}"
        if language in {"html", "xml"}:
            return f"<!-- Yani mock proposal: {summary} -->"
        return f"// Yani mock proposal: {summary}"

    async def generate(self, request: GenerationRequest) -> AIResponse:
        content = self._content(request)
        return AIResponse(
            content=content,
            provider=self.name,
            model=request.model,
            usage=TokenUsage(
                input_tokens=sum(len(message.content.split()) for message in request.messages),
                output_tokens=len(content.split()),
            ),
            finish_reason="stop",
        )

    async def stream(self, request: GenerationRequest) -> AsyncIterator[AIStreamChunk]:
        response = await self.generate(request)
        words = response.content.split(" ")
        for index, word in enumerate(words):
            suffix = "" if index == len(words) - 1 else " "
            yield AIStreamChunk(
                content=f"{word}{suffix}",
                provider=response.provider,
                model=response.model,
            )
        yield AIStreamChunk(
            content="",
            provider=response.provider,
            model=response.model,
            usage=response.usage,
            finish_reason=response.finish_reason,
        )

    async def health_check(self) -> bool:
        return True

    async def list_models(self) -> tuple[str, ...]:
        return ("mock-engineer-v1",)
