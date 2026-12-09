# Yani AI

Yani AI is a production-oriented monorepo skeleton for an AI product with a
FastAPI backend, React web client, VS Code extension, and PostgreSQL database.
It establishes boundaries, tooling, deployment foundations, a provider-independent
AI conversation engine, and a professional browser workspace for projects and chat.

## Repository layout

```text
.
|-- backend/                 FastAPI service (Python)
|   `-- src/yani_backend/    Domain, application, infrastructure, presentation
|-- frontend/                React + TypeScript web application
|-- extension/               TypeScript VS Code extension
|-- docs/                    Architecture and development documentation
|-- scripts/                 Repository verification helpers
`-- docker-compose.yml       Local PostgreSQL and application stack
```

The backend follows the clean-architecture dependency rule: outer layers may
depend on inner layers, while the domain remains independent of frameworks and
I/O. The web app and extension use similarly explicit module boundaries.
See [docs/backend-foundation.md](docs/backend-foundation.md) for the database,
auth, error, service, and API-stub contracts.
See [docs/ai-conversation-engine.md](docs/ai-conversation-engine.md) for mock
mode, compatible-provider configuration, persistence, and chat examples.
See [docs/frontend-architecture.md](docs/frontend-architecture.md) for routes,
state ownership, SSE reconciliation, accessibility, and browser security boundaries.
See [docs/vscode-extension.md](docs/vscode-extension.md) for the permission-aware
editor client, context security, structured proposals, native diffs, and recovery.

## Prerequisites

- Python 3.12+
- Node.js 24+ and npm 11+
- Docker with Docker Compose (optional, for the full stack)

## Quick start with Docker

```bash
cp .env.example .env
docker compose up --build
```

On Windows PowerShell, use `Copy-Item .env.example .env` for the first command.
The API is available at <http://localhost:8000>, its OpenAPI UI at
<http://localhost:8000/docs>, and the web app at <http://localhost:3000>.
Compose runs the committed Alembic migrations after PostgreSQL becomes healthy
and before the API starts.

The committed Compose configuration is a development foundation. Change the
example credentials, add production secrets management, and review deployment
settings before using it outside a local environment.

## Run locally

### Backend

```bash
cd backend
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows: .venv\\Scripts\\Activate.ps1
python -m pip install -r requirements-dev.txt
uvicorn yani_backend.bootstrap:create_app --factory --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Copy `frontend/.env.example` to `frontend/.env.local` to override the API URL.
Open <http://localhost:5173/register> to create a local development account. The
dashboard supports project creation and archival; each project workspace supports
persisted conversations, streaming mock responses, proposal review, and history.

### VS Code extension

```bash
cd extension
npm install
npm run build
```

Open the repository in VS Code, select **Run Yani AI Extension**, and press F5
to start an Extension Development Host. Sign in to the local backend, associate
the workspace with a project, and open the Yani AI Activity Bar. Tokens use VS
Code SecretStorage; code is sent only after the configured permission and
context-summary checks. See [extension/README.md](extension/README.md) for context
modes, `.yaniignore`, Workspace Trust, proposal review/apply/revert, and tests.

## Quality checks

Run the cross-platform commands for each package:

```bash
cd backend && python -m pytest && python -m ruff check . && python -m mypy
cd frontend && npm run check
cd extension && npm run build
```

On Windows, `./scripts/verify.ps1` runs the installed checks together. The same
checks run in CI. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development
workflow and [docs/architecture.md](docs/architecture.md) for boundary details.

## Configuration

Configuration comes from environment variables. Safe examples are documented
in `.env.example` and the package-specific example files. Never commit secrets.
The default `AI_PROVIDER=mock` performs no external model requests.

## Controlled execution

Milestone 6 adds structured, approval-gated development execution. Commands are validated and risk-classified before queueing; Docker is preferred, network is disabled by default, output is redacted and streamed, and the local runner is an explicitly enabled reduced-isolation fallback. See [docs/controlled-execution.md](docs/controlled-execution.md) and ADRs 0007–0012 for policy, API examples, limits, cancellation, and troubleshooting.

## Long-term memory and knowledge

Milestone 7 adds an authorization-first Memory Center and Knowledge Library. Only approved memories are durable; ordinary conversation messages are not automatically stored. Markdown, text, source, JSON, YAML, and PDF sources are parsed, chunked, embedded, and retrieved with hybrid keyword/vector ranking and source citations. Configure `YANI_MEMORY_VECTOR_STORE=pgvector` and the `EMBEDDING_*` settings for persistent semantic search, or use the deterministic memory store in tests. See [docs/memory-knowledge.md](docs/memory-knowledge.md).

## Specialist-agent orchestration

Milestone 8 adds a project-scoped Agent Workspace. The orchestrator decomposes
complex requests into a validated task graph, assigns enabled specialists by
capability, runs independent work within bounded concurrency, records typed
outputs, and pauses for explicit review or conflict decisions. See
[docs/agent-orchestration.md](docs/agent-orchestration.md) for lifecycle, API,
security boundaries, and current limitations. Mock specialists are the safe
default for development and tests; configuring the existing AI gateway enables
provider-backed decomposition, specialist results, and reviews. Task results
and ordered events are persisted for replay, while patches and execution plans
still require the existing explicit approval workflows.

## Plugin and capability packs

Milestone 9 adds the core-controlled Plugin Center. Versioned manifests,
package validation, checksum/signature interfaces, compatibility and
dependency checks, permission review, declarative/mock runtimes, capability
registration, health/quarantine, audit records, and safe uninstall are
available through the backend. See [docs/plugin-platform.md](docs/plugin-platform.md)
and the dependency-free [plugin SDK](plugin-sdk/README.md).

### Milestone 9.1 hardening

The `milestone-9-hardening` branch adds production-oriented package trust
checks, signed private catalog metadata, isolated container/WASM adapters,
Redis Streams with a transactional plugin outbox, catalog role checks, Plugin
Center lifecycle controls, and VS Code update selection. Start the local
dependencies with `docker compose up -d`; the backend remains mock-provider
based unless explicitly configured otherwise. Browser smoke tests run with:

```bash
cd frontend
npx playwright install chromium firefox
npm run test:browser
```

The browser suite covers protected-route handling, invalid-login safety,
console/network failures, and desktop/tablet/mobile viewport layout. Full
publisher administration, long-running plugin-runner deployment, and manual
interactive approval workflows remain deployment/QA activities documented in
the final verification report.

## Production cloud deployment and operations

Milestone 10 adds a safe operations foundation. Track A is a single-server
`docker-compose.production.yml` stack with PostgreSQL/pgvector, Redis, API,
frontend, bounded worker and scheduler processes, and a Caddy reverse proxy.
It uses immutable image references, non-root images, internal service networks,
health checks, HTTPS configuration, approval-gated deployment plans, backup and
restore-test contracts, and secret-safe queue/observability adapters. Use
`docker compose -f docker-compose.production.yml config` before starting and
provide all credentials through an external secret mechanism.

Track B templates live under `deploy/k8s` and `deploy/terraform`. They are
validated configuration contracts only; they do not apply to a cloud account.
Production requires a trusted certificate issuer, external object storage,
managed secrets, verified backups, and a separate authorized operator approval.
See [docs/production-operations.md](docs/production-operations.md) and the
[operations runbooks](docs/runbooks/normal-deployment.md).

## Milestone 11 local certification

The quality certification branch adds a threat model, authorization matrix,
prompt-injection and strict-schema regression suite, optional Ollama/n8n/LocalStack
Compose profile, and a reproducible health benchmark. See
[docs/quality/milestone-11-certification-report.md](docs/quality/milestone-11-certification-report.md)
for the evidence and explicitly skipped environment checks. The report is not a
release approval while live persistence, Docker runtime, browser, and dependency
blockers remain open.

## License

The `LICENSE` file is intentionally a placeholder. Select and approve a license
before distributing the project.

## Local Edition 1.0.0

Release packaging and safe Windows diagnostics are documented in
`docs/releases/1.0.0-release-notes.md` and `docs/releases/getting-started.md`.
The release candidate report is
`docs/quality/milestone-12-release-report.md`; it remains `Retest required`
until Docker-backed integration and manual acceptance gates pass.
