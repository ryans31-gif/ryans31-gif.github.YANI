# ADR 0031: Isolate executable plugins

Executable packages run outside the FastAPI process with bounded resources,
filtered environments, workspace checks, timeouts, and cleanup. The core never
mounts a Docker socket or exposes unrestricted service handles.
