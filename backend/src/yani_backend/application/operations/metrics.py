"""Small Prometheus-compatible metrics registry for the operations surface."""

from collections import Counter
from threading import Lock


class MetricsRegistry:
    def __init__(self) -> None:
        self._counts: Counter[str] = Counter()
        self._lock = Lock()

    def increment(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self._counts[name] += amount

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return dict(self._counts)

    def prometheus(self) -> str:
        values = self.snapshot()
        return "".join(f"yani_{name} {value}\n" for name, value in sorted(values.items()))
