# ADR 0022: Directed task graphs

Orchestration tasks use a validated DAG. Missing dependencies and cycles are
rejected before execution, and only dependency-satisfied tasks become ready.
