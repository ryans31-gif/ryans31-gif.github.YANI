# ADR 0008: Docker is the preferred execution environment

## Decision

Approved commands run in Docker when capability checks succeed. Containers use a non-root user, no network by default, dropped capabilities, resource limits, bounded output, and automatic removal. Local execution is an explicit reduced-isolation fallback.

## Rationale

Docker supplies a repeatable boundary around project tools and makes isolation visible in the job record.
