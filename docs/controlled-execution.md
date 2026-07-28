# Controlled execution engine

Milestone 6 adds a permission-aware execution pipeline for development commands. It is not a remote shell.

## Lifecycle

Requests become typed plans containing an executable, argument array, workspace-relative directory, environment variable names, expected output/changes, timeout, network requirement, risk, and failure policy. The planner discovers project tools from manifests but never runs discovered scripts. The validator checks paths, arguments, executable policy, environment allowlists, production-migration rules, and resource limits. A policy decision is separate from user approval; only an approved, unexpired plan can be queued.

Jobs emit ordered, bounded events (`queued`, `started`, `stdout`, `stderr`, `progress`, `warning`, `timeout`, `cancelled`, `failed`, and `completed`) over the authenticated SSE endpoint. Output is redacted before persistence and before it reaches clients. Jobs record runner, status, exit code, duration, cancellation, truncation, and safe failure details.

## Runners and isolation

Docker is preferred. The Docker runner uses only configured images, a non-root UID, `--network none` by default, dropped capabilities, `no-new-privileges`, CPU/memory/PID limits, a read-only container filesystem, a bounded `/tmp`, and automatic container removal. It never mounts the Docker socket, uses privileged mode, host networking, host PID mode, or host root paths.

The local runner is disabled by default. If explicitly enabled, it is a reduced-isolation fallback that uses direct process spawning, a filtered environment, workspace path guards, bounded output, timeout/cancellation handling, and a warning in the event stream. It is not equivalent to Docker.

The mock runner is deterministic and is the default for tests and local development. No paid AI or command runner is required for automated tests.

## Risk and permissions

Low-risk tests, lint checks, type checks, version checks, and read-only inspection may be granted narrowly. Formatting, generation, and temporary services are medium risk. Dependency installation, migrations, network-enabled commands, and broad changes are high risk and always show a preview. Critical host operations, shell escape, credential-store access, system changes, and destructive disk operations are denied.

Grants can be scoped to a command, plan, session, project, or low-risk global preference. They may expire and have a maximum use count, directory/category restrictions, network permission, and modification permission. High-risk operations still require explicit approval; critical operations cannot be approved.

## Network, dependencies, and migrations

Network is false by default. A network request must state its reason and expected hosts and is still subject to approval. Dependency plans show the package manager, manifests and lock files expected to change, lifecycle-script risk, registry, and network requirement. Reproducible locked commands such as `npm ci` are preferred when evidence exists. Migrations are high-risk, production targets are rejected, and development/test targets should be backed up when persistent data matters.

## API example

Create a harmless mock test plan with `POST /api/v1/execution/plans`, then review with `POST /execution/plans/{plan_id}/approve`, queue with `POST /execution/jobs`, and consume `GET /execution/jobs/{job_id}/stream` as SSE:

```json
{
  "project_id": "<project-id>",
  "title": "Run tests",
  "purpose": "Verify the service",
  "runner_type": "mock",
  "commands": [{
    "executable": "pytest",
    "arguments": ["-q"],
    "working_directory": "backend",
    "expected_output": "Test summary",
    "expected_changes": [],
    "timeout_seconds": 300,
    "network": {"required": false},
    "stop_plan_on_failure": true
  }]
}
```

`POST /execution/stop-all` cancels all active jobs owned by the authenticated user. Rejecting or cancelling never reports success.

## Troubleshooting and limitations

- `GET /execution/capabilities` explains whether Docker, local, and mock runners are available.
- Docker requires a daemon that can bind-mount the active workspace. On Docker Desktop, the repository drive must be shared with the Linux VM; otherwise the job records a safe runner failure.
- Execution logs are redacted and bounded. Artifact records are supported; arbitrary artifact discovery is intentionally conservative.
- Development services are not detached and are cleaned up with the job.
- Git commands are read-only inspection only; commit, push, reset, clean, and force-checkout are rejected.

See ADRs 0007–0012 for the security decisions behind this design.
