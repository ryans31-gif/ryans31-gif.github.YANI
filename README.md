# Yani AI

Yani AI is a production-oriented monorepo skeleton for an AI product with a
FastAPI backend, React web client, VS Code extension, and PostgreSQL database.
It establishes boundaries, tooling, and deployment foundations without adding
product business logic.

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

### VS Code extension

```bash
cd extension
npm install
npm run build
```

Open the repository in VS Code, select **Run Yani AI Extension**, and press F5
to start an Extension Development Host. Run **Yani AI: Show Status** from the
Command Palette.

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

## License

The `LICENSE` file is intentionally a placeholder. Select and approve a license
before distributing the project.
