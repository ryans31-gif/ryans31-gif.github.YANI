"""PostgreSQL backup adapter using direct, non-shell process spawning."""

import asyncio
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import unquote, urlsplit


@dataclass(frozen=True, slots=True)
class BackupArtifact:
    reference: str
    checksum: str
    size_bytes: int
    encrypted: bool


class DatabaseBackup(Protocol):
    async def create(self, environment: str) -> BackupArtifact: ...

    async def restore_test(self, reference: str) -> bool: ...


class PostgresBackupAdapter:
    """Create and inspect pg_dump artifacts without invoking a shell."""

    def __init__(
        self,
        *,
        database_url: str,
        root: Path,
        pg_dump_executable: str = "pg_dump",
        pg_restore_executable: str = "pg_restore",
        timeout_seconds: int = 900,
        encrypted: bool = False,
    ) -> None:
        self.database_url = database_url
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.pg_dump_executable = pg_dump_executable
        self.pg_restore_executable = pg_restore_executable
        self.timeout_seconds = timeout_seconds
        self.encrypted = encrypted

    def _connection_args(self) -> tuple[list[str], dict[str, str]]:
        parsed = urlsplit(self.database_url.replace("postgresql+asyncpg://", "postgresql://"))
        if parsed.scheme != "postgresql" or not parsed.hostname or not parsed.path:
            raise ValueError("database URL is not a PostgreSQL URL")
        args = [
            "--host",
            parsed.hostname,
            "--port",
            str(parsed.port or 5432),
            "--username",
            unquote(parsed.username or ""),
            "--dbname",
            parsed.path.lstrip("/"),
            "--format",
            "custom",
        ]
        environment = {"PATH": os.environ.get("PATH", ""), "PGSSLMODE": "prefer"}
        if parsed.password is not None:
            environment["PGPASSWORD"] = unquote(parsed.password)
        return args, environment

    async def create(self, environment: str) -> BackupArtifact:
        if not environment or "/" in environment or "\\" in environment:
            raise ValueError("invalid backup environment")
        args, child_environment = self._connection_args()
        target = (self.root / f"{environment}.dump").resolve()
        if self.root not in target.parents:
            raise ValueError("backup path escapes backup root")
        process = await asyncio.create_subprocess_exec(
            self.pg_dump_executable,
            *args,
            "--file",
            str(target),
            env=child_environment,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, stderr = await asyncio.wait_for(process.communicate(), self.timeout_seconds)
        except TimeoutError:
            process.kill()
            await process.communicate()
            raise RuntimeError("pg_dump timed out") from None
        if process.returncode != 0:
            safe_error = stderr.decode("utf-8", errors="replace")[-500:]
            raise RuntimeError(f"pg_dump failed: {safe_error}")

        def digest_file() -> tuple[str, int]:
            digest_context = hashlib.sha256()
            with target.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest_context.update(chunk)
            return digest_context.hexdigest(), target.stat().st_size

        digest, size_bytes = await asyncio.to_thread(digest_file)
        return BackupArtifact(str(target), digest, size_bytes, self.encrypted)

    async def restore_test(self, reference: str) -> bool:
        candidate = await asyncio.to_thread(Path(reference).resolve)
        if self.root not in candidate.parents or candidate.suffix != ".dump":
            raise ValueError("restore reference escapes backup root")
        if not await asyncio.to_thread(candidate.is_file):
            return False
        process = await asyncio.create_subprocess_exec(
            self.pg_restore_executable,
            "--list",
            str(candidate),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, _ = await asyncio.wait_for(process.communicate(), self.timeout_seconds)
        except TimeoutError:
            process.kill()
            await process.communicate()
            return False
        return process.returncode == 0
