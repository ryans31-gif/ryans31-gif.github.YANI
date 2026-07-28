# ADR 0035: Isolated plugin runtimes

## Decision

Container plugins run through a dedicated worker with a non-root user, read-only root filesystem, dropped capabilities, no network, bounded resources, and temporary mounts. WASM plugins run in Wasmtime with no WASI imports, fuel, store limits, and a versioned host ABI.

## Rationale

Plugin code is untrusted extension code. Isolation belongs outside the FastAPI process and must fail closed when the required runtime is unavailable.
