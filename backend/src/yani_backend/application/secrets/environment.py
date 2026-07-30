import os


class EnvironmentSecretProvider:
    def resolve(self, reference: str) -> str:
        value = os.environ.get(reference)
        if value is None:
            raise KeyError(reference)
        return value

    def exists(self, reference: str) -> bool:
        return reference in os.environ
