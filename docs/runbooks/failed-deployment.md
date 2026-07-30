# Failed deployment and rollback

Stop traffic if readiness or smoke checks fail. Preserve logs and the deployment run,
cancel outstanding jobs, and compare the new release against the previous known-good
release. Roll back application images and routing after operator approval. Do not
reverse a destructive migration automatically; use a forward repair or restore an
isolated database copy first. Verify frontend, API, queue, worker, database, and health
endpoints before declaring recovery.
