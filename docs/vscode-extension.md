# VS Code extension architecture

The extension is an outer client of the Yani AI API. Model requests remain
behind the backend gateway, while the extension owns editor-specific trust,
context, permission, diff, and workspace-edit concerns.

```text
commands + views
      |
      v
chat session ---- typed API client ---- FastAPI ---- model gateway
      |
      +---- context collector ---- ignore + secret controls
      |
      +---- proposal parser ---- validator ---- virtual diff
                                     |
                              explicit approval
                                     |
                              VS Code WorkspaceEdit
                                     |
                              bounded undo record
```

## Boundaries

- `api`: authentication headers, typed JSON, SSE parsing, timeouts, transient
  retries, and cancellation.
- `auth`: SecretStorage-backed session lifecycle and optional refresh.
- `context`: bounded selection/file/project/custom collection, ignore rules, and
  secret redaction.
- `permissions`: allow/ask/deny decisions independent of command handlers.
- `proposals`: strict schema parsing, path/range/content validation, virtual diff
  construction, approval-gated application, and recovery records.
- `ui`: CSP-restricted webview, safe Markdown rendering, Activity Bar trees, and
  status display.
- `commands`: thin VS Code interaction and orchestration.

The extension never treats model output as an edit instruction until it parses
as a proposal and passes live workspace validation. Approval state and write
permission are separate gates. Stop All Operations invalidates pending work, so
a prompt dismissed after cancellation cannot resume an earlier apply flow.

For setup, settings, `.yaniignore`, testing, and limitations, see
[`extension/README.md`](../extension/README.md).
