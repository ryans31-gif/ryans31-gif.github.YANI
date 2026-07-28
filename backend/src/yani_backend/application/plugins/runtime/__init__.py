"""Isolated plugin runtime adapters."""

from yani_backend.application.plugins.runtime.base import PluginRuntime, RuntimeResult
from yani_backend.application.plugins.runtime.container_runtime import (
    ContainerRuntime,
    ContainerRuntimeConfig,
)
from yani_backend.application.plugins.runtime.declarative_runtime import DeclarativeRuntime
from yani_backend.application.plugins.runtime.mock_runtime import MockRuntime
from yani_backend.application.plugins.runtime.process_runtime import ProcessRuntime
from yani_backend.application.plugins.runtime.wasm_runtime import WasmRuntime, WasmRuntimeConfig

__all__ = [
    "ContainerRuntime",
    "ContainerRuntimeConfig",
    "DeclarativeRuntime",
    "MockRuntime",
    "PluginRuntime",
    "ProcessRuntime",
    "RuntimeResult",
    "WasmRuntime",
    "WasmRuntimeConfig",
]
