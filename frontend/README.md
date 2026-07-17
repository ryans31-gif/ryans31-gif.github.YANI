# Yani AI Web

React and TypeScript web client for Yani AI. This package is intentionally a thin application shell: it establishes module boundaries, environment handling, API infrastructure, tests, and production serving without adding product business logic.

## Requirements

- Node.js 24 or newer
- npm 11 or newer
- A Yani AI API available at `http://localhost:8000` for the health indicator

## Start locally

```bash
cp .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:5173`. The development server proxies `/api/*` to `VITE_DEV_API_PROXY_TARGET`, which defaults to `http://localhost:8000`.

After the first install creates `package-lock.json`, use `npm ci` for reproducible installs in CI and on other machines.

## Quality commands

```bash
npm run typecheck
npm run lint
npm test
npm run build
npm run preview
```

`npm run build` creates the deployable static application in `dist/`.

## Module layout

```text
src/
├── app/                    # Application composition and global styling
├── features/               # Vertical, product-facing feature modules
│   └── system-status/      # Example infrastructure/health feature
├── shared/                 # Reusable technical building blocks
│   ├── api/                # Transport concerns
│   └── config/             # Typed application configuration
├── test/                   # Test environment setup
└── main.tsx                # Browser entry point
```

Features may import from `shared`, while `shared` must remain independent of features. Other modules should consume a feature through its `index.ts` public API. Add domain rules to their owning feature rather than to `App.tsx` or the shared HTTP client.

## Environment variables

Only variables prefixed with `VITE_` are available in browser code.

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `/api/v1` | Browser-visible API base path or URL |
| `VITE_APP_NAME` | `Yani AI` | Browser title used by the application shell |
| `VITE_DEV_API_PROXY_TARGET` | `http://localhost:8000` | Vite-only upstream target for `/api` requests |

Do not store secrets in Vite environment variables; they are embedded in the browser bundle.

## Container

The multi-stage image compiles the application and serves it with unprivileged nginx on port `8080`.

```bash
docker build -t yani-ai-web .
docker run --rm --add-host backend:host-gateway -p 8080:8080 yani-ai-web
```

The nginx configuration serves the single-page application, exposes `/healthz` for container health checks, and proxies `/api/*` to `backend:8000`. The standalone command therefore requires an API listening on the host's port `8000`; use the root Docker Compose configuration for the normal integrated stack.
