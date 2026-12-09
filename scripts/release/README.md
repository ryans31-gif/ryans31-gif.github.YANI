# Local release tooling

These PowerShell scripts are deliberately conservative and Windows-focused:

- `yani-system-check.ps1` performs a non-mutating host and Docker preflight. It exits `2` when a required check fails.
- `install-yani-local.ps1` implements guided, advanced, repair, upgrade, and explicit uninstall modes. It generates secrets only after preflight, validates the canonical Compose file, and never removes Docker volumes implicitly.
- `yani-health.ps1` checks Compose state plus backend/frontend health without returning response bodies.
- `yani-support-bundle.ps1` writes a redacted diagnostics archive containing only status, health, and Git whitespace metadata.
- `generate-release-manifest.ps1` records the source commit and SHA-256 checksums for explicitly supplied artifacts. It never invents image digests.

Run from the repository root. Review `LICENSE` and the release notes before passing
`-AcceptLicense`. These scripts do not deploy cloud resources, install an Ollama model,
or silently weaken execution or plugin isolation.
