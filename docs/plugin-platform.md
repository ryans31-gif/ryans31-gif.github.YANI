# Plugin and capability-pack platform

Milestone 9 adds a backend-controlled plugin lifecycle. A package is parsed
and validated before it can be previewed. The preview reports identity,
publisher, trust, signature state, compatibility, dependencies, conflicts,
permissions, and rollback expectations. Installation is explicit and all
permission decisions remain owned by Yani AI.

Declarative plugins are preferred: prompts, schemas, parser definitions, agent
metadata, and UI metadata are validated data and never imported as code.
Executable plugins use an isolated runtime. The container adapter delegates
Docker operations to `runtime.runner_worker` and applies a read-only root,
non-root UID, dropped capabilities, `no-new-privileges`, no network, bounded
CPU/memory/PIDs/output, timeout, cancellation, and cleanup. The Wasmtime
adapter uses a versioned host ABI, fuel, store limits, and no WASI linker by
default. If the required isolated runtime is unavailable, activation fails
closed; the core does not silently fall back to a process runtime.

Installed plugin records, permission grants, capabilities, health checks, and
safe audit events are user-scoped. Capability collisions, incompatible
packages, invalid signatures, forbidden permissions, dependency cycles, and
integrity failures block installation. Repeated failures quarantine a plugin,
disable its capabilities, and retain evidence for review.

The React Plugin Center and VS Code Plugins view call the backend manager; they
do not activate plugins independently. The dependency-free `plugin-sdk`
provides `init`, `validate`, `test`, `package`, and `inspect` commands.

## Current limitations

The private catalog is intentionally deployment-scoped: provide an Ed25519
catalog key (or KMS adapter) through `PLUGIN_CATALOG_PRIVATE_KEY` and configure
OIDC publisher trust with `PLUGIN_TRUSTED_OIDC_ISSUER` and
`PLUGIN_TRUSTED_IDENTITY_SUBJECT`. The verifier persists package and manifest
digests and rejects revoked identities; unsigned packages are accepted only in
explicit local-development mode. Catalog publication and yanking require
`plugin_publisher`/`admin` roles.

Production event delivery uses Redis Streams and a transactional
`plugin_event_outbox` table. Events are versioned, minimal, user/project
scoped, acknowledged explicitly, and can be dead-lettered after bounded
retries. Keep Redis on a private network and configure `PLUGIN_REDIS_URL` per
environment. The in-memory bus remains available for unit tests.

The catalog and Plugin Center currently expose lifecycle controls and signed
metadata, but a full administrative publisher portal, migration UI, and
long-running worker deployment are still operational concerns. The WASM host
ABI is deliberately fail-closed and only supports declared imports; no
arbitrary host functions are exposed. Browser and Extension Development Host
verification must be run in an environment with Playwright browsers and VS
Code test downloads available.
