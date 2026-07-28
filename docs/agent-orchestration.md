# Specialist-agent orchestration

Milestone 8 adds a bounded orchestration layer above the existing model gateway,
memory, proposal, and controlled-execution services. Agent roles are stable
capability-bearing definitions; model providers are configuration and can be
changed without changing orchestration code.

## Lifecycle and boundaries

An authenticated request creates a project-scoped run. In mock mode the local
decomposer supplies a deterministic plan; when a configured provider is
enabled, the same gateway supplies a strict JSON plan that is validated into a
directed acyclic graph. The capability matcher assigns enabled agents and the
scheduler executes ready tasks with a bounded concurrency limit. The plan
remains `waiting_for_approval` until the user approves it (advisory runs may
remain planned). Pause, resume, cancellation, retry, and reassignment are
explicit API operations.

Specialists return a typed output contract. Invalid output is rejected rather
than treated as prose. Reviews and conflicts are represented as structured
records; unresolved conflicts put a run into `waiting_for_user`. Specialists
cannot approve file changes or execution plans. Any patch or command must still
pass the existing proposal and execution permission workflows.

## API and events

The authenticated routes are under `/api/v1/orchestrations`, `/api/v1/agents`,
`/api/v1/agent-tasks`, and `/api/v1/conflicts`. The event stream is ordered and
bounded, with events such as `plan_ready`, `task_started`, `task_completed`,
`conflict_detected`, and `orchestration_completed`.

The React Agent Workspace and VS Code Agent Team views show the plan, tasks,
events, conflicts, and unified result. They call the backend service; they do
not spawn agent or shell processes.

## Modes and limitations

`advisory`, `proposal`, `approved_build`, `review`, and `learning` are explicit
modes. Deterministic mock specialists are the safe default for offline
development and tests; a configured OpenAI-compatible gateway can provide
task decomposition, specialist results, and reviews without changing role or
policy code. Structured task, result, review, ownership, and event records are
persisted with project/user authorization. Events can be replayed after a
service restart. The system produces reviewable unified results and never
automatically applies patches or runs commands: those remain explicit actions
through the existing proposal and controlled-execution services.

Run `pytest tests/test_agent_orchestration_core.py
tests/test_orchestration_service.py` for focused coverage, or the complete
backend/frontend/extension checks documented in the root README.
