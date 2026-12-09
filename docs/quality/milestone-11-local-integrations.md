# Local integration certification

The optional certification dependencies are isolated from the normal stack:

```powershell
docker compose -f docker-compose.yml -f docker-compose.certification.yml `
  --profile certification up -d ollama n8n localstack
```

The profile uses dummy AWS credentials only against LocalStack. They must never be
used with a production endpoint. The n8n service has no published host port and is
reachable only from the Compose network. Ollama uses the OpenAI-compatible provider
with `AI_BASE_URL=http://ollama:11434/v1` and an already-pulled small model.

LocalStack validates namespacing, request shape, and local encryption-flow contracts;
it does not prove AWS IAM, KMS, TLS, or S3 behavior in a real account. Pulling a model
is intentionally a separate operator action so certification does not download a large
model unexpectedly.
