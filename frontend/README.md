# Yani AI Web

Production-oriented React and TypeScript client for the Yani AI engineering workspace. It connects to the FastAPI API for password authentication, project management, persisted conversations, model discovery, and mock or provider-backed chat.

## Requirements

- Node.js 24 or newer and npm 11 or newer
- The Yani API on `http://localhost:8000`
- PostgreSQL and the committed Alembic migrations for a full local workflow

## Development setup

Start PostgreSQL and the backend from the repository root, using the free mock provider:

```bash
docker compose up -d postgres
cd backend
python -m alembic upgrade head
python -m uvicorn yani_backend.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
cd frontend
cp .env.example .env.local
npm ci
npm run dev
```

On PowerShell, use `Copy-Item .env.example .env.local`. Open `http://localhost:5173/register`, create a local account, and then create a project. The default backend configuration selects the deterministic mock provider when no external AI key is present.

## Public environment configuration

Only `VITE_` values intended for the browser belong in frontend environment files.

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `/api/v1` | Public API base path or absolute URL |
| `VITE_APP_NAME` | `Yani AI` | Browser document title |
| `VITE_DEV_API_PROXY_TARGET` | `http://localhost:8000` | Development-only Vite proxy upstream |

The last value configures Vite and is not read by application code. Never put provider keys, JWT signing secrets, database URLs, or passwords in a Vite variable because browser bundles are public.

## Main routes

| Route | Purpose |
| --- | --- |
| `/login`, `/register` | Local account access |
| `/` | Project dashboard |
| `/projects/new` | Validated project setup |
| `/projects/:projectId` | Project overview |
| `/projects/:projectId/chat/:conversationId?` | Engineering conversation workspace |
| `/projects/:projectId/history` | Conversation history |
| `/settings/models` | Server-reported model availability |
| `/settings` | Harmless interface preferences |

Unknown paths render a not-found page. Workspace routes restore and validate the bearer session before rendering, and redirect to login when the session is absent or expired.

## Architecture

`src/app` owns composition, routing, the authenticated shell, and global responsive styles. Vertical modules under `src/features` own authentication, projects, chat, proposals, and settings. `src/shared` contains the centralized transport client, domain-shaped API types, formatting helpers, and reusable UI states.

TanStack Query owns server state and request reconciliation. Small React contexts own authentication and harmless interface preferences. Component state owns forms, stream progress, and temporary proposal UI. The rationale is recorded in [ADR 0002](../docs/adr/0002-frontend-state-management.md), with a deeper design description in [frontend architecture](../docs/frontend-architecture.md).

The centralized client adds the current bearer token in memory, applies safe timeouts and cancellation, parses typed problem responses, intercepts `401` responses, and parses SSE frames. Feature components do not call `fetch` directly. The restoration token is scoped to `sessionStorage`; it is never logged and is removed on logout or an unauthorized response. Provider credentials remain exclusively on the backend.

## Streaming design

The reusable chat hook immediately stages the user and assistant messages, reads ordered `start`, `token`, `complete`, and `error` SSE events, and aborts cleanly when stopped, unmounted, or moved to another conversation. Completion invalidates the message query so temporary content is replaced by the stored backend record. If the streaming route reports that it is unavailable before emitting an event, the hook uses the non-streaming chat route.

AI Markdown is passed through a sanitizing renderer. Raw HTML is not enabled, external links receive safe `target` and `rel` attributes, and code blocks use a limited syntax-highlighter language set with copy controls.

## Quality commands

```bash
npm run lint
npm run typecheck
npm test
npm run build
npm run check
```

Tests mock backend requests and require no paid provider. `npm run build` writes production assets to `dist/`; `npm run preview` serves them locally. The container image serves the SPA with unprivileged nginx on port `8080` and proxies `/api` to the backend service.

## Current limitations

- JWT logout is client-side revocation because refresh-token rotation and a server-side denylist are not implemented.
- Model selection is an interface preference; the backend remains authoritative and does not yet accept a per-conversation model override.
- Proposal decisions are persisted as conversation messages; a dedicated decision ledger is not available yet.
- Message history is revealed incrementally in the UI, but the backend does not expose cursor pagination.
- Project tasks are shown as unavailable until a functional task API replaces the existing placeholder.
- This milestone deliberately provides no terminal, file-editing, browser-control, deployment, or machine-control capability.
