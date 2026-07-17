# Architecture

## Goals

This repository starts with enforceable module boundaries and replaceable I/O.
It intentionally contains no product business logic. New behavior should enter
through use cases and domain concepts rather than framework handlers.

## System context

```text
React web app -----------+
                         | HTTPS / JSON
VS Code extension -------+------> FastAPI service ------> PostgreSQL
                                   presentation            infrastructure
                                         |                       |
                                         v                       |
                                    application <----------------+
                                         |
                                         v
                                       domain
```

## Backend dependency rule

- `domain`: entities, value objects, and domain rules; imports no outer layer.
- `application`: use cases and ports; may import the domain.
- `infrastructure`: database and external-service adapters implementing ports.
- `presentation`: FastAPI routers, schemas, and dependency wiring.
- `bootstrap`: settings, logging, and application assembly at the outer edge.

Framework models and transport schemas should not leak into domain code. Database
sessions are owned at the request boundary and passed through declared ports.

## Frontend boundaries

- `app`: composition, providers, and global routing.
- `features`: cohesive user-facing capabilities.
- `shared`: reusable UI, configuration, and infrastructure clients.

Feature modules may use `shared`; shared modules must not depend on features.

## Extension boundaries

- The activation module is the composition root.
- Commands contain editor interaction and delegate future behavior to services.
- Core product behavior should remain editor-independent and testable.

## Data and migrations

PostgreSQL is the system of record. SQLAlchemy provides async database access and
Alembic owns schema migrations. Every schema change must include a reversible,
reviewed migration. No domain tables exist in this initial skeleton.

## Deployment notes

The supplied containers use non-root runtime users and multi-stage builds where
applicable. Compose is intended for local development; production deployment
must add managed secrets, TLS, observability, backups, resource policies, and a
reviewed database migration procedure.
