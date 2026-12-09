# Milestone 11 certification report

Date: 2026-08-06

Branch: `release/yani-local-1.0.0`
Baseline: `a3cb30d` (`test(ui): add cloud operations browser coverage`)
Release candidate: Yani Local Edition
Certification recommendation: **Retest required**

## Executive status

The repository was preserved on a dedicated remediation branch. The React Router high
advisory was removed from the production dependency tree by migrating the application to
the compatible DOM exports shipped by `react-router@8.3.0`; frontend audits are now clean.

Docker Desktop recovered after the earlier diagnostic and passed `docker version`,
`docker info`, an Alpine `/etc/hosts` container, and `hello-world`. The lightweight
canonical Compose stack (PostgreSQL/pgvector, Redis, FastAPI, migrations, and React)
started with healthy containers and returned HTTP 200 from backend and frontend health
endpoints. The optional certification dependencies (Ollama, n8n, and LocalStack) also
started healthy. This does not complete the full release gate: the host has only about
3 GB free disk, no Ollama model is installed, and backup/restore, live sandbox isolation,
and human acceptance remain unverified.

Milestone 11 is not certified. Remaining release blockers are listed below; no manual
browser or VS Code workflow is claimed.

## Completed remediation

### React Router

- Removed `react-router-dom@7.18.2` from the dependency tree.
- Migrated imports to `react-router@8.3.0`, which exports the required DOM APIs.
- Confirmed `npm ls react-router react-router-dom @remix-run/router` contains only
  `react-router@8.3.0`.
- `npm audit` and `npm audit --omit=dev --audit-level=high` both report zero vulnerabilities.
- Frontend lint, TypeScript, unit tests, and production build pass after migration.
- Plugin-center navigation smoke tests pass when the backend is not required (5/5).
- Full browser rerun after migration: **15/15 passed** across Chromium, Firefox, WebKit,
  tablet, and mobile projects. Headed Chromium: **3/3 passed**.

### Trivy

Trivy 0.72.0 was installed and machine-readable results were written outside the
repository. Kubernetes workloads now use read-only root filesystems, dropped capabilities,
`RuntimeDefault` seccomp, no privilege escalation, and scoped writable `emptyDir` mounts.
`kubectl kustomize` and a post-change Trivy config scan passed with the previous KSV-0014
findings removed. The remaining `AWS-0104` unrestricted-egress finding is in the deferred
Cloud Edition Terraform scope. Image rebuild/rescan requires Docker and remains deferred.

### Signing and catalog

No production signing or catalog trust code was replaced with mocks. Existing deterministic
tests remain preserved, but M9.1 production publisher, keyless/KMS, revocation, and signed
catalog workflows remain incomplete.

### n8n

n8n container health was previously verified, but no authenticated certification workflow
was configured. No new workflow or credential was added.

### Backup and restore

The earlier read-only PostgreSQL archive/list verification remains recorded. The canonical
database was migrated successfully, but no isolated application restore was attempted.

### Sandbox

Existing deterministic execution/policy tests remain intact. A real Docker runtime
isolation and resource-limit drill was not attempted because the release host is below the
documented disk requirement and no disposable sandbox acceptance environment was prepared.

## Repository and environment preflight

| Check | Result |
| --- | --- |
| Branch | `quality/milestone-11-final-remediation` |
| Git baseline | `a3cb30d`; intentionally dirty worktree preserved; no commit or push |
| Git whitespace | `git diff --check` passed |
| Docker client/Compose | Client 29.6.2, Compose v5.3.1; daemon recovered and smoke-tested |
| Docker diagnostic | Earlier bundle: `C:\Users\dell\AppData\Local\Temp\516596B9-A17A-458F-8077-C201CC8C4BB8\20260806194043.zip`; recovery was observed without reset or volume deletion |
| Python/Node/npm/VS Code | Python 3.14.3, Node v24.13.1, npm 11.8.0, VS Code 1.131.0 |
| Windows release preflight | x64; 7.9 GB RAM warning; approximately 1.7 GB free disk (below the 20 GB requirement) |
| Terraform | 1.15.8 |
| Trivy/Syft/Gitleaks | 0.72.0 / 1.50.0 / 8.30.1 |
| Locust | 2.46.3 |

## Automated test results

| Area | Result |
| --- | --- |
| Backend suite with PostgreSQL/Redis | **160 passed, 0 skipped** |
| Backend Ruff and mypy | Passed; 284 source files checked |
| Frontend lint, TypeScript, unit tests, production build | **19 tests passed**; build passed |
| Frontend npm audit | **0 vulnerabilities**; production-only audit also clean |
| Playwright before router migration | 15/15 passed with the previous router and live canonical stack |
| Playwright after router migration | **15/15 passed** across all configured browser and responsive projects |
| Playwright headed Chromium | **3/3 passed** |
| VS Code automated suite | **28 passed, 1 skipped**; lint, typecheck, package build, and Extension Development Host integration passed |
| Terraform fmt/init/validate/test | Passed again; 1 contract test passed |
| Trivy config | Kubernetes KSV-0014 findings resolved; only Cloud Edition Terraform AWS-0104 remains |
| Trivy images | Not rerun; low disk prevented a safe rebuild/rescan |
| Gitleaks | Earlier result passed; no secrets detected |
| Syft | Earlier backend SPDX SBOM generated outside the repository |
| Locust | Earlier local run had zero failures; no new service load run possible |

The earlier failed browser results were retained as historical evidence; the current live
rerun passed. The HTML report was generated at
`D:\YANI\frontend\playwright-report\index.html` and was served during inspection at
`http://127.0.0.1:9323`; report artifacts were removed during cleanup after inspection.

## Human acceptance

### Browser

Status: **Not performed**. No human tester, date, screenshots, console review, or manual
responsive acceptance was supplied. The automated checklist remains available:

1. Open the frontend in Chrome or Edge.
2. Sign in, open the dashboard, project, and conversation.
3. Submit a local AI request and confirm streaming.
4. Review Agent Workspace, Plugin Center, Operations Center, n8n/Ollama/LocalStack status,
   backup, and restore status.
5. Inspect browser console errors and desktop/tablet/mobile layouts.
6. Sign out.

The blank recording form is `docs/quality/milestone-11-human-browser-acceptance.md`.

### VS Code

Status: **Not performed**. No human Extension Development Host session was confirmed.
Checklist: press F5, sign in, associate a project, open Agent Workspace and Plugin Center,
review an update and permissions, open Operations Center, inspect health/backup status,
reject a deployment plan, run Stop All Operations, confirm Workspace Trust restrictions,
sign out, and close the host.

The blank recording form is `docs/quality/milestone-11-vscode-acceptance.md`.

## Backup and restore

Earlier evidence: a read-only PostgreSQL custom archive was created and `pg_restore --list`
verified its catalog. A separate Compose project with separate volumes, restored objects,
application startup, user/project isolation, vector retrieval, plugin records, n8n
references, and audit verification were not completed. Recovery duration, data-loss window,
and application-level integrity are therefore unverified. The active development database
was not overwritten.

## Security findings

### Critical

- Docker sandbox isolation/resource limits and cleanup remain unverified.
- M9.1 production signing/catalog trust workflows remain incomplete.
- Terraform unrestricted egress (`AWS-0104`) remains in the deferred Cloud Edition scope.

### High

- No isolated application restore certification.
- No authenticated n8n workflow, retry/idempotency, persistence, or callback test.
- No real Docker container-runtime isolation test.
- Prior backend/frontend image scans reported critical/high OS-package findings; rebuilding
  and rescanning requires the Docker daemon and remains open.

### Medium

- Human browser acceptance not performed.
- Human VS Code acceptance not performed.
- Full resource trend collection during load remains incomplete.

### Low

- No new low-severity release findings were introduced by this remediation.

### Accepted exceptions

Real AWS operation is intentionally outside the Yani Local Edition release scope. It is
not evidence of AWS readiness and must not be treated as such.

## Local Edition scope

Yani Local Edition requires local Docker/Compose certification, PostgreSQL/pgvector,
Redis, Ollama, n8n, LocalStack, backup/restore, sandbox, Playwright, and manual acceptance
where applicable. LocalStack does not prove AWS behavior. Docker and core services are now
available, but low disk and the remaining evidence gaps still block release approval.

## Cloud Edition blockers

Yani Cloud Edition separately requires an approved AWS account/region and cost boundary,
real staging deployment, immutable image digests, S3 SSE-KMS, IAM/workload identities,
cloud queue/workers, cloud backups and isolated restore, and cloud monitoring. None were
performed in this continuation.

## Temporary artifacts

Named artifact: `%TEMP%\\yani-m11-certification-20260803081806.dump`

Initial existence: confirmed.

Deletion result: removed with an exact-path deletion after verification completed.

Final existence: **false**.
No other database dump, credential, token, key, Terraform state, or browser profile was
added to Git. The artifact should be removed manually when permitted.

## Remaining blockers

1. Free disk space to the documented minimum; Docker Desktop/WSL is now healthy and the core stack was rerun.
2. Run a small approved Ollama model and complete generate/stream/timeout checks.
3. Complete the isolated backup/restore drill and Docker sandbox acceptance.
4. Complete or explicitly exclude M9.1 production signing/catalog trust from the release.
5. Rebuild and rescan images; remediate any critical/high findings. AWS-0104 remains a
   Cloud Edition infrastructure blocker.
6. Complete authenticated n8n workflow testing and durable workflow persistence.
7. Obtain human browser and VS Code acceptance confirmations.

## Retry evidence — 2026-08-07

Docker smoke checks passed. The core Compose stack and certification services started
healthy, backend/frontend health returned HTTP 200, backend live tests passed 160/160,
Playwright passed 15/15 plus headed Chromium 3/3, and LocalStack S3/KMS/SQS checks passed.
No Ollama model, isolated restore, live sandbox drill, clean-machine installation, or human
browser/VS Code acceptance was performed.

## Recommendation

**Retest required**

Milestone 11 must not be declared complete while any mandatory local release gate above
remains unresolved. No commit or push was made.
