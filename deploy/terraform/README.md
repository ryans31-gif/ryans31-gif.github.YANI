# Infrastructure contract

This directory is a provider-neutral Terraform/OpenTofu contract. It intentionally
does not contain provider credentials or resources that can be applied accidentally.
The production implementation must supply managed PostgreSQL, Redis, object storage,
DNS/TLS, private networking, monitoring, and backup modules, then run `terraform plan`
under an approved change process.
