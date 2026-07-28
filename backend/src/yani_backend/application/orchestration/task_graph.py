"""Directed acyclic task graph validation and scheduling."""

from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import replace
from uuid import UUID

from yani_backend.application.agents.exceptions import InvalidTaskGraphError
from yani_backend.application.agents.schemas import TaskSpec, TaskStatus


class TaskGraph:
    def __init__(self, tasks: Iterable[TaskSpec]) -> None:
        self.tasks = {task.task_id: task for task in tasks}
        self.validate()

    def validate(self) -> None:
        if len(self.tasks) == 0:
            raise InvalidTaskGraphError("task graph must contain at least one task")
        for task in self.tasks.values():
            if not task.title.strip() or not task.expected_output.strip():
                raise InvalidTaskGraphError(f"task {task.task_id} lacks title or expected output")
            missing = set(task.dependencies).difference(self.tasks)
            if missing:
                raise InvalidTaskGraphError(f"task {task.task_id} has missing dependencies")
        self._topological_order()

    def _topological_order(self) -> tuple[UUID, ...]:
        indegree = {task_id: 0 for task_id in self.tasks}
        edges: dict[UUID, list[UUID]] = defaultdict(list)
        for task in self.tasks.values():
            for dependency in task.dependencies:
                edges[dependency].append(task.task_id)
                indegree[task.task_id] += 1
        queue = deque(task_id for task_id, count in indegree.items() if count == 0)
        ordered: list[UUID] = []
        while queue:
            current = queue.popleft()
            ordered.append(current)
            for dependent in edges[current]:
                indegree[dependent] -= 1
                if indegree[dependent] == 0:
                    queue.append(dependent)
        if len(ordered) != len(self.tasks):
            raise InvalidTaskGraphError("task graph contains a dependency cycle")
        return tuple(ordered)

    def ready(self) -> tuple[TaskSpec, ...]:
        ready: list[TaskSpec] = []
        for task in self.tasks.values():
            if task.status not in {TaskStatus.PLANNED, TaskStatus.READY, TaskStatus.BLOCKED}:
                continue
            dependencies = (self.tasks[item] for item in task.dependencies)
            if all(item.status is TaskStatus.COMPLETED for item in dependencies):
                ready.append(replace(task, status=TaskStatus.READY))
        return tuple(sorted(ready, key=lambda item: (item.priority, str(item.task_id))))

    def mark(self, task_id: UUID, status: TaskStatus) -> TaskSpec:
        current = self.tasks[task_id]
        updated = replace(current, status=status)
        self.tasks[task_id] = updated
        return updated

    def blocked(self) -> tuple[TaskSpec, ...]:
        return tuple(
            task
            for task in self.tasks.values()
            if task.status is TaskStatus.BLOCKED
            or any(self.tasks[dep].status is TaskStatus.FAILED for dep in task.dependencies)
        )

    def critical_path_length(self) -> int:
        cache: dict[UUID, int] = {}

        def length(task_id: UUID) -> int:
            if task_id in cache:
                return cache[task_id]
            task = self.tasks[task_id]
            cache[task_id] = 1 + max((length(dep) for dep in task.dependencies), default=0)
            return cache[task_id]

        return max(length(task_id) for task_id in self.tasks)
