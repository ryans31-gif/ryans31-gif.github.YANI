# ADR 0004: Explicit approval before workspace modifications

- Status: Accepted
- Date: 2026-07-19

## Context

Code-generation quality does not confer authority to modify a user's files.
Preview, permission, trust, approval, and destructive confirmation represent
different decisions and must not collapse into one button or implicit default.

## Decision

Proposal creation and review never write workspace files. A user must approve a
proposal, invoke apply, review the final file count, and grant current
permissions. Rename and deletion require separate confirmation. The proposal is
revalidated immediately before one logical workspace edit. Yani records local
snapshots for revert but never commits changes.

## Consequences

- Reject and Discuss are guaranteed non-mutating paths.
- A stale proposal cannot silently overwrite newer or unsaved work.
- Applying changes has more deliberate steps, appropriate to its consequences.
- Git remains the permanent source of truth.
