# ADR 0034: Signed private plugin catalog metadata

## Decision

The private catalog publishes signed root, targets, snapshot, and timestamp metadata. Target hashes, lengths, versions, and expiry are verified before a package is presented for installation.

## Rationale

TUF-style role separation prevents a stale or modified package index from silently changing plugin provenance. Publication remains an administrative workflow; the project does not implement a public marketplace.
