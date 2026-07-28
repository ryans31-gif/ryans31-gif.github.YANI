"""Wasmtime runtime with a deliberately small, versioned host ABI."""

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from yani_backend.application.plugins.runtime.base import RuntimeResult


@dataclass(frozen=True, slots=True)
class WasmRuntimeConfig:
    package_root: Path
    host_abi_version: str = "1"
    fuel: int = 1_000_000
    timeout_seconds: float = 10.0
    output_limit: int = 100_000
    memory_limit_bytes: int = 64 * 1024 * 1024
    table_limit: int = 256
    instance_limit: int = 1
    allow_host_calls: tuple[str, ...] = ()


class WasmRuntime:
    """No WASI linker is installed; modules start with no filesystem/network access."""

    def __init__(self, config: WasmRuntimeConfig) -> None:
        self.config = config
        self._active = False
        self._last_result = RuntimeResult(False, safe_error="inactive")

    def _load(self, entrypoint: str) -> RuntimeResult:
        try:
            import wasmtime

            candidate = (self.config.package_root / entrypoint).resolve()
            root = self.config.package_root.resolve()
            if candidate == root or root not in candidate.parents or candidate.suffix != ".wasm":
                return RuntimeResult(False, safe_error="WASM entrypoint is outside the package")
            config = wasmtime.Config()
            config.consume_fuel = True
            engine = wasmtime.Engine(config)
            module = wasmtime.Module.from_file(engine, str(candidate))
            allowed = {f"yani:plugin/host@{self.config.host_abi_version}"}
            for imported in module.imports:
                if (
                    imported.module not in allowed
                    or imported.name not in self.config.allow_host_calls
                ):
                    return RuntimeResult(
                        False, safe_error="WASM module imports an unsupported capability"
                    )
            store = wasmtime.Store(engine)
            store.set_limits(
                memory_size=self.config.memory_limit_bytes,
                table_elements=self.config.table_limit,
                instances=self.config.instance_limit,
                tables=self.config.table_limit,
                memories=self.config.instance_limit,
            )
            store.set_fuel(self.config.fuel)
            linker = wasmtime.Linker(engine)
            linker.instantiate(store, module)
            self._active = True
            return RuntimeResult(True, {"abi_version": self.config.host_abi_version})
        except Exception as exc:
            return RuntimeResult(False, safe_error=f"WASM runtime failed: {type(exc).__name__}")

    async def activate(self, entrypoint: str, *, declarations: dict[str, Any]) -> RuntimeResult:
        del declarations
        try:
            self._last_result = await asyncio.wait_for(
                asyncio.to_thread(self._load, entrypoint), self.config.timeout_seconds
            )
        except TimeoutError:
            self._last_result = RuntimeResult(False, safe_error="WASM plugin timed out")
        return self._last_result

    async def health_check(self) -> RuntimeResult:
        return self._last_result

    async def shutdown(self) -> None:
        self._active = False
