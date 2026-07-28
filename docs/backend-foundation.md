# Backend foundation

This document records the Milestone 2 service foundation. Milestone 3 extends
it without changing these boundaries; see `ai-conversation-engine.md` for the
AI, prompt, provider, message, and conversation behavior.

## Module boundaries

```text
backend/src/yani_backend/
|-- domain/                 Framework-free lifecycle enums
|-- application/
|   |-- context.py          Request correlation context
|   |-- errors.py           Typed application failures
|   |-- security.py         Auth principals and validated claims
|   |-- ports/              Database, repository, token, and password contracts
|   `-- services/           Readiness and generic resource orchestration
|-- infrastructure/
|   |-- config.py           Typed YANI_* environment configuration
|   |-- logging.py          Correlated text/JSON logging
|   |-- database/           Async SQLAlchemy engine and ORM models
|   `-- security/           PyJWT and Argon2 adapters
|-- presentation/api/
|   |-- middleware/         Request-ID middleware
|   |-- routers/            Health, auth, and resource HTTP contracts
|   |-- schemas/            Transport-only request/response models
|   `-- errors.py           Problem Details exception translation
`-- bootstrap/              The only concrete dependency wiring point
```

Dependencies point inward. Domain and application modules import neither
FastAPI nor SQLAlchemy. The bootstrap layer supplies concrete infrastructure to
presentation adapters.

## PostgreSQL schema

All entities use application-generated UUID primary keys and timezone-aware
creation/update timestamps.

| Model | Foundation fields and relationships |
| --- | --- |
| User | Unique email, optional password hash/display name, active/superuser flags, roles, projects |
| Project | Owner, members, name/description, conversations, tasks |
| Conversation | Project, optional creator, title, active/archived status |
| Task | Project, optional conversation/creator/assignee, status, priority, dates |
| Role | Unique name, system flag, users, permissions |
| Permission | Unique capability code, roles |

Association tables are `user_roles`, `role_permissions`, and
`project_members`. The initial reversible Alembic revision is
`20260717_0001_initial_schema.py`. Application startup never creates or mutates
the schema implicitly.

## Authentication scaffold

- Access tokens are HS256 JWTs with required `sub`, `iss`, `aud`, `iat`, `exp`,
  `jti`, `roles`, and `permissions` claims.
- Validation uses a fixed algorithm allowlist and strict issuer/audience checks.
- Passwords use pwdlib's recommended Argon2 hasher.
- `GET /api/v1/auth/session` validates a bearer token and returns its trusted
  principal and grants.
- Login, refresh, and revocation remain typed `501 Not Implemented` contracts
  until user repositories and identity workflows are intentionally added.
- Production startup rejects the default or a short JWT signing secret.

## HTTP foundation

Every response receives `X-Request-ID`. Safe caller-provided IDs are preserved;
invalid or missing values are replaced. Expected application failures,
validation failures, HTTP errors, and unexpected exceptions use an
`application/problem+json` shape with a stable code and request ID.

CRUD-shaped routes exist for `/users`, `/projects`, `/tasks`,
`/roles`, and `/permissions`. They deliberately return typed `501` responses
until repositories and resource-specific use cases are implemented. This makes
the intended API surface visible without embedding placeholder business
behavior.
Conversation creation, lookup, message listing, and chat are implemented in
Milestone 3. The legacy conversation-list endpoint remains a typed placeholder
until pagination semantics are specified.

## Operational contracts

- `GET /api/v1/health` and `/health/live`: process liveness, no database access.
- `GET /api/v1/health/ready`: executes `SELECT 1`; returns `503` when PostgreSQL
  cannot accept work.
- Alembic owns all schema upgrades/downgrades.
- Logging supports correlated `text` and newline-delimited `json` output.

## Required validation

```bash
cd backend
python -m ruff check .
python -m ruff format --check .
python -m mypy
python -m pytest
alembic upgrade head
alembic current
```

The migration commands require `YANI_DATABASE_URL` to point at PostgreSQL.
