# ADR 0039: Deployment tracks

Track A gives a repeatable single-server Compose deployment first; Track B captures
the same contracts in Kubernetes manifests for later scaling. Both use immutable
artifacts, external secrets, explicit approvals, and health-gated traffic changes.
