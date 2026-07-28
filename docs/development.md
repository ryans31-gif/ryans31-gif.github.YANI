# Development guide

## Adding backend behavior

1. Model concepts in `domain` only when they contain actual domain meaning.
2. Define a use case and required ports in `application`.
3. Implement external adapters in `infrastructure`.
4. Expose the use case through `presentation` and wire it at the composition root.
5. Test each boundary at the narrowest useful level.

## Adding frontend behavior

Create a feature module with its own components, hooks, API mapping, and tests.
Promote code to `shared` only after it is genuinely reused and contains no
feature-specific assumptions.

For a complete local web workflow, start PostgreSQL, run `python -m alembic
upgrade head` from `backend`, start the API with the default mock provider, and
then run `npm run dev` from `frontend`. Browser requests use `/api/v1` and Vite
proxies them to `VITE_DEV_API_PROXY_TARGET` (default `http://localhost:8000`).
Run `npm run lint`, `npm run typecheck`, `npm test`, and `npm run build` before
hand-off. See `frontend/README.md` and `docs/frontend-architecture.md` for the
route map, public environment values, and streaming behavior.

## Adding extension behavior

Register commands and subscriptions from the activation composition root. Keep
VS Code API calls at the edge so future application services can be tested
without an Extension Development Host.

## Database changes

Create and review an Alembic revision, test upgrades and downgrades, and never
edit an already-deployed migration. Application startup does not auto-create
production tables.

## Authentication changes

Keep token claims and password contracts in `application`; JWT and hashing
libraries belong in `infrastructure`. Never issue tokens until credentials have
been verified through an application service and user repository. Production
configuration rejects the committed development JWT secret.
