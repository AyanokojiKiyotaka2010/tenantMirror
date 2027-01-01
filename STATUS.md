# Project status

**Current phase:** 4, synthetic data and cleanup (awaiting CI)

## Completed
- Phases 0 to 3
- 4: seeded markers, seeding through the target API, ownership check, run ledger, verified cleanup

## Not done yet
- Generating tenants and principals (they are configured by hand), seeding scripts and fixtures
- Web screens for runs; API only for now
- A record whose create response was lost is flagged, not deleted; check the target by its marker
- Earlier gaps: URL and Swagger 2 import, template editor, token refresh, OAuth, environment edit and delete

## Known limitations
- The run ledger is durable; a queued job is not (Redis has no persistence or ACL)
- Nested records pair parent and child by index
- Open registration over plain HTTP; keep ports bound to 127.0.0.1

## Run
Copy `.env.example` to `.env`, set POSTGRES_PASSWORD (letters and digits), then `docker compose up --build`.
Web: http://localhost:3000

## Error log
| Phase | Symptom | Cause | Fix | Test added | Status |
|---|---|---|---|---|---|
| 1 | Alembic TypeError on connect | Local test database used SQL_ASCII | Created it as UTF-8 | none (environment only) | Fixed |

Also copy `worker.env.example` to `.env.worker`.
