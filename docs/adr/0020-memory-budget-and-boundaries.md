# ADR 0020: Authorization and bounded memory context

Project and user predicates are applied before retrieval. Candidate counts, selected counts, and token budgets are configurable. This prevents cross-project leakage and unbounded model prompts while preserving source citations.
