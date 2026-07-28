"""Cross-agent conflict detection without policy bypasses."""

import re
from collections.abc import Iterable
from uuid import uuid4

from yani_backend.application.agents.schemas import (
    AgentConflictRecord,
    AgentOutput,
    ConflictStatus,
    RiskLevel,
)


class OrchestrationConflictDetector:
    def detect_overlapping_files(
        self, outputs: Iterable[AgentOutput]
    ) -> tuple[AgentConflictRecord, ...]:
        owners: dict[str, AgentOutput] = {}
        conflicts: list[AgentConflictRecord] = []
        for output in outputs:
            for path in output.affected_files:
                previous = owners.get(path)
                if previous is not None and previous.task_id != output.task_id:
                    conflicts.append(
                        AgentConflictRecord(
                            uuid4(),
                            "Overlapping file ownership",
                            f"Tasks propose changes to {path}.",
                            (),
                            (previous.task_id, output.task_id),
                            RiskLevel.HIGH,
                            (path,),
                            (
                                "Queue one task behind the other",
                                "Split the change into non-overlapping files",
                            ),
                            "Queue the later edit until the first result is reviewed.",
                            True,
                            ConflictStatus.OPEN,
                        )
                    )
                owners[path] = output
        return tuple(conflicts)

    def detect_incompatible_recommendations(
        self, outputs: Iterable[AgentOutput]
    ) -> tuple[AgentConflictRecord, ...]:
        """Flag explicit ``use/choose/prefer`` disagreements for user review."""
        choices: dict[str, tuple[str, AgentOutput]] = {}
        conflicts: list[AgentConflictRecord] = []
        pattern = re.compile(r"\b(?:use|choose|prefer)\s+([a-z0-9+.#_-]+)", re.IGNORECASE)
        for output in outputs:
            for statement in (*output.recommendations, *output.findings):
                match = pattern.search(statement)
                if match is None:
                    continue
                choice = match.group(1).casefold()
                previous = choices.get("default")
                if previous is not None and previous[0] != choice:
                    conflicts.append(
                        AgentConflictRecord(
                            uuid4(),
                            "Incompatible specialist recommendations",
                            "Specialists made incompatible explicit technology recommendations.",
                            (),
                            (previous[1].task_id, output.task_id),
                            RiskLevel.HIGH,
                            (previous[0], choice),
                            (f"Use {previous[0]}", f"Use {choice}"),
                            "Ask the user to choose the project technology direction.",
                            True,
                            ConflictStatus.OPEN,
                        )
                    )
                choices["default"] = (choice, output)
        return tuple(conflicts)
