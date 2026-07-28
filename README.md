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

## License

The `LICENSE` file is intentionally a placeholder. Select and approve a license
before distributing the project.
