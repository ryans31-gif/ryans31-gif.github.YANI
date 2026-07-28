# ADR 0003: Structured change proposals

- Status: Accepted
- Date: 2026-07-19

## Context

Raw model-written files or loosely interpreted prose are ambiguous. They do not
reliably identify expected source versions, operation intent, destructive
changes, or workspace boundaries, and they cannot be validated before use.

## Decision

Yani accepts a strict proposal object containing identity, rationale, risks,
affected files, test guidance, and typed create/update/rename/delete operations.
Updates use either exact full content or an explicit range plus expected original
text. The extension rejects invalid paths, ranges, duplicates, dirty documents,
and content conflicts rather than repairing ambiguous output.

## Consequences

- Proposed and current content can be compared deterministically.
- Model output remains data until it passes validation.
- Providers must follow the proposal schema; invalid responses are regenerated,
  not guessed into shape.
- Raw unified diff ingestion may be added later only with an equally strict
  parser and validation model.
