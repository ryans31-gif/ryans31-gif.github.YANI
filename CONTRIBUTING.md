# Contributing

## Development workflow

1. Create a focused branch from `main`.
2. Keep domain and application code independent of web, database, and editor
   frameworks.
3. Add tests with every behavior change.
4. Run the package checks described in the root README.
5. Keep commits small and explain architectural decisions in `docs/`.

## Conventions

- Python is formatted and linted with Ruff and type-checked with mypy.
- TypeScript is compiled in strict mode and linted with ESLint.
- Runtime configuration belongs in environment variables, never source files.
- Dependencies should point inward. Infrastructure implements ports declared by
  the application or domain layers.

## Pull requests

Pull requests should describe the intent, validation performed, configuration
changes, and any migration or deployment considerations. Do not combine product
behavior with unrelated repository-wide refactors.
