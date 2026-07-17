# Yani AI backend

Production-oriented FastAPI skeleton for Yani AI. It uses a `src` package layout,
clean-architecture boundaries, async SQLAlchemy, PostgreSQL, and Alembic. The project
contains only operational scaffolding; domain and product behavior are intentionally empty.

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

API documentation is enabled by default for local development. Set
`YANI_DOCS_ENABLED=false` in production.

## Database migrations

```bash
alembic upgrade head
alembic revision --autogenerate -m "describe change"
```

Add SQLAlchemy models under `infrastructure/database/models/` and import them from that
package before generating a migration so their metadata is registered.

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
