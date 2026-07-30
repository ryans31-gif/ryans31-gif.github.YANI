"""Safe health aggregation for the Operations Center."""

from collections.abc import Awaitable, Callable


async def aggregate_health(
    checks: dict[str, Callable[[], Awaitable[bool]]],
) -> dict[str, object]:
    components: dict[str, str] = {}
    for name, check in checks.items():
        try:
            components[name] = "healthy" if await check() else "unavailable"
        except Exception:
            components[name] = "unavailable"
    return {
        "status": "ok" if all(item == "healthy" for item in components.values()) else "degraded",
        "components": components,
    }
