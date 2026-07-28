# ADR 0014: Hybrid retrieval instead of vector-only retrieval

Keyword overlap catches exact API names, paths, versions, and identifiers that semantic vectors may underweight. Yani merges keyword and semantic candidates, applies metadata and authorization filters first, and then ranks with recency, importance, pinned, stale, and conflict signals.
