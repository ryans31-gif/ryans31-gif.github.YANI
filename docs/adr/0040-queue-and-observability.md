# ADR 0040: Queue-based work and structured observability

Long-running indexing, agent, plugin, execution, maintenance, and backup work is
represented by bounded idempotent job envelopes. Metrics, trace IDs, and secret-safe
structured logs make failures diagnosable without recording private payloads.
