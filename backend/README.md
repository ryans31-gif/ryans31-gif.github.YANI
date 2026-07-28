# Yani AI backend

Production-oriented FastAPI skeleton for Yani AI. It uses a `src` package layout,
clean-architecture boundaries, async SQLAlchemy, PostgreSQL, and Alembic. The project
now includes the first provider-independent, durable AI conversation engine.
The detailed boundary contract is documented in
[`../docs/backend-foundation.md`](../docs/backend-foundation.md).
The AI workflow is documented in
[`../docs/ai-conversation-engine.md`](../docs/ai-conversation-engine.md).

## Architecture

```text
src/yani_backend/
├── bootstrap/       # Composition root; wires concrete adapters together
├── domain/          # Framework-free entities and value objects
├── application/     # Use cases and ports owned by the application
├── infrastructure/  # Configuration and external adapters (PostgreSQL)
└── presentation/    # FastAPI routes, dependencies, and HTTP schemas
```

Dependencies point inward: presentation and infrastructure may depend on application and
domain contracts, while domain code must not import framework or persistence code. Only the
`bootstrap` package may join concrete infrastructure to presentation adapters.

## Local setup

Python 3.12 or newer and PostgreSQL are required.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Copy `.env.example` to `.env`, adjust the PostgreSQL URL, then run:

```bash
uvicorn yani_backend.bootstrap:create_app --factory --reload
```

The service is available at <http://localhost:8000>. Operational endpoints are:

- `GET /api/v1/health` — stable service-health contract used by clients and containers
- `GET /api/v1/health/live` — process liveness (does not access PostgreSQL)
- `GET /api/v1/health/ready` — readiness (executes `SELECT 1` against PostgreSQL)
- `GET /docs` — interactive API documentation when `YANI_DOCS_ENABLED=true`

The application can start without PostgreSQL; readiness reports `503` until the database is
reachable.

Authentication and resource contracts are also exposed under `/api/v1`. A
validated JWT can access `GET /auth/session` and the project/conversation/chat
APIs. Local development accounts can be created with `POST /auth/register` and
authenticated with the OAuth2 password-form `POST /auth/token`; credentials are
hashed through the application password port and are never returned.
Login, refresh, logout, and unrelated CRUD resource operations remain typed
`501` contracts.

## AI conversation engine

All model traffic passes through `ModelGateway`; controllers and services never
call provider APIs directly. With the example environment, `AI_PROVIDER=mock`
selects a deterministic offline provider, so chat and tests require no paid API.

To use an OpenAI-compatible service, set:

```dotenv
AI_PROVIDER=openai_compatible
AI_BASE_URL=https://api.openai.com/v1
AI_API_KEY=replace-locally-never-commit
AI_MODEL=your-compatible-model
AI_TIMEOUT_SECONDS=30
AI_MAX_OUTPUT_TOKENS=2048
AI_TEMPERATURE=0.2
```

`AI_PROVIDER=auto` chooses the compatible provider when `AI_API_KEY` is present
and otherwise chooses mock mode. History is bounded by
`YANI_AI_HISTORY_LIMIT`; safe project fields and history are redacted before
they enter the bounded prompt. User messages are committed before generation,
and assistant messages record pending, completed, failed, or cancelled state.

See the detailed guide for authenticated request and SSE examples, storage
behavior, and current limitations.

API documentation is enabled by default for local development. Set
`YANI_DOCS_ENABLED=false` in production.

## Controlled execution

Execution plans and jobs are persisted by revision `20260719_0004`. Use
`YANI_EXECUTION_RUNNER=mock` for offline development and tests. Docker is the
preferred runner; `YANI_EXECUTION_LOCAL_ENABLED=false` keeps reduced-isolation
host execution disabled. Plans are validated, risk-classified, explicitly
approved, and streamed through `/api/v1/execution`. See
`../docs/controlled-execution.md` for request examples and security limits.

## Memory and knowledge

The memory service applies policy and secret filtering before persistence, keeps project and user boundaries mandatory, and exposes provider-neutral embedding/vector ports. Start the pgvector development database with `docker compose up -d database`, then run `alembic upgrade head`. Deterministic mock embeddings are used by tests. See `../docs/memory-knowledge.md` and the `/api/v1/memory` and `/api/v1/knowledge` routes.

Every response includes `X-Request-ID`, and error responses use
`application/problem+json`. Set `YANI_LOG_FORMAT=json` for correlated structured
logs. Replace `YANI_JWT_SECRET_KEY` with at least 32 random characters before
setting `YANI_APP_ENV=production`.

## Database migrations

```bash
alembic upgrade head
alembic revision --autogenerate -m "describe change"
```

Add SQLAlchemy models under `infrastructure/database/models/` and import them from that
package before generating a migration so their metadata is registered.
The initial revision creates users, projects, conversations, tasks, roles,
permissions, and their membership/RBAC joins. Revision `20260717_0002` adds
messages, prompt templates, model configurations, and safe project-context
fields. Revisions `20260728_0005` and `20260728_0006` add policy-controlled memory,
knowledge chunks, retrieval telemetry, and dimension-flexible pgvector storage.

## Specialist-agent orchestration

The orchestration manager persists agent definitions, runs, task graphs,
results, conflicts, messages, and file-ownership records. `POST
/api/v1/orchestrations` creates a reviewable plan; `/approve`, `/pause`,
`/resume`, `/cancel`, task retry/reassignment, conflict resolution, and the
ordered event stream complete the lifecycle. Agent assignments are capability
based and all model traffic remains behind the existing gateway. Specialists
cannot grant permissions, apply proposals, or execute commands. See
`../docs/agent-orchestration.md`.

## Plugin platform

The plugin manager validates package manifests and archive paths, verifies
checksums/signatures through pluggable interfaces, checks compatibility and
dependencies, reviews permissions, registers capabilities, and runs validated
declarative or isolated mock/process runtimes. Plugin failures are health
checked and can be quarantined. See `../docs/plugin-platform.md` and the
`/api/v1/plugins` routes. Plugins never receive direct database sessions or
core permission grants.

## Quality checks

```bash
ruff check .
ruff format --check .
mypy
pytest
```

## Container image

From this directory:

```bash
docker build -t yani-backend .
docker run --rm -p 8000:8000 --env-file .env yani-backend
```
