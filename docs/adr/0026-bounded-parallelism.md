# ADR 0026: Bounded parallelism

Independent tasks may run concurrently through a semaphore with configured
limits. The system never creates an unbounded number of agents or model jobs.
