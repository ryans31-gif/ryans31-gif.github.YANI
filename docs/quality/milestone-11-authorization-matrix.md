# Milestone 11 authorization matrix

`A` means the action is allowed after the normal project/user check. `D` means denied.
`R` means read-only. Plugin, worker, and deployment identities are service principals and
must use scoped references rather than user credentials.

| Resource/action | Anonymous | Normal user | Project owner | Collaborator | Read-only member | Administrator | Plugin identity | Worker identity | Deployment identity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Health/liveness | R | R | R | R | R | R | R | R | R |
| Login/session | A | A | A | A | A | A | D | D | D |
| Own projects/conversations | D | A | A | A | R | A | D | D | D |
| Other user/project data | D | D | D | D | D | A* | D | D | D |
| Project memory/knowledge | D | A | A | A | R | A* | scoped `memory.*` only | D | D |
| Patch proposals | D | A | A | A | D | A | scoped proposal only | D | D |
| Apply file changes | D | Ask/permission | Ask/permission | Ask/permission | D | Ask/permission | D | D | D |
| Controlled execution proposal | D | A | A | A | D | A | request only | scoped worker job | D |
| Controlled execution approval | D | D/explicit user approval | A | A | D | A | D | D | D |
| Plugin install/update/uninstall | D | D | D | D | D | A | D | D | D |
| Plugin capability use | D | scoped grant | scoped grant | scoped grant | scoped read | A | granted scope only | D | D |
| Deployment plan creation | D | staging proposal | staging proposal | staging proposal | D | A | proposal only | D | D |
| Production deployment/rollback | D | D | D | D | D | explicit approval | D | D | authorized deployment role only |
| Backup/restore test | D | D | D | D | D | A | D | scoped backup job | D |
| Audit history | D | own/project scope | project scope | project scope | R | A | own event references | own job references | deployment scope |

`A*` represents a separately audited administrative action, never an implicit bypass of
project isolation. “Ask/permission” is not an authorization grant: the core policy and
explicit approval remain authoritative.
