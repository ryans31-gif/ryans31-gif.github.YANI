from typing import Protocol


class SecretProvider(Protocol):
    def resolve(self, reference: str) -> str: ...

    def exists(self, reference: str) -> bool: ...
