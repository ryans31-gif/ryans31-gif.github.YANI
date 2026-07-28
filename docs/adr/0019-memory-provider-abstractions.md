# ADR 0019: Provider abstractions for embeddings and vector storage

Embedding providers and vector stores are independent ports. This permits deterministic tests, local models, OpenAI-compatible services, pgvector, and future stores without coupling policy or ranking to a vendor SDK.
