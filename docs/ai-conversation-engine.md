# AI conversation engine

Milestone 3 adds provider-independent engineering chat while preserving the
clean-architecture boundaries established by the backend foundation. It does
not modify files, execute terminals, automate browsers, deploy software, or
control machines.

## Request flow

1. An authenticated request identifies an accessible project/conversation.
2. The user message is committed before any provider call.
3. The latest completed messages are loaded up to `YANI_AI_HISTORY_LIMIT`.
4. Only project name, description, requirements, decisions, and technology
   stack are eligible for model context.
5. Common credential patterns are redacted and the prompt is bounded by
   `YANI_AI_CONTEXT_CHAR_LIMIT`.
6. The orchestrator classifies intent and sends a provider-neutral request to
   `ModelGateway`.
7. The selected provider returns or streams text.
8. One assistant message becomes completed, failed, or cancelled. Token counts
   are stored when the provider supplies them.

Controllers remain thin. Application modules own prompt, intent, and lifecycle
policies. Infrastructure modules own SQLAlchemy and provider HTTP details.

## Provider selection

Mock mode is deterministic, offline, and the default for development and tests:

```dotenv
AI_PROVIDER=mock
AI_MODEL=mock-engineer-v1
```

For an OpenAI-compatible chat-completions API:

```dotenv
AI_PROVIDER=openai_compatible
AI_BASE_URL=https://api.openai.com/v1
AI_API_KEY=replace-locally-never-commit
AI_MODEL=your-compatible-model
AI_TIMEOUT_SECONDS=30
AI_MAX_OUTPUT_TOKENS=2048
AI_TEMPERATURE=0.2
```

`AI_PROVIDER=auto` selects `openai_compatible` only when an API key is present;
otherwise it selects mock mode. Base URLs, keys, and model names are never
hard-coded into provider requests or committed credentials. The HTTP adapter
maps authentication, timeout, transport, malformed-response, and streaming
failures to typed application errors.

## Storage

`conversations` belong to projects. `messages` belong to conversations and
store role, content, lifecycle status, provider/model, optional token usage,
and a sanitized error code. `prompt_templates` support versioned system prompts,
and `model_configurations` provide a non-secret model catalog for later
administration. Alembic revision `20260717_0002` owns these changes.

## API examples

All endpoints require a JWT bearer token. First create a conversation:

```bash
curl -X POST http://localhost:8000/api/v1/conversations \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"project_id":"11111111-1111-1111-1111-111111111111","title":"API design"}'
```

Non-streaming chat can use an existing conversation:

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"conversation_id":"22222222-2222-2222-2222-222222222222","content":"Explain idempotency keys"}'
```

Or supply `project_id` instead of `conversation_id` to create a conversation
implicitly. The response includes conversation/message IDs, provider, model,
intent, status, timestamp, and token usage when available.

Streaming uses Server-Sent Events:

```bash
curl -N -X POST http://localhost:8000/api/v1/chat/stream \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"conversation_id":"22222222-2222-2222-2222-222222222222","content":"Compare B-trees and hash indexes"}'
```

The stream emits `start`, repeated `token`, and `complete` events. A sanitized
`error` event replaces completion if an error occurs after streaming begins.
Models are discoverable with authenticated `GET /api/v1/models`.

## Current limitations

- Intent classification is deterministic keyword/rule based.
- The compatible adapter targets the common `/chat/completions` contract; a
  provider with a materially different schema needs its own adapter.
- Prompt templates and model configurations are persisted schema foundations;
  administration endpoints are not implemented yet.
- Token counts depend on provider reporting; mock counts are deterministic word
  approximations.
- Conversation listing/pagination and identity login/refresh remain future work.
- Secret filtering is defense in depth based on common patterns, not a general
  data-loss-prevention system. Projects should not store credentials in context
  fields.
