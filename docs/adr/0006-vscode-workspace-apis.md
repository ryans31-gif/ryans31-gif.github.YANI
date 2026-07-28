# ADR 0006: VS Code workspace APIs for compatibility

- Status: Accepted
- Date: 2026-07-19

## Context

Local filesystem calls assume `file:` URIs and break in SSH, containers, Codespaces,
and virtual workspaces. They can also accidentally resolve paths outside the
editor's active workspace.

## Decision

Context reads, existence checks, document state, native diffs, and approved edits
use VS Code URI, `workspace.fs`, text-document, diagnostic, and `WorkspaceEdit`
APIs. Every model path is first constrained to a normalized workspace-relative
form. Runtime capabilities disable modifications for untrusted, read-only, and
unsupported web hosts.

## Consequences

- Writable remote and virtual providers can participate without local path
  conversion.
- Provider limitations are detected and reported instead of bypassed.
- Some advanced operations depend on the remote provider's implementation of
  workspace edits and text documents.
