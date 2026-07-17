# Yani AI for VS Code

The VS Code client for Yani AI. This package currently provides the extension shell only; product features will be added behind modular boundaries as the project evolves.

## Requirements

- Node.js 24 or newer for development and packaging
- npm 11 or newer
- VS Code 1.96 or newer

## Development

```sh
npm install
npm run build
```

Open this directory in VS Code and press `F5` to launch an Extension Development Host. Run **Yani AI: Show Status** from the Command Palette to verify activation.

Useful commands:

- `npm run typecheck` checks TypeScript without emitting files.
- `npm run lint` runs the strict ESLint rules.
- `npm test` runs the unit tests once.
- `npm run watch` rebuilds the extension when source files change.
- `npm run package` creates the production bundle in `dist/`.

## Structure

```text
src/
├── extension.ts       # VS Code activation and command registration
├── status.ts          # Small presentation helper
└── test/
    └── status.test.ts # Unit test
```

The extension entry point should remain an adapter: it wires VS Code APIs to focused modules instead of accumulating product logic.

## Current command

`Yani AI: Show Status` displays a harmless confirmation that the extension has activated.

## Publishing

The package is intentionally marked private and unlicensed while the repository's publishing identity and license are placeholders. Before publishing, set the final publisher, license, repository metadata, branding, and marketplace assets in `package.json`.
