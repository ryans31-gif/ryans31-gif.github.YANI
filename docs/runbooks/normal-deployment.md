# Normal deployment

1. Build immutable backend, worker, scheduler, and frontend images with a release tag
   and source commit digest.
2. Run formatting, tests, secret scanning, image scanning, and migration review.
3. Create a staging deployment plan, approve it, migrate the staging database, and run
   smoke tests.
4. Create a production plan with expected changes, backup requirement, rollback plan,
   and health checks. A separate authorized operator approves it.
5. Take and verify a pre-deployment backup, apply migrations once, deploy with the
   selected rolling strategy, then verify readiness, queues, workers, storage, and TLS.
6. Record the result and keep the previous release available for rollback.
