# ADR 0018: Complete deletion across metadata and vector indexes

Deleting a memory or document removes it from normal relational retrieval and associated vector/index data. A minimal tombstone may remain only when required for audit. Caches and derived summaries are invalidated by the service boundary.
