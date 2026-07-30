"""Docker/Kubernetes mounted-secret provider."""

from pathlib import Path


class MountedSecretProvider:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def resolve(self, name: str) -> str:
        if not name or Path(name).name != name:
            raise ValueError("secret names must be simple file names")
        path = (self.root / name).resolve()
        if self.root not in path.parents:
            raise ValueError("secret path escapes the mounted secret directory")
        try:
            return path.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            raise KeyError(name) from None

    def exists(self, name: str) -> bool:
        try:
            self.resolve(name)
        except KeyError:
            return False
        return True
