# Milestone 11 dependency review

## Python

`pip-audit` was installed in the backend virtual environment and completed with no
known vulnerabilities after upgrading the local audit tooling and Wasmtime to 47.0.1.
The two local packages (`yani-backend` and `yani-plugin-sdk`) are workspace packages and
are intentionally not published to PyPI, so they are reported as skipped by the scanner.

## Node

The extension audit completed with zero vulnerabilities. The frontend audit currently
reports two high-severity advisories for the transitive `react-router` package
(GHSA-qwww-vcr4-c8h2, RSC/server-action request handling). Yani uses the browser-only
`BrowserRouter` surface and does not enable RSC, SSR, or server actions, but the finding
remains open until an upstream release removes the advisory. It is a release blocker and
must not be silently suppressed.

## Tools unavailable

`gitleaks`, `trivy`, `syft`, `terraform`, `kustomize`, and `locust` were not installed in
this environment. The repository pattern scanner, Compose config validation, and static
infrastructure tests remain available; external scanner installation is required for a
formal release certification.
