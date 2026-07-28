# ADR 0029: Keep the Yani core authoritative

Plugin APIs are narrow and versioned. Authentication, authorization, memory,
secrets, workspace, patch, execution, network, and audit policy remain in the
core so a plugin cannot grant or escalate its own permissions.
