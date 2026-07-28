# ADR 0013: PostgreSQL and pgvector as the initial vector store

## Decision

Use PostgreSQL with the pgvector extension as the first persistent vector store. Keep vector operations behind the `VectorStore` port and provide a deterministic in-memory implementation for tests.

## Rationale

Yani already owns PostgreSQL persistence and authorization there. A single transactional system simplifies project isolation, deletion, migration, and auditability. A missing extension is reported as an unavailable capability rather than silently degrading production retrieval.
