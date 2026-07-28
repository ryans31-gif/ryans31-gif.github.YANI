# ADR 0002: Frontend state-management strategy

- Status: Accepted
- Date: 2026-07-17

## Context

The professional web interface combines server-owned records, a bearer session, short-lived streaming buffers, forms, and harmless preferences. A single global store would duplicate the backend cache and make request invalidation, cancellation, and ownership less clear. Component-only fetching would scatter networking and create inconsistent loading and error behavior.

## Decision

Use TanStack Query for server state and mutations. Use a small authentication context for the validated session and token lifecycle, and a small settings context for non-secret interface preferences. Keep forms, proposal editors, selected history windows, and streaming buffers local to their feature. Route every HTTP and SSE request through the shared typed client.

Do not introduce Redux or another general global state library at this milestone. Add one later only if a demonstrated cross-feature client-state workflow cannot be expressed clearly with these boundaries.

## Consequences

- Server data has one cache with explicit query keys and invalidation after writes.
- Temporary stream content cannot accidentally become an authoritative project record.
- Authentication and unauthorized-session behavior are consistent without exposing tokens to feature components.
- Harmless preferences survive refresh without storing provider credentials or backend secrets.
- Tests can replace the transport boundary and exercise complete feature behavior.
- Developers must choose the correct owner for new state; putting server records in contexts would violate this decision.
