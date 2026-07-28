# ADR 0007: Structured commands instead of shell strings

## Decision

Execution plans store an executable and argument array, not an arbitrary shell string. Shell chaining, redirection, expansion, encoded payloads, detached processes, and unsupported executable paths are rejected.

## Rationale

Argument arrays make policy review and audit records precise and prevent a model from hiding additional commands behind quoting. Project scripts are proposals and still pass validation.
