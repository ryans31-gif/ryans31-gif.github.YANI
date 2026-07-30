class MockSecretProvider:
    def __init__(self, values: dict[str, str] | None = None) -> None:
        self._values = values or {}

    def resolve(self, reference: str) -> str:
        return self._values[reference]

    def exists(self, reference: str) -> bool:
        return reference in self._values
