# ADR 0025: Temporary file ownership

Task-scoped ownership records prevent overlapping proposed edits from being
applied concurrently. Ownership is temporary and released on completion,
rejection, or cancellation.
