# ADR 0011: Explicit approval for high-risk operations

## Decision

Dependency installation, migrations, network-enabled commands, broad file changes, and other high-risk plans always present a preview and require explicit approval before queueing.

## Rationale

Planning, policy, user consent, and execution remain distinct auditable events. AI suggestions can never approve themselves.
