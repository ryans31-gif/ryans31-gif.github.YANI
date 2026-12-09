# Yani AI Milestone 12 â€” Local Edition 1.0.0 release report

**Date:** 2026-08-06
**Branch:** `release/yani-local-1.0.0`
**Release candidate:** `1.0.0`
**Recommendation:** **Retest required**

## Executive status

Packaging and release scaffolding are present, versions are aligned to `1.0.0`, and the available checks were rerun. Docker Desktop is now responding: the lightweight canonical stack and optional Ollama/n8n/LocalStack services started healthy, and browser tests passed. The release is **not approved** because the host has only about 1.7 GB free disk, no Ollama model is installed, and backup/restore, live sandbox, clean-machine, and manual acceptance gates remain incomplete.

## Milestone status matrix

See [milestone-12-release-status-matrix.md](milestone-12-release-status-matrix.md). Milestones 9.1 and 11 remain prerequisite blockers for a signed, certified release.

## Release artifacts

- `release/version.json` â€” immutable release baseline and explicit Local Edition/cloud boundary.
- `scripts/release/generate-release-manifest.ps1` â€” generates source, platform, image-reference, migration, and SHA-256 metadata without inventing image digests.
- `docs/releases/1.0.0-release-notes.md` and `docs/releases/getting-started.md`.
- `scripts/release/yani-system-check.ps1` â€” non-mutating Windows requirements checker.
- `scripts/release/install-yani-local.ps1` â€” guided/advanced/repair/upgrade/uninstall workflow with generated local secrets and explicit confirmation.
- `scripts/release/yani-health.ps1` and `scripts/release/yani-support-bundle.ps1` â€” safe diagnostics that omit secret values and private payloads.

No container image or VSIX digest is claimed until it is built and verified on a functioning Docker/Node host.
The generated manifest records the SHA-256 of `release/version.json` as
`b082e3515b9a6a4c32fc7586370aab773678dad8d0e0113e00ba3f3414e7f859`.

## Installation

The installer was executed against an isolated temporary install directory and intentionally stopped by preflight because free disk was below the 20 GB requirement. It returned a failure, created no install directory, and did not delete volumes, bypass checks, or write credentials to the repository.

## Local services

The lightweight canonical stack and certification dependencies were started and health-checked during verification, then stopped with `docker compose down` (volumes retained). No production Compose stack was claimed. No Docker reset or volume deletion was performed.

## Upgrade, rollback, and uninstall

The installer exposes explicit upgrade/repair and app-only/archive/full uninstall modes. Runtime upgrade, unhealthy-release rollback, clean-machine install, and data-retention verification remain untested until Docker is repaired. Uninstall never deletes Docker volumes implicitly.

## Backup and restore

Not verified in this run. The complete isolated restore drill remains a release blocker; no backup archive or database dump is retained in the repository or temporary workspace.

## Browser and VS Code

Frontend audit/build/unit checks and automated extension checks were rerun. Playwright passed 15/15 headless projects and 3/3 headed Chromium tests; no human browser session or Extension Development Host workflow was performed. The acceptance forms remain intentionally unfilled.

## Security

- `npm audit` and production-only audit: 0 vulnerabilities after the React Router migration.
- Targeted tracked-file secret scan: pass. Gitleaks 8.30.1 passed in the prior certification run, but the executable was not available on this host during this continuation, so a fresh Gitleaks run is still required.
- Backend Ruff and mypy: pass; backend tests with live PostgreSQL/Redis: 160 passed, 0 skipped.
- Extension lint/typecheck/unit/integration/build: pass (28 passed, 1 skipped).
- Terraform fmt/init/validate/test: pass locally.
- LocalStack S3 upload/download/checksum/delete, KMS-style SSE-KMS metadata, and SQS send/receive: pass.
- Ollama and n8n containers: healthy; Ollama has no model installed, and no authenticated n8n workflow was configured.
- Trivy configuration scan: one deferred Cloud Edition unrestricted-egress finding remains; container rebuild/rescan was not attempted because disk is below the safe threshold.
- No credentials, tokens, private keys, dumps, model files, or browser artifacts are included.

## Clean-machine

Not available. The developer workstation is not treated as a clean machine, and the disk preflight prevents a valid install test.

## Documentation/licensing

Release notes, getting-started instructions, status matrix, and support tooling are present. `LICENSE` remains the repository's existing placeholder and must be replaced or explicitly approved before a public distribution.

## Known limitations

1. Free disk space to at least 20 GB before image rebuilds, Ollama model installation, sandbox, and installer verification.
2. Milestone 9.1 production signing and signed catalog workflows are incomplete.
3. Milestone 11 has a `Retest required` recommendation; restore, sandbox, and human workflows are not certified.
4. Cloud Edition/AWS deployment is intentionally excluded.
5. No clean-machine install or manual browser/VS Code acceptance is recorded.

## Git status

The branch is `release/yani-local-1.0.0` and the worktree intentionally contains prior milestone changes plus this release scaffolding and version alignment. No commit or push was made. Review with `git status --short --branch`, `git diff --check`, and the repository secret scanner before any commit.

## Remaining blockers

- Free disk space to the documented minimum before image/model, installer, and sandbox verification.
- Complete and verify the isolated backup/restore drill.
- Complete M9.1 production signing, publisher trust, and signed catalog workflows.
- Perform clean-machine installation/onboarding, headed browser acceptance, and manual VS Code Development Host acceptance.
- Build and scan immutable release images and package the VSIX with recorded checksums/SBOM.
- Resolve or explicitly scope the deferred Cloud Edition infrastructure finding and replace the license placeholder.

## Retry verification â€” 2026-08-07

- Docker Desktop: client/server 29.6.2; Alpine and hello-world smoke checks remain available.
- Preflight: 18 passes, 1 warning (7.9 GB RAM), 1 failure (7.5 GB free disk; 20 GB required).
- Core Compose stack: PostgreSQL/pgvector, Redis, migrations, FastAPI, and React started healthy; backend/frontend health returned HTTP 200. The stack was stopped after testing.
- Certification services: Ollama, n8n, and LocalStack started healthy. Ollama has no installed model; n8n `/healthz` returned 200.
- Backend live suite: **160 passed, 0 skipped**.
- Playwright: **15/15 passed** across Chromium, Firefox, WebKit, tablet, and mobile; headed Chromium **3/3 passed**. Report: `D:\YANI\frontend\playwright-report\index.html`.
- Frontend audit: production and development audits both report 0 vulnerabilities.
- LocalStack acceptance: S3 upload/download/checksum, SSE-KMS metadata, and SQS send/receive passed.
- No human browser or VS Code Development Host workflow was performed.

## Recommendation

**Retest required.** This branch is a safe packaging candidate, not a formally approved 1.0.0 release.
