# AWS staging infrastructure

This directory contains a reviewable AWS staging contract: private VPC subnets,
non-public RDS PostgreSQL, encrypted ElastiCache Redis, immutable ECR repositories,
S3 with public access blocked and SSE-KMS, a customer-managed KMS key, CloudWatch
logs, ECS task definitions, and least-privilege task access.

Copy `staging.tfvars.example` outside Git, replace image digests and secret/certificate
references, then run:

```text
terraform fmt -check -recursive
terraform init
terraform validate
terraform plan -var-file=staging.tfvars -out=staging.tfplan
terraform show -json staging.tfplan > staging.tfplan.json
```

`enable_ecs_services` remains false until the plan is reviewed. Never commit
`.terraform/`, state, plan files, credentials, or populated tfvars files. Apply and
destroy require explicit account, region, budget, and cleanup approval.
