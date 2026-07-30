# Disaster recovery

Restore PostgreSQL and object metadata into an isolated environment, verify checksums,
run migrations, inspect memory/vector consistency, verify plugin and project
relationships, and start the application with non-production credentials. Record the
restore test and only then plan a controlled production recovery. Never run routine
restore tests against the production database.
