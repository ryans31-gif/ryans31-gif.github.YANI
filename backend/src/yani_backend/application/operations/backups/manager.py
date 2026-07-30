"""Backup manager boundary."""

from pathlib import Path

from yani_backend.application.operations.backups.verifier import checksum


class BackupManager:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def checksum_file(self, path: Path) -> str:
        candidate = path.resolve()
        if self.root not in candidate.parents:
            raise ValueError("backup path escapes backup root")
        return checksum(candidate.read_bytes())
