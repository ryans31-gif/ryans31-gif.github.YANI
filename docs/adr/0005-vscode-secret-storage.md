# ADR 0005: VS Code SecretStorage for authentication

- Status: Accepted
- Date: 2026-07-19

## Context

Workspace settings and ordinary extension state are inspectable files or plain
data stores. Persisting bearer or refresh tokens there would risk accidental
logging, synchronization, or source-control inclusion.

## Decision

The extension persists authentication tokens only through VS Code
`SecretStorage`. Harmless project associations and bounded change records may use
workspace state. Logs contain operation metadata but never credentials or full
private prompts. Expired or unauthorized sessions are removed immediately.

## Consequences

- Token protection follows VS Code's platform credential integration.
- Credentials are unavailable to workspace configuration and Git.
- Session portability follows the user's VS Code secret-storage environment,
  while workspace/project association remains independently portable.
