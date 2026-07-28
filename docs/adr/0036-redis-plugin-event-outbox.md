# ADR 0036: Redis Streams with a transactional plugin outbox

## Decision

Plugin lifecycle events are first recorded in `plugin_event_outbox` and then published to environment-scoped Redis Streams. Consumers use groups, acknowledgements, bounded retries, dead-letter streams, and authorization checks.

## Rationale

The outbox prevents database state and publication from diverging. At-least-once delivery and idempotency are explicit so workers can recover after a restart without requiring a process-local event bus in production.
