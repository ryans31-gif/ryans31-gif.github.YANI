"""Deployment smoke-test contract."""

from collections.abc import Awaitable, Callable


async def run_smoke_tests(checks: tuple[Callable[[], Awaitable[bool]], ...]) -> bool:
    results: list[bool] = []
    for check in checks:
        results.append(await check())
    return all(results)
