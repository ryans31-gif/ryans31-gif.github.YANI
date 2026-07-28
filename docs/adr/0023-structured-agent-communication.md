# ADR 0023: Structured agent communication

Agent messages and outputs use bounded typed records. This prevents hidden
free-form loops and keeps audit data safe and reviewable.
