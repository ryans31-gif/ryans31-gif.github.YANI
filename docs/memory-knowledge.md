# Long-term memory and knowledge

Yani AI stores only approved, policy-permitted information. Conversation text is not permanent memory by default. Every item has an explicit scope (`session`, `conversation`, `project`, or optional user preference), a memory type, a source classification, confidence, lifecycle status, and ownership predicates.

## Storage policy

The memory policy engine runs before persistence or indexing. Secrets, tokens, private keys, cookies, authentication headers, hidden prompts, and unredacted confidential logs are rejected or redacted. Organization memory is reserved and disabled. Project memory is always filtered by the authenticated user and project. User-preference memory is opt-in and is never included in project retrieval unless the policy explicitly permits it.

Suggestions are confirmation-required by default. Explicit “remember this” actions may create an active record. Low-risk repository facts can be suggested with a source path and verification timestamp; unsupported conclusions remain inferences and are not confirmed facts.

## Knowledge ingestion

Approved Markdown, text, source, JSON, YAML, and PDF content is parsed through a type-specific handler, normalized, checksummed, and structure-aware chunked. Markdown headings, code symbols/imports, line ranges, and PDF page numbers are retained. `.gitignore`, `.yaniignore`, sensitive-file rules, path traversal checks, and content secret detection run before indexing. Sensitive exclusions cannot be overridden. Unchanged checksums are deduplicated; changed documents are marked stale and their chunks are replaced.

## Embeddings and pgvector

Embedding providers implement `embed_texts`, `embed_query`, `model_name`, `dimensions`, and `health_check`. Mock embeddings are deterministic for tests. The initial PostgreSQL vector store uses pgvector and records the model and dimensions with each chunk. A dimension mismatch is rejected. The in-memory vector store is used for tests and explicit development configuration; production does not silently fall back when pgvector is unavailable.

The development database uses `pgvector/pgvector:pg16`. Run `alembic upgrade head` after starting it. If the extension is unavailable, the migration preserves relational tables but the configured pgvector store reports an unavailable capability rather than pretending semantic search is healthy.

## Retrieval and citations

Retrieval validates authorization and project ownership before candidate search. Keyword and vector candidates are merged, deduplicated, filtered by lifecycle metadata, ranked by semantic score, keyword overlap, importance, recency, source authority, pinned priority, and stale/conflict penalties, then bounded by candidate, result, and token limits. Retrieval telemetry stores a query hash and counts rather than raw private queries.

Knowledge citations include document name, relative path, heading, page or line range, chunk ID, checksum, and indexed time. Memory citations include title, type, source, status, confirmation time, verification time, and memory ID. The model is told to distinguish retrieved facts, source summaries, approved decisions, stale records, conflicts, and inferences.

## Conflicts, staleness, retention, and deletion

Superseding decisions mark the old record `superseded` and link both records. When neither source is authoritative, retrieval exposes the conflict instead of silently selecting one. Source changes, expiration, failed verification, or rejected proposals can mark records stale. Cleanup archives expired unpinned records idempotently and can clear all project memory.

Deletion removes records from normal retrieval and deletes associated chunks/vectors. The API supports inspection, editing with version history, confirmation, pinning, archiving, export, project clearing, and document reindexing. Embeddings are never shown in the normal web or extension UI.

## HTTP and clients

Memory endpoints are under `/api/v1/memory`; knowledge endpoints are under `/api/v1/knowledge`. The React Memory Center displays pending, stale, pinned, archived, and conflicting records with destructive-action warnings. The Knowledge Library displays parser, checksum, status, chunk count, and indexed time. The VS Code extension exposes Project Memory and Knowledge Documents views and only indexes explicitly selected trusted files.

## Current limitations

The first parser release uses conservative line/symbol heuristics rather than full language ASTs. The HTTP upload contract accepts UTF-8 text; binary/PDF upload adapters are available in the application layer and require the PDF dependency. A running pgvector PostgreSQL instance is required for persistent semantic search; the deterministic in-memory adapter is intended for tests and offline development only.
Conflict detection is intentionally conservative and exposes a supersede operation; automatic extraction from every proposal or execution result and a full conflict-resolution workflow remain follow-up work.
