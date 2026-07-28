# Yani AI for Visual Studio Code

Yani AI is a permission-aware engineering assistant for VS Code. It connects to
the existing Yani AI backend for authenticated project conversations, streamed
mock or configured-model responses, selected-code questions, diagnostics, and
approval-gated workspace change proposals.

The extension never calls a model provider directly. It does not contain
provider API keys, execute terminal commands, deploy software, control the
operating system, or read outside the active workspace.

## Requirements and installation

- Node.js 24 or newer and npm 11 or newer for development
- VS Code 1.96 or newer
- A running Yani AI backend; mock mode requires no paid API key

Install dependencies and create the production extension bundle:

```sh
cd extension
npm install
npm run build
```

Open the monorepo in VS Code, choose **Run Yani AI Extension** in the Run and
Debug view, and press F5. The repository task builds the bundle before opening
the Extension Development Host. The Activity Bar then contains Chat, Project
Context, Conversations, Proposed Changes, and Permissions views.

The publishing identity and repository license are still placeholders, so a
marketplace VSIX is intentionally not produced. `npm run package` creates the
production `dist/extension.js` bundle used by the development host.

## Connecting and authenticating

1. Start PostgreSQL and the FastAPI backend using the root documentation.
2. Keep `AI_PROVIDER=mock` for offline development.
3. Set `yani.apiBaseUrl` only if the API is not at
   `http://localhost:8000/api/v1`.
4. Run **Yani AI: Sign In** and enter a backend account email and password.

Access and future refresh tokens are stored only in VS Code `SecretStorage`.
They are never placed in workspace state, settings, logs, webview state, or the
repository. The current backend does not issue refresh tokens; when a JWT
expires, the extension clears it and asks the user to sign in again. The client
will use refresh rotation when the backend begins returning refresh tokens.

## Project association and conversations

Run **Yani AI: Select Project** to associate the current workspace with an
existing backend project, or **Yani AI: Create Project** to create one. The
non-secret project identifier is stored in workspace state and may be changed at
any time. The views show the project name, status, technology stack, decisions,
and persisted conversations.

The chat view supports new and existing conversations, persisted messages,
Markdown and code blocks, streamed responses, cancellation, retry, safe model
metadata, suggested follow-ups, and proposal decision cards. Assistant content
is escaped by an allowlisted Markdown renderer. The webview uses a nonce-bound,
`default-src 'none'` Content Security Policy and accepts only validated message
shapes.

## Context modes

Configure `yani.defaultContextMode` as one of:

- `selection`: selected code plus a few nearby lines and overlapping diagnostics.
- `currentFile`: the active text document.
- `relevant`: a bounded set of workspace files, always summarized before send.
- `custom`: only files explicitly added with **Add File to Context**.

Before code is sent, Yani shows the mode, included and excluded files,
approximate character count, and detected secret categories. No mode
automatically transmits the complete workspace. Set `yani.maxContextFiles` and
`yani.maxFileSize` to tighten the limits.

Context collection combines `.gitignore`, `.yaniignore`, user exclusions, hard
built-in sensitive paths, binary/size checks, and content-based secret
detection. Built-in exclusions cannot be negated by an ignore file. Suspected
secret values are redacted and never shown in logs or notifications.

Example `.yaniignore`:

```gitignore
# Generated clients and local research notes
generated/**
notes/private/**

# Large fixtures not useful for engineering context
tests/fixtures/**
```

`.env*`, credential files, private keys, certificate keys, dependencies, virtual
environments, Git internals, builds, coverage, binaries, and database dumps are
excluded independently of this file.

## Selected code and diagnostics

Editor context menus expose explain, possible-bug, improvement, refactor,
documentation, tests, and custom-question actions. Selected-code requests send
the language, workspace-relative path, selected text, minimal nearby context,
and relevant VS Code diagnostics after permission and context confirmation.

**Explain Diagnostic** distinguishes the diagnostic source and severity from
AI-inferred possibilities. It can explain evidence, propose a fix, list likely
root causes, or create a debugging plan; model guesses are never labeled as
compiler results.

## Permissions and Workspace Trust

The Permissions view reflects live settings for reading selection/active/workspace
files, sending code, creating proposals, and updating/creating/renaming/deleting
files. Every permission is `allow`, `ask`, or `deny`. File deletion defaults to
`deny`; other sensitive operations default to `ask`.

In an untrusted workspace, Yani permits text-only chat but disables context
collection and all file modifications. It displays a Restricted Mode notice and
does not attempt to bypass Workspace Trust. **Stop All Operations** aborts API
requests and streaming, invalidates pending operations, and clears temporary
proposal/preview state.

## Structured change proposal workflow

1. A proposal-producing action asks the backend for a strict JSON proposal.
2. The extension rejects malformed JSON, unsupported operations, absolute paths,
   parent traversal, out-of-bounds ranges, duplicate operations, dirty files,
   version/content conflicts, and paths outside the active workspace.
3. **Review Proposed Changes** opens native VS Code diffs backed by virtual
   documents. Previewing never writes temporary content into the workspace.
4. **Approve** records the decision but still does not modify files.
5. **Apply Approved Changes** revalidates everything, checks trust and live
   permissions, shows the final file count, and separately confirms rename and
   deletion operations.
6. VS Code applies the approved create/update/rename/delete operations as one
   workspace edit where practical. Failures are reported rather than hidden.
7. A bounded local snapshot record enables **Revert Last Change** or restoration
   of one unchanged file from history. Git remains the recommended permanent
   history and Yani never commits automatically.

Modify sends instructions back into the conversation. Reject records rejection
without changing files. Discuss returns to chat without applying anything.

## Development and tests

```sh
npm run format
npm run format:check
npm run lint
npm run typecheck
npm test
npm run package
npm run test:integration
```

Unit tests use mocked backend/workspace adapters and require no paid provider.
`test:integration` bundles the extension, downloads or reuses the official VS
Code test host, activates Yani in an Extension Development Host, verifies every
command registration, and exercises Stop All Operations.

## Controlled execution

The Execution activity-bar view creates typed plans for tests, lint, type checks,
and builds. It shows the executable, arguments, working directory, expected
changes, risk, network requirement, timeout, and runner before approval. The
extension calls only the backend execution API; command handlers never spawn
workspace processes directly. Approve queues a backend job, output is consumed
as ordered SSE, Cancel Execution cancels the job, and Stop All Operations aborts
active requests and streaming. Docker is preferred, mock mode is suitable for
offline development, and the backend reports reduced-isolation local execution
when it is explicitly enabled. See `../docs/controlled-execution.md` for the
security policy and API contract.

## Remote, virtual, and web limitations

Workspace reads and edits use VS Code URI and workspace APIs, so supported
remote and writable virtual file systems work without local-path assumptions.
Read-only providers keep chat available and disable changes. The current bundle
targets the Node extension host and does not publish a browser entry point, so
web-only VS Code hosts expose only the documented unsupported state. Native diff
behavior depends on the remote/virtual provider implementing text documents and
workspace edits.

Current limitations:

- The backend currently returns no refresh token.
- Structured proposals use full-content or explicit text-range operations; raw
  unified diff ingestion is deliberately not accepted.
- Change history is intentionally small and local, not source control.
- No terminal, deployment, browser automation, or machine-control capability is
  included.
- Marketplace packaging awaits an approved publisher identity and license.

## Agent Team

The Agent Team, Active Tasks, Reviews, Conflicts, Agent Activity, and Unified
Proposal views connect to the backend orchestration service. `Start Specialist
Agent Team` creates a proposal-mode task plan; review and approval are explicit,
and pause/resume/cancel/retry/reassign/conflict actions call authenticated API
routes. The extension never starts an agent process or shell command itself.
All patches and execution plans continue through the existing approval and
permission services. The extension consumes the authenticated orchestration
SSE stream and can reconnect to persisted event history. Deterministic mock
specialists remain the offline default; a configured gateway can provide
provider-backed decomposition, results, and reviews.

## Plugin Center

The Plugins view uses the backend plugin manager to list, enable, disable, and
uninstall installed capability packs. Package validation, permission review,
trust, signatures, health, and quarantine remain backend-controlled. The
extension never activates plugin code in its own host.

## Memory and knowledge

The Project Memory and Knowledge Documents views expose approved records and explicitly indexed sources. `yani.rememberDecision`, `yani.searchProjectMemory`, `yani.forgetMemory`, `yani.indexCurrentFile`, and `yani.disableProjectMemory` use the typed backend client. Indexing requires sign-in, project association, Workspace Trust, and the configured read permission; the extension never scans the entire workspace automatically.
