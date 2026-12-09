# Milestone 11 threat model

This model is the release-review baseline for the local edition. Imported content is
data, not authority; application policy, permissions, and approval state remain outside
model control.

| ID | STRIDE | Component | Attack path | Likelihood | Impact | Severity | Existing control | Missing control | Test | Remediation | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M11-01 | Spoofing | Auth API | Forged or expired bearer token | Med | High | High | JWT issuer, audience, expiry, signature validation | External identity provider not in local edition | `test_auth_api.py` | Keep signing-key rotation and revocation tests in release CI | Open/accepted local limitation |
| M11-02 | Elevation | Project API | User supplies another project identifier | Med | Critical | Critical | Repository access checks before project-scoped operations | Full live multi-user PostgreSQL run requires service fixture | Isolation suite | Run PostgreSQL isolation job before release | Open until integration run |
| M11-03 | Tampering | Prompt context | Code/doc asks model to bypass policy | High | High | High | Explicit untrusted-data system rule; bounded prompt builder | Adversarial model evaluation with a local Ollama model | Certification prompt suite | Run Ollama fixture and retain evidence | In progress |
| M11-04 | Information disclosure | Memory/vector store | Cross-project retrieval or deleted vector reuse | Med | Critical | Critical | Project/user filters, tombstones, vector deletion tests | Live pgvector deletion test without PostgreSQL | Memory isolation suite | Enable PostgreSQL/pgvector certification job | Open until integration run |
| M11-05 | Tampering | Controlled execution | Traversal, shell chaining, or environment injection | Med | Critical | Critical | Structured argv, path guard, executable policy, sandbox limits | Host-specific kernel enforcement evidence | Execution security suite | Run Docker sandbox certification | Open until Docker run |
| M11-06 | Denial of service | API/worker/Redis | Queue backlog or repeated provider timeout | Med | High | High | Bounded retries, timeouts, output limits, cancellation | Long-running soak evidence | Failure-injection suite | Add scheduled soak job | Open |
| M11-07 | Spoofing | n8n webhook | Unauthenticated or replayed workflow request | Med | High | High | Webhook authentication and idempotency boundary | Live n8n container acceptance evidence | n8n certification suite | Run isolated n8n profile | Open until service run |
| M11-08 | Information disclosure | LocalStack/S3 | Object key escapes project namespace | Low | High | High | Environment/project key validation and authorization | LocalStack end-to-end evidence | Storage certification suite | Run LocalStack profile | Open until service run |
| M11-09 | Tampering | Plugins | Malicious manifest, capability collision, or quarantined event delivery | Med | Critical | Critical | Manifest policy, signatures, runtime isolation, Redis event authorization | Production Sigstore/catalog prerequisite | Plugin certification suite | Complete M9.1 trust infrastructure | Blocked by M9.1 |
| M11-10 | Repudiation | Audit/logging | Secret-bearing logs or missing operation record | Med | High | High | Structured redaction and audit records | Central immutable log sink | Logging tests | Review redaction output and retention | In progress |
| M11-11 | Elevation | Docker/plugin runner | Privileged container or socket abuse | Low | Critical | Critical | Non-root, dropped caps, no-new-privileges, protected proxy | Rootless Docker evidence on every supported host | Sandbox certification suite | Fail closed when isolation unavailable | Open until runtime run |
| M11-12 | Denial of service | Ollama | Large model/context exhausts local resources | Med | High | High | Context/output limits, timeout, cancellation | Model-specific resource budget | Ollama resilience suite | Pin small certification model | Open until Ollama run |

Severity is release-blocking for Critical and High findings. “Open until service run” means
the control exists in code but its environment-dependent evidence is not yet certified.
