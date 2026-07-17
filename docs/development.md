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

## Adding extension behavior

Register commands and subscriptions from the activation composition root. Keep
VS Code API calls at the edge so future application services can be tested
without an Extension Development Host.

## Database changes

Create and review an Alembic revision, test upgrades and downgrades, and never
edit an already-deployed migration. Application startup does not auto-create
production tables.
