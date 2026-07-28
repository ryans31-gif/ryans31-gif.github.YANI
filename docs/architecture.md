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
                                         |                  |          |
                                         v                  |          v
                                    application <-----------+   AI providers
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
- Commands contain editor interaction and delegate behavior to focused services.
- A centralized API client owns auth headers, cancellation, SSE, timeouts, and
  transient retry behavior.
- Context, permissions, proposals, preview, application, and recovery are
  separate modules with editor-independent cores.
- Model output is inert until a structured proposal passes live path, range,
  document-state, trust, and permission validation.
- Workspace reads and writes use VS Code URI and WorkspaceEdit APIs for remote
  and virtual compatibility.

## Data and migrations

PostgreSQL is the system of record. SQLAlchemy provides async database access and
Alembic owns schema migrations. Every schema change must include a reversible,
reviewed migration. The foundation schema contains users, projects,
conversations, tasks, roles, permissions, and their membership/RBAC joins.
The AI extension adds messages, prompt templates, model configurations, and
allowlisted project-context fields through revision `20260717_0002`.

Conversation controllers delegate to an application orchestrator. The
orchestrator authorizes project access, persists the user message, builds a
redacted bounded prompt, and calls only `ModelGateway`. Concrete mock and
OpenAI-compatible HTTP providers live in infrastructure. This keeps provider
payloads and credentials out of application and presentation code.

JWT signing and Argon2 password hashing are infrastructure adapters behind
application-owned security ports. FastAPI dependencies validate bearer tokens,
while credential verification and refresh-token orchestration remain explicit
API stubs until identity workflows are implemented.

## Deployment notes

The supplied containers use non-root runtime users and multi-stage builds where
applicable. Compose is intended for local development; production deployment
must add managed secrets, TLS, observability, backups, resource policies, and a
reviewed database migration procedure.

## Controlled execution boundary

Execution is a separate application boundary: planner, validator, risk policy,
permission grants, manager, output broker, cancellation registry, and runners
are isolated from ordinary chat controllers. Only structured commands can reach
a runner, and only explicitly approved plans can be queued. See
`controlled-execution.md` and ADRs 0007–0012.
