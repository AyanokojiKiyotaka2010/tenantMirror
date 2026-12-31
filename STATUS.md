# Project status

**Current phase:** 3a, request guard, authentication and demo target (awaiting CI)

## Completed
- Phases 0, 1 and 2
- 3a: guarded HTTP client, host-bound secret references, bearer and login-flow sign-in, connectivity check API, demo target

## Not done yet
- 3b: OpenAPI import, operation catalog, manual mapping, request templates, check screen in the web app
- Token refresh, OAuth client credentials
- Environment edit and delete, configuration duplication

## Known limitations
- Check results pass through Redis (10 minute expiry), not the ingest API planned in the architecture
- Redis has no ACL, so anything with Redis access could queue jobs
- Open registration over plain HTTP; keep ports bound to 127.0.0.1

## Run
Copy `.env.example` to `.env`, set POSTGRES_PASSWORD (letters and digits), then `docker compose up --build`.
Web: http://localhost:3000

## Error log
| Phase | Symptom | Cause | Fix | Test added | Status |
|---|---|---|---|---|---|
| 1 | Alembic TypeError on connect | Local test database used SQL_ASCII | Created it as UTF-8 | none (environment only) | Fixed |

Also copy `worker.env.example` to `.env.worker`.
