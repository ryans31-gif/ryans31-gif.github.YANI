# ADR 0009: Network disabled by default

## Decision

Every command starts with no network. Enabling network requires a structured reason, expected hosts, and explicit approval; failure offline never silently enables it.

## Rationale

Most tests, linters, and builds are deterministic offline. Default denial reduces exfiltration and supply-chain risk.
