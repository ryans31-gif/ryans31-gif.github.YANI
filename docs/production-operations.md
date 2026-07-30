# Production operations

Yani AI uses two deployment tracks:

* **Track A** is a single-server Docker Compose release containing PostgreSQL/pgvector,
  Redis, a restricted Docker Engine proxy, API, frontend, worker, scheduler, and Caddy. Run it with
  `docker compose -f docker-compose.production.yml config` and provide secrets through
  an external `.env` or Docker secret store. Caddy uses an internal local CA for
  verification; production DNS and a trusted certificate issuer are required before
  exposing the service publicly.
* **Track B** is a Kubernetes/Kustomize contract under `deploy/k8s`. It uses image
  digests, probes, resource limits, secret references, ingress TLS, and bounded HPA.
  The manifests are templates and are not applied automatically.

The API accepts only typed deployment plans. Production plans require an authorized
operator approval, a verified backup, a migration review, and a post-deployment health
check. The proposing actor cannot approve their own production plan.

The Compose migration service is a one-shot release step, not an application replica.
Set `YANI_MIGRATION_APPROVED=true` only from the approved deployment job; without it,
the production migration runner exits before touching the database. Alembic also takes
a PostgreSQL advisory lock so concurrent release jobs cannot apply migrations twice.
Production rejects `AI_PROVIDER=mock` by default. For a local, non-paid verification
stack, explicitly set `YANI_ALLOW_MOCK_PROVIDER_IN_PRODUCTION=true`.

Long-running work uses bounded queue envelopes with idempotency keys, retry limits,
timeouts, and trace IDs. A local queue is used in tests; Redis Streams is the production
adapter boundary. Object storage and secret providers are interfaces with local,
mounted, mock, and S3/cloud adapters. Secret values never enter plans, queue payloads,
logs, metrics, traces, or API responses.

The plugin runner reaches Docker only through the private `docker-proxy` service. The
daemon socket is mounted into that proxy, never into the backend or plugin containers;
plugin containers are created with no network, a read-only root, dropped capabilities,
resource limits, and automatic cleanup.

Backups must be checksum-verified and restore-tested in an isolated environment. A
failed health check leaves the deployment run failed and makes rollback explicit;
database migrations are not automatically reversed when forward repair is safer.

## Cloud storage and recovery acceptance

The production object-storage adapter is `AwsS3Storage`. It obtains credentials
from the AWS workload-identity chain, scopes keys as
`<environment>/<project>/<relative-path>`, rejects traversal and public ACLs,
and writes every object with SSE-KMS plus a SHA-256 metadata checksum. Set
`YANI_OBJECT_STORAGE_PROVIDER=s3`, `YANI_OBJECT_STORAGE_BUCKET`,
`YANI_OBJECT_STORAGE_REGION`, and `YANI_OBJECT_STORAGE_KMS_KEY_ID`; production
startup rejects S3 without a customer-managed KMS key. `AwsKmsProvider` exposes
only key state and rotation health, never plaintext key material.

PostgreSQL backups use direct `pg_dump`/`pg_restore --list` invocation with a
bounded timeout and a private backup root. The production image includes the
PostgreSQL client. Object-storage backup manifests are uploaded through the
same authorization boundary and are verified by checksum before a deployment
can proceed. A real cloud acceptance run must create an isolated restore target,
verify application records and project isolation, preserve evidence, and then
destroy the target.

The Terraform contract under `deploy/terraform` is intentionally plan-only until
an operator supplies an AWS account, region, service scope, spending limit, and
cleanup date. Run `terraform fmt -check -recursive`, `terraform init`,
`terraform validate`, and `terraform test` before reviewing a staging plan. Do
not commit state, plan files, credentials, or generated keys.

See `docs/runbooks/` for incident procedures and `deploy/caddy/Caddyfile` for proxy
headers, SSE buffering, request limits, and TLS behavior.
