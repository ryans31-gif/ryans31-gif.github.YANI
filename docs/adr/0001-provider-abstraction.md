# ADR 0001: Provider-independent model gateway

- Status: Accepted
- Date: 2026-07-17

## Context

Yani AI must support local development without paid credentials and allow model
providers to change without rewriting conversation, persistence, or HTTP code.
Provider APIs differ in authentication, payload details, error shapes,
streaming, model discovery, and token accounting. Calling one provider directly
from controllers would spread those differences across the service and make
tests network-dependent.

## Decision

Application code depends on an `AIProvider` contract with `generate`, `stream`,
`health_check`, and `list_models`. All requests pass through `ModelGateway`,
which applies common model and generation settings. Infrastructure supplies a
deterministic mock adapter and an async OpenAI-compatible HTTP adapter. The
bootstrap composition root selects one adapter from environment configuration.

Provider credentials are read as secret settings and passed only to the
infrastructure adapter. They are not stored in model-configuration records,
logs, prompts, errors, or API responses.

## Consequences

- Conversation behavior and tests are independent of a paid API.
- Adding a provider requires one isolated adapter instead of controller changes.
- Provider-specific capabilities must be expressed through the common contract
  or an explicit future capability extension.
- The abstraction adds a small translation layer and cannot erase every
  semantic difference between models; adapter tests and conservative defaults
  are therefore required.
