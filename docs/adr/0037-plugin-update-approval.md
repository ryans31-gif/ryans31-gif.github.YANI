# ADR 0037: Explicit plugin update approval

## Decision

The VS Code update command selects an available update, shows release notes and compatibility/permission information, creates an update preview, and hands execution to the backend Plugin Center. New permissions always require fresh approval.

## Rationale

Updates can expand capabilities or run migrations. Separating selection from approval preserves the core permission boundary and makes rollback possible after a failed health check.
