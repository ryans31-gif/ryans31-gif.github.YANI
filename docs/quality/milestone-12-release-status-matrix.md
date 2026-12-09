# Milestone 12 release status matrix

| Milestone | Scope | Status | Evidence / condition |
| --- | --- | --- | --- |
| 1 | Repository foundation | Complete with conditions | Existing repository structure and documentation. |
| 2 | Backend foundation | Complete with conditions | FastAPI, migrations, auth, and service tests; live services require Docker. |
| 3 | AI conversation engine | Complete with conditions | Provider abstraction and mock coverage; live provider validation is environment-dependent. |
| 4 | React interface | Complete with conditions | Automated UI/build evidence; human browser acceptance is not recorded. |
| 5 | VS Code extension | Complete with conditions | Automated extension suite passes; manual Development Host workflow is not recorded. |
| 6 | Controlled execution | Complete with conditions | Policy and mock coverage; live sandbox certification requires Docker. |
| 7 | Memory and knowledge | Complete with conditions | Isolation and deletion tests; live pgvector/index restore requires services. |
| 8 | Specialist orchestration | Complete with conditions | Deterministic orchestration coverage; live multi-service workflow remains conditional. |
| 9 | Plugins and capability packs | Incomplete | Milestone 9.1 production signing, trust roots, and catalog operations remain incomplete. |
| 10 | Cloud deployment and operations | Local-only conditions | Compose, Terraform, and local adapters exist; no paid-cloud deployment is authorized or claimed. |
| 11 | Security/reliability certification | Retest required | See `docs/quality/milestone-11-certification-report.md`; Docker and required live/manual gates are blocked. |
| 12 | Local Edition packaging | Blocked | This release branch adds packaging and diagnostics, but formal release gates cannot pass until the blockers are retested. |
