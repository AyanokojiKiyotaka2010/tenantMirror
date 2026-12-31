# 0002: Redis Streams for jobs
Status: proposed

Decision: a small queue on Redis Streams consumer groups. PostgreSQL, owned by the API, is the record of execution state.
Why: pending entries can be reclaimed after a worker crash; cancellation is a flag checked between steps;
the worker needs no control database access.
Alternatives: Celery (more features, more configuration surface), arq, Dramatiq.
Cost: we own retry and recovery logic and must test it. Delivery is at least once, so steps must be idempotent.
