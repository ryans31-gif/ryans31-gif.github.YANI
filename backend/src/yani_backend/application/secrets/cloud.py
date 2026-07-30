"""Cloud secret-manager interface; cloud SDKs stay outside the core package."""

from collections.abc import Callable


class CloudSecretProvider:
    def __init__(self, resolver: Callable[[str], str]) -> None:
        self._resolver = resolver

    def resolve(self, name: str) -> str:
        return self._resolver(name)

    def exists(self, name: str) -> bool:
        try:
            self.resolve(name)
        except KeyError:
            return False
        return True
