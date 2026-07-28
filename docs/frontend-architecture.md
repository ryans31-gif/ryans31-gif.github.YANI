# Frontend architecture

## Purpose and boundaries

The Yani AI web client is a responsive engineering workspace over the existing FastAPI contracts. It owns presentation, transient interaction state, and public client configuration. Authorization, persistence, project access rules, provider selection, prompt construction, and model credentials remain backend responsibilities.

```text
Browser route
  -> feature page/component
    -> feature API adapter or reusable streaming hook
      -> centralized typed HTTP/SSE client
        -> /api/v1 FastAPI routes
          -> application services and PostgreSQL
```

## Module layout

- `app/`: provider composition, lazy routes, authenticated application shell, not-found handling, and global responsive styles.
- `features/auth/`: login, registration, logout, bearer restoration, and protected-route behavior.
- `features/projects/`: dashboard, project creation, overview, history, and typed project API calls.
- `features/chat/`: three-area workspace, conversation lifecycle, SSE state machine, persistence reconciliation, rename, and incremental history display.
- `features/proposals/`: reusable proposal review with approve, modify, reject, and discuss decisions recorded through chat.
- `features/settings/`: model discovery and harmless local interface preferences.
- `shared/api/`: the only raw-fetch boundary, including authorization, cancellation, timeouts, problem responses, and SSE parsing.
- `shared/types/`: TypeScript representations of backend transport schemas.
- `shared/ui/`: loading, empty, error, Markdown, and code presentation.

Routes are lazy-loaded so the initial application shell does not eagerly include the Markdown and syntax-highlighting path.

## State ownership

TanStack Query caches server-owned projects, conversations, messages, and model metadata. The auth context owns only the current principal and access-token lifecycle. The settings context persists non-secret presentation preferences such as theme, streaming preference, panel visibility, response detail, and selected model label. Forms and active stream buffers stay local to their feature.

This separation avoids copying server records into a global store and makes invalidation explicit after mutations. See [ADR 0002](adr/0002-frontend-state-management.md).

## Authentication and transport safety

The API client keeps the active bearer value in module memory and restores it from session-scoped storage on a new tab load. Every restored token is validated through `/auth/session`. A `401` clears both copies, and route protection redirects to login. Tokens, provider credentials, environment secrets, and full private prompts are never logged.

Requests support `AbortSignal`, configurable timeouts, JSON or form bodies, and typed safe errors. The development server proxies `/api` to avoid a different browser contract from the container nginx proxy.

## Streaming lifecycle

The streaming hook implements these visible states:

```text
idle -> connecting -> streaming -> completed -> waiting for approval
                    \-> failed -> retry
                    \-> cancelled
```

Each request receives an `AbortController` and a generation number. An old generation cannot update state after the user stops it, switches conversations, or unmounts the page. Tokens append in arrival order. Completion invalidates the selected conversation message query, then removes the temporary messages only after persisted data is fetched. Unsupported streaming falls back to `/chat` before any SSE event is accepted.

## Accessibility and responsive behavior

Pages use landmark elements, ordered headings, real labels, live status regions, keyboard-operable controls, visible focus outlines, and non-color status text. The proposal modification editor remains inline and labelled, avoiding an unnecessary modal. The desktop chat uses project navigation, conversation, and context areas. Tablet widths hide context and allow reopening it; mobile focuses on the central conversation and uses the application bottom navigation. Code blocks are intentionally horizontally scrollable, while other layouts prevent page overflow.

## Test strategy

Vitest and React Testing Library exercise user-observable behavior with mocked API responses: authentication, protected routes, project loading/creation, conversation selection, non-streaming and streaming chat, cancellation, retry, proposal decisions, model selection, sanitization, and loading/empty states. Backend tests independently cover the functional auth/project contracts and conversation persistence. A manual browser smoke test validates the integrated mock-provider flow.
