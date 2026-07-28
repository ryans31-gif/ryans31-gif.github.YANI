# ADR 0033: Sigstore-compatible plugin trust

## Decision

Plugin packages carry SHA-256 package and manifest digests plus a Cosign/Sigstore-compatible signature bundle. Verification checks the configured OIDC issuer, publisher identity, digest, and revocation list before activation. Local unsigned packages are an explicit developer-mode exception only.

## Rationale

The core must be able to reject tampering and revoked publishers without storing private signing keys. A verifier and signer interface leaves room for KMS and full Sigstore Fulcio/Rekor adapters while deterministic Ed25519 fixtures keep tests offline.
