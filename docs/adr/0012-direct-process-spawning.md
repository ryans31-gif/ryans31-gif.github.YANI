# ADR 0012: Direct process spawning

## Decision

Runners use direct process spawning with validated argument arrays and never enable `shell=True` by default. Shell-backed project scripts require a separately reviewed wrapper policy.

## Rationale

Avoiding a shell removes implicit expansion, pipelines, redirection, and command substitution from the execution boundary and simplifies cancellation and output accounting.
