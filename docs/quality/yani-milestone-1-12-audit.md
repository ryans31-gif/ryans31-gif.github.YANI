# Yani AI Milestone 1â€“12 Audit

**Audit date:** 2026-08-12
**Release target:** Yani Local Edition 1.0
**Audit branch:** `release/yani-local-1.0.0`
**Baseline commit:** `a3cb30d` (`test(ui): add cloud operations browser coverage`)
**Overall status:** `RETEST_REQUIRED`

This is an evidence-based repository audit, not a release approval. Documentation was
used to identify intended requirements; implementation status was based on source paths,
route registrations, models, tests, and commands actually run. No source functionality was
rewritten during this audit.

## Executive Summary

The repository contains substantial implementations for Milestones 1â€“10 and useful
certification coverage for Milestone 11. The Local Edition is a strong development and
verification baseline, but it is not ready for final 1.0 release approval. The largest
remaining gaps are production plugin trust/catalog operations (M9.1), isolated backup and
restore evidence, live sandbox isolation/resource tests, Ollama model workflow, authenticated
n8n workflow testing, installer/clean-machine acceptance, and human browser/VS Code
acceptance. Cloud Edition work is intentionally outside the Local Edition target.

**Implementation estimate:** 78%.
**Verification estimate:** 58%.

These percentages are not invented feature telemetry. They use the grouped checklist in the
matrix below: implementation is `implemented checklist groups / applicable groups`, and
verification is `passing evidence groups / required evidence groups`; partial, mock-only,
skipped, or unperformed groups count as incomplete. Cloud-only groups are excluded from the
Local Edition denominator. The estimates are therefore release-planning indicators, not
claims that every individual prompt bullet has equal weight.

### Readiness

- **Local Edition 1.0:** `RETEST_REQUIRED` â€” core local services and automated UI checks are strong, but release gates remain open.
- **Cloud Edition:** `CLOUD_ONLY` / not assessed by deployment â€” no AWS account or paid resources were used.
- **Strongest areas:** clean-architecture backend boundaries, typed API contracts, provider abstraction, project/user authorization, memory and plugin policy code, React/extension automated suites, and deterministic security tests.
- **Biggest blockers:** M9.1 production trust, restore drill, live sandbox proof, Ollama/n8n end-to-end workflows, installer/clean-machine checks, and human acceptance.

## Repository Baseline

| Item | Evidence |
| --- | --- |
| Branch | `release/yani-local-1.0.0` |
| Source commit | `a3cb30d` |
| Worktree | Intentionally dirty; prior Milestone 1â€“11 changes preserved; no commit or push made |
| Whitespace | `git diff --check` passed for the current unstaged diff; old staged report lines still contain historical trailing spaces |
| OS/tooling | Windows 11 x64, Python 3.14.3, Node 24.13.1, npm 11.8.0, VS Code 1.132.0, Docker 29.6.2, Compose v5.3.1, Terraform 1.15.8 |
| Host capacity | 7.46 GB free disk and 7.9 GB RAM; release preflight fails the 20 GB disk requirement and warns on RAM |
| Docker | Healthy daemon; no services left running after verification |
| Cloud activity | No AWS deployment, credentials, paid resources, or real cloud mutations |

## Architecture Inventory

### Backend

- FastAPI bootstrap/config/logging: `backend/src/yani_backend/bootstrap/`, `backend/src/yani_backend/infrastructure/config.py`, `backend/src/yani_backend/infrastructure/logging.py`.
- API routing and typed schemas: `backend/src/yani_backend/presentation/api/routers/`, `backend/src/yani_backend/presentation/api/schemas/`.
- Auth/security: `backend/src/yani_backend/presentation/api/routers/auth.py`, `backend/src/yani_backend/infrastructure/security/`, identity repositories, role/permission models.
- Persistence/migrations: `backend/src/yani_backend/infrastructure/database/`, `backend/migrations/`.
- AI gateway/providers: `backend/src/yani_backend/application/ai/`, `backend/src/yani_backend/infrastructure/ai/providers/` (mock, Ollama, OpenAI-compatible).
- Conversations/messages: `backend/src/yani_backend/application/orchestrator/`, `backend/src/yani_backend/application/services/`, conversation repositories/models, `chat.py` and `conversations.py` routers.
- Memory/knowledge: `backend/src/yani_backend/application/memory/`, memory models/repository, vector-store and parser abstractions.
- Controlled execution: `backend/src/yani_backend/application/execution/`, runners, security policy, output/cancellation/resource limits.
- Agents/orchestration: `backend/src/yani_backend/application/agents/`, `backend/src/yani_backend/application/orchestration/`, agent/orchestration routers.
- Plugins/signing/catalog/runtime: `backend/src/yani_backend/application/plugins/`, `runtime/`, plugin/signing models and routers.
- Operations/queue/storage/backups: `backend/src/yani_backend/application/operations/`, `application/queue/`, operations models/routers, `docker-compose.production.yml`.
- Health/audit/observability: health router, operations health/metrics/tracing/logging modules, audit repositories/models.

### Frontend

React feature modules exist for authentication, projects, conversations/chat, execution,
memory/knowledge, agents, plugins, operations, settings, proposals, and system status under
`frontend/src/features/`. Routing and shell are in `frontend/src/app/`; browser tests are in
`frontend/tests/browser/`; Playwright configuration is `frontend/playwright.config.ts`.

There is no dedicated release/installer UI; installation is PowerShell-driven under
`scripts/release/`.

### VS Code extension

The extension is under `extension/`. Authentication uses `src/auth/secretStore.ts` and
`sessionManager.ts`; context/security is in `src/context/`, `src/workspace/`, and
`src/permissions/`; chat/SSE, proposals, execution, agents, plugins, operations, and Stop
All Operations are wired through `src/commands/commandController.ts`, controllers, views,
and `extension/package.json` contributions. Tests are under `extension/src/test/` and the
integration harness is `extension/src/test/integration/`.

### Infrastructure

- Development stack: `docker-compose.yml` (PostgreSQL/pgvector, Redis, migrations, API, frontend).
- Certification dependencies: `docker-compose.certification.yml` (Ollama, n8n, LocalStack S3/SQS/KMS).
- Production Track A: `docker-compose.production.yml` (database, Redis, migrations, backend, worker, scheduler, plugin runner, frontend, Caddy, Prometheus).
- Track B: `deploy/k8s/` Kustomize manifests and `deploy/terraform/` AWS contract.
- Proxy/metrics: `deploy/caddy/Caddyfile`, `deploy/prometheus/prometheus.yml`.
- Plugin runtime: container/process/WASM adapters and runner worker under `backend/src/yani_backend/application/plugins/runtime/`.

### Developer tooling

Configured tooling includes Ruff, mypy, pytest/pytest-asyncio, ESLint, TypeScript,
Vitest, Playwright, Terraform contract tests, Locust scripts, CI under `.github/workflows/ci.yml`,
and repository secret-scan patterns. Gitleaks, Trivy, and Syft were available in an earlier
certification run but were unavailable on this audit host; no fresh run is claimed.

## Milestone Completion Matrix

Percentages use grouped checklist counts. `I` is implementation groups complete; `V` is
verification groups passing. Partial and unverified groups are not rounded up.

| Milestone | Feature | Implementation | Automated Verification | Manual Verification | Local 1.0 Impact | Cloud Impact | Remaining Work | Evidence |
| --- | --- | ---: | --- | --- | --- | --- | --- | --- |
| 1 | Foundation | 100% (12/12) | PASS (5/5) | NOT_REQUIRED | DOES_NOT_BLOCK_LOCAL_1_0 | CLOUD_ONLY | License selection and final clean-worktree review | `backend/`, `frontend/`, `extension/`, `docs/`, Compose, `.gitignore`, manifests |
| 2 | Backend foundation | 100% (12/12) | PASS/PARTIAL (4/5; live DB evidence conditional) | NOT_REQUIRED | DOES_NOT_BLOCK_LOCAL_1_0 | CLOUD_ONLY | Keep live migration/restore evidence current | FastAPI bootstrap, models, migrations, health/auth tests |
| 3 | AI/conversation | 100% (10/10) | PASS (5/5 mock; Ollama unverified) | NOT_RUN | DOES_NOT_BLOCK_LOCAL_1_0 | OPTIONAL_POST_1_0 | Run small Ollama model workflow and cancellation/timeout evidence | `application/ai`, Ollama provider, chat tests/routes |
| 4 | Web interface | 93% (14/15) | PASS (automated unit/build/browser smoke) | NOT_RUN | BLOCKS_LOCAL_1_0 until acceptance recorded | OPTIONAL_POST_1_0 | Human browser acceptance, deeper proposal/accessibility workflow | `frontend/src/features`, 19 tests, Playwright 15/15 + headed 3/3 on 2026-08-07 |
| 5 | VS Code extension | 94% (15/16) | PARTIAL (28 passed, 1 skipped; integration mutex failure on 2026-08-12) | NOT_RUN | BLOCKS_LOCAL_1_0 until manual acceptance | OPTIONAL_POST_1_0 | Rerun extension host after VS Code updater releases mutex; manual checklist | `extension/`, package contributions, tests |
| 6 | Controlled execution | 89% (16/18) | PARTIAL (policy/mock pass; live sandbox unverified) | NOT_RUN | BLOCKS_LOCAL_1_0 | OPTIONAL_POST_1_0 | Real Docker isolation/resource/cancellation drill | `application/execution`, security tests, runners |
| 7 | Memory/knowledge | 90% (19/21) | PARTIAL (SQLite/unit and isolation tests; restore/vector live drill open) | NOT_RUN | BLOCKS_LOCAL_1_0 | OPTIONAL_POST_1_0 | Isolated restore, live pgvector deletion/cache evidence | `application/memory`, memory models/tests/UI |
| 8 | Agents | 89% (17/19) | PARTIAL (deterministic tests; one flaky timeout observed) | NOT_RUN | P1 release work | OPTIONAL_POST_1_0 | Stabilize orchestration timeout; provider-backed review/manual workspace | `application/agents`, `application/orchestration`, tests/UI |
| 9 | Plugin platform | 88% (15/17) | PARTIAL (core tests; production trust dependencies open) | NOT_RUN | BLOCKS_LOCAL_1_0 for signed plugin distribution | OPTIONAL_POST_1_0 | Complete M9.1 trust/catalog and lifecycle acceptance | `application/plugins`, Plugin Center, `plugin-sdk` |
| 9.1 | Production plugin hardening | 50% (9/18 partial/implemented) | PARTIAL/FAIL for production gate | NOT_RUN | BLOCKS_LOCAL_1_0 if plugins ship enabled | CLOUD_ONLY for public publisher infrastructure | Real keyless/KMS trust, signed metadata, admin catalog, runtime/event evidence | `signing.py`, `catalog.py`, Redis bus, ADRs; docs explicitly state limitations |
| 10 | Operations | 82% local (14/17); cloud excluded | PARTIAL (Terraform pass; local adapters, restore/cloud absent) | NOT_RUN | BLOCKS_LOCAL_1_0 for backup/restore/installer operations | CLOUD_ONLY | Local backup/restore and operations acceptance; AWS remains deferred | production Compose, operations modules, K8s/Terraform |
| 11 | Certification | 67% (12/18 evidence groups) | PARTIAL (backend/frontend/browser mostly pass; scans/integrations open) | NOT_RUN | BLOCKS_LOCAL_1_0 | CLOUD_ONLY | Resolve critical/high findings and human gates | `docs/quality/milestone-11-certification-report.md` |
| 12 | Local 1.0 packaging | 61% (11/18) | PARTIAL | NOT_RUN | BLOCKS_LOCAL_1_0 | CLOUD_ONLY | Free disk, installer/clean-machine, model/onboarding, restore, artifacts, approval | `scripts/release/`, `release/`, release docs/report |

## Milestone 1 Findings

**Status:** `COMPLETE_WITH_CONDITIONS`
**Automated:** `PASS` for repository/package/build contracts previously run.
**Manual:** `NOT_REQUIRED`.

The monorepo has backend, frontend, extension, docs, tests, deployment, package manifests,
Compose, Dockerfiles, ignore rules, README, and CI. The worktree is intentionally dirty and
the license is still a placeholder, so this is not a clean distributable foundation.

## Milestone 2 Findings

**Status:** `COMPLETE_WITH_CONDITIONS`
**Automated:** `PASS` for current unit/lint/type checks; live PostgreSQL/Redis evidence was
previously 160/160 on 2026-08-07.
**Manual:** `NOT_REQUIRED`.

FastAPI, typed settings, SQLAlchemy async persistence, Alembic migrations, logging, error
mapping, health, JWT/password auth, and authorization models/routes are implemented. A fresh
offline run on 2026-08-12 had 3 integration skips by design.

## Milestone 3 Findings

**Status:** `COMPLETE_WITH_CONDITIONS`
**Automated:** `PASS` for mock gateway/conversation tests; Ollama live generation not verified.
**Manual:** `NOT_RUN`.

Provider interfaces, mock/Ollama/OpenAI-compatible implementations, prompt engineering,
intent, persistence, SSE, model metadata, and typed failures exist. The Local Edition still
needs a small Ollama model and an actual streamed/cancelled request before release approval.

## Milestone 4 Findings

**Status:** `COMPLETE_WITH_CONDITIONS`
**Automated:** `PASS` â€” frontend 19 tests/build; Playwright 15/15 and headed Chromium 3/3 on
2026-08-07.
**Manual:** `NOT_RUN`.

The React interface covers auth, projects, chat, proposals, memory, agents, plugins,
operations, settings, responsive projects, and browser console/network guards. Human
proposal, accessibility, and responsive acceptance has not been recorded.

## Milestone 5 Findings

**Status:** `COMPLETE_WITH_CONDITIONS`
**Automated:** `PARTIAL` â€” lint/typecheck/unit/package passed (28 passed, 1 skipped), but the
2026-08-12 integration run failed because VS Code was holding the `vscode-updating` mutex.
**Manual:** `NOT_RUN`.

The extension contains SecretStorage auth, context/ignore/secret scanning, Workspace Trust,
SSE chat, proposals/diff/revert, execution, agent, plugin, operations, and stop controls.
Manual Extension Development Host acceptance is absent.

## Milestone 6 Findings

**Status:** `IMPLEMENTED_NOT_VERIFIED`
**Automated:** `PARTIAL` â€” policy, planner, redaction, cancellation, and mock runner tests
pass; live container isolation/resource limits remain unverified.
**Manual:** `NOT_RUN`.

Structured plans, risk and executable policies, direct process fallback, Docker adapter,
WASM/plugin runtime boundaries, output limits, cancellation, approvals, and audit records
exist. No release claim should be made for sandbox escape prevention without the live drill.

## Milestone 7 Findings

**Status:** `COMPLETE_WITH_CONDITIONS`
**Automated:** `PARTIAL` â€” memory/knowledge unit and SQLite isolation/deletion coverage exists;
isolated restore/vector-index evidence is absent.
**Manual:** `NOT_RUN`.

Structured memory, source classifications, policies, parsers, chunking, embeddings, vector
store abstraction, hybrid retrieval, citations, UI, and extension integration are present.
Project/user boundaries are coded; restore and live pgvector deletion/cache certification is
still open.

## Milestone 8 Findings

**Status:** `COMPLETE_WITH_CONDITIONS`
**Automated:** `PARTIAL` â€” deterministic agent/orchestration tests pass, but one full-suite
orchestration timeout occurred on 2026-08-12 and the targeted test passed on rerun.
**Manual:** `NOT_RUN`.

All named specialist roles, capability matcher, decomposer, DAG, scheduler, bounded
parallelism, file ownership, reviews, conflicts, consensus, user decisions, retries,
cancellation, and final assembly have source modules. Provider-backed multi-agent and manual
workspace evidence is not complete.

## Milestone 9 Findings

**Status:** `PARTIALLY_IMPLEMENTED`
**Automated:** `PARTIAL`.
**Manual:** `NOT_RUN`.

Manifest validation, semantic versions, dependencies/conflicts, permissions, registry,
capabilities, declarative/runtime adapters, health/quarantine/update/rollback/uninstall, UI,
VS Code management, SDK, and audit models exist. Production publisher trust, signed catalog
operations, and full lifecycle acceptance depend on M9.1 and are not complete.

## Milestone 9.1 Findings

**Status:** `PARTIALLY_IMPLEMENTED`
**Automated:** `PARTIAL` â€” deterministic signature/catalog tests and Redis adapter contracts
exist; production keyless/KMS identity and admin workflows are not proven.
**Manual:** `NOT_RUN`.

The repository includes publisher/signing models, package and manifest digests, signature
interfaces, revocation fields, catalog metadata code, Redis Streams/outbox code, container/WASM
adapters, Plugin Center lifecycle routes, and update-selection code. The documentation
explicitly identifies missing production publisher infrastructure, trust-root operations,
administrative portal/migration UI, and long-running runtime deployment. Mock-only evidence
cannot satisfy a production-trust gate.

## Milestone 10 Findings

**Status:** `COMPLETE_WITH_CONDITIONS` for Local Edition foundations; `NOT_APPLICABLE_TO_LOCAL_EDITION`
for real AWS deployment.
**Automated:** `PARTIAL` â€” Compose, Terraform validate/test, health, storage abstractions, and
operations tests; no AWS apply.
**Manual:** `NOT_RUN`.

Track A Compose and Track B K8s/Terraform contracts, queue, workers, scheduler, Caddy,
Prometheus, object/secret abstractions, deployment plans/approvals, backup contracts, and
rollback interfaces exist. The actual isolated local restore drill and full production-stack
acceptance are not complete. AWS/S3/KMS/IAM/public HTTPS are Cloud Edition work and were not
attempted.

## Milestone 11 Findings

**Status:** `BLOCKED` / `RETEST_REQUIRED`
**Automated:** `PARTIAL` â€” latest evidence includes frontend audit/build/browser, backend
tests, Terraform, LocalStack; Gitleaks/Trivy/Syft/Locust fresh runs were unavailable and VS
Code integration was blocked by the updater mutex.
**Manual:** `NOT_RUN`.

The latest certification report records the corrected React Router dependency and passing
browser suite, but still lists live sandbox, isolated restore, authenticated n8n, Ollama
model, image scanning, human browser, and human VS Code gaps. One flaky orchestration timeout
was observed in this audit and passed on targeted rerun; it should receive a stability test.

## Milestone 12 Findings

**Status:** `IMPLEMENTED_NOT_VERIFIED`
**Automated:** `PARTIAL`.
**Manual:** `NOT_RUN`.

Version metadata, release manifest/checksum generator, Windows preflight, installer modes,
health/diagnostic/support bundle scripts, release notes, getting-started guide, and status
matrix exist. The installer correctly refuses this host because free disk is below 20 GB.
No clean-machine install, onboarding completion, Ollama model setup, n8n onboarding, backup
restore, VSIX checksum/SBOM, final license, or approval package has been verified.

## Yani Local Edition 1.0 Blockers

1. **P0 â€” Restore certification:** complete a clean isolated database/object restore with application-level user/project/vector/plugin/audit verification.
2. **P0 â€” Sandbox certification:** execute real Docker runtime boundary, resource, cancellation, process-tree, and cleanup tests.
3. **P0 â€” Plugin trust decision:** complete M9.1 local trusted signing, tamper/revocation/signed metadata tests, or explicitly disable plugin activation from the 1.0 distribution.
4. **P1 â€” Ollama:** install a small approved local model and verify health, generation, streaming, cancellation, timeout, missing-model, and safe logging paths.
5. **P1 â€” n8n:** verify authenticated webhook, persistence, retry/idempotency, project scope, callback, and outage behavior.
6. **P1 â€” Release capacity:** free at least 20 GB and rerun production image builds/scans, installer, and support bundle on a clean environment.
7. **P1 â€” Human acceptance:** complete browser and VS Code checklists; do not mark them passed from automation alone.
8. **P2 â€” Stability:** investigate and permanently test the orchestration timing failure observed in the full suite.
9. **P2 â€” Supply chain:** rerun Gitleaks, Trivy, Syft, and Locust from installed official tools; remediate critical/high local findings.
10. **P2 â€” Distribution:** replace/approve `LICENSE`, produce VSIX/image checksums and SBOM, and create a reviewed release approval package.

## Yani Cloud Edition Deferred Work

Real AWS staging, ECR, IAM/workload identity, S3 SSE-KMS, cloud queue/workers, cloud backup/
restore, public HTTPS, cloud monitoring, and Terraform apply remain Cloud Edition work. The
Terraform contract's unrestricted-egress finding is cloud-only and must not be silently
reclassified as a Local Edition pass.

## Optional Post-1.0 Work

Public/commercial plugin marketplace, publisher portal polish, enterprise SSO/team controls,
additional cloud providers, advanced analytics, billing, richer model-based orchestration,
and expanded agent roles are optional after the local release gate.

## Priority Remediation Queue

| ID | Title | Milestone | Priority | Affected files/modules | Prerequisite | Acceptance criteria | Complexity | Codex automatic | User interaction |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M12-P0-01 | Isolated backup/restore drill | 10/11/12 | P0 | `application/operations/backups/`, Compose, quality docs | Docker + free disk | Restore clean temporary services; verify isolation, vectors, objects, plugin/audit records; destroy temp services | large | mostly | administrator approval for destructive test environment |
| M6-P0-01 | Live sandbox boundary certification | 6/11 | P0 | `application/execution/runners/`, security tests | Docker + disposable workspace | Prove no traversal/root/network/socket/host escape, limits, cancellation, cleanup | large | mostly | administrator approval if host policy prompts |
| M91-P0-01 | Local signed plugin trust | 9.1 | P0 | `application/plugins/signing.py`, `catalog.py`, signing models/tests | Trust-root design decision | Valid signed package accepted; tamper/wrong identity/revocation/expiry/update permission rejected | large | mostly | user approval of trust root; keyless login if used |
| M11-P1-01 | Ollama local workflow | 3/11/12 | P1 | Ollama provider, Compose certification profile | Free disk/RAM | Small model health/generate/stream/cancel/timeout/missing-model tests pass | medium | mostly | none after model choice; possible local download confirmation |
| M11-P1-02 | Authenticated n8n workflow | 10/11/12 | P1 | `application/integrations/n8n.py`, certification Compose/tests | n8n healthy | Authenticated webhook, retry/idempotency, persistence, callback and outage tests pass | medium | mostly | none |
| M12-P1-01 | Clean-machine installer/onboarding | 12 | P1 | `scripts/release/`, release docs | >=20 GB and clean Windows VM | Guided install, repair, upgrade, rollback, uninstall/archive, onboarding and redacted support bundle pass | large | mostly | clean VM/admin approval |
| M5-P1-01 | VS Code manual acceptance and mutex rerun | 5/11/12 | P1 | extension test harness, acceptance form | VS Code updater idle | Integration test passes; human checklist recorded | medium | mostly | VS Code human session |
| M4-P1-01 | Browser human acceptance | 4/11/12 | P1 | acceptance form, frontend | running local stack | Human login/project/chat/proposal/responsive/accessibility checklist recorded | medium | no | browser human session |
| M8-P2-01 | Stabilize orchestration timing | 8/11 | P2 | `tests/test_orchestration_service.py`, orchestration manager | reproducible test environment | 20 repeated runs pass without timeout; regression test explains bounded completion | medium | yes | none |
| M11-P2-01 | Fresh supply-chain tools | 11 | P2 | CI/docs/release report | official tool installation | Gitleaks/Trivy/Syft/Locust results captured; critical/high findings resolved or scoped | medium | mostly | administrator install approval |
| M12-P2-01 | Finalize distribution artifacts/license | 1/12 | P2 | `LICENSE`, release manifest, Docker/VSIX pipeline | all P0/P1 gates | License approved; images/VSIX/SBOM/checksums and approval package reviewed | medium | mostly | user/legal approval |
| M10-P3-01 | Cloud Edition AWS staging | 10 | P3 | `deploy/terraform/`, S3/KMS/IAM adapters | explicit account/cost/region authorization | Real staging deploy, HTTPS, backups, restore, monitoring, destroy evidence | large | no | external account and cost approval |

## Recommended Builds 1â€“10

No definitive approved â€œBuild 1â€“10â€ list was found in the repository; existing documents
describe milestones rather than a separate build programme. The following is a non-duplicative
recommended sequence based on the remaining gaps:

| # | Build name | Objective | Existing components used | Missing prerequisites | Must Local 1.0 complete first? | Complexity | Value | Order |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Local release reliability baseline | Stabilize orchestration, health, startup, and deterministic regression | Backend, Compose, queue, health, CI | P0 restore/sandbox evidence | No, but gates must be tracked | medium | high | first |
| 2 | Secure identity and isolation certification | Turn auth/project/user matrix into permanent integration gates | Auth, repositories, memory, execution, plugin events | Live services and seeded fixtures | Yes for release confidence | large | very high | second |
| 3 | Ollama conversation pack | Make local AI a tested first-run experience | AI gateway, Ollama provider, streaming UI/extension | Disk/RAM and small model | Yes | medium | high | third |
| 4 | Memory and knowledge recovery pack | Certify ingestion, pgvector retrieval, citations, deletion, restore | Memory parsers/vector store/Memory Center | Restore drill and test data | Yes | large | high | fourth |
| 5 | Controlled execution certification pack | Prove sandbox limits, cancellation, logs, and approval | Execution policy/runners/VS Code/React | Docker capacity and disposable workspace | Yes | large | very high | fifth |
| 6 | Trusted plugin local pack | Complete local signing, metadata, quarantine, and lifecycle | Plugin manager/catalog/runtime/SDK | Trust-root decision and M9.1 | Yes if plugins enabled | large | high | sixth |
| 7 | Workflow integration pack | Complete authenticated n8n, queue, worker, and LocalStack flows | n8n client, queue, LocalStack, operations UI | n8n workflow fixtures | Yes for advertised integrations | medium | medium | seventh |
| 8 | Operator recovery pack | Finish backup, restore, repair, rollback, and diagnostics | Operations/backups/release scripts | P0 restore evidence | Yes | large | very high | eighth |
| 9 | Human client acceptance pack | Record browser and VS Code workflows/accessibility | Playwright, acceptance forms, extension host | Human testers and stable services | Yes | medium | high | ninth |
| 10 | Distribution and release pack | Produce approved license, images, VSIX, SBOM, checksums, and installer evidence | Release scripts, Dockerfiles, CI, docs | Builds 1â€“9 and clean machine | Yes | large | very high | tenth |

## Final Recommendation

**`RETEST_REQUIRED`**

The repository is not complete for Yani Local Edition 1.0. It is ready for a focused final
remediation programme, not for release approval. This audit did not commit, push, delete
working code, deploy AWS, install unrelated tooling, or download large models.
