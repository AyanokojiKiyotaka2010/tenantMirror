# Project status

**Current phase:** 3b, OpenAPI import and operation catalog (awaiting CI)

## Completed
- Phases 0, 1, 2 and 3a
- 3b: OpenAPI 3 import, operation catalog, manual mapping, request templates (API), connectivity check screen

## Not done yet
- Importing from a URL (file upload only), Swagger 2
- Request template editor in the web app; response schemas are not extracted
- Token refresh, OAuth client credentials
- Environment edit and delete, configuration duplication

## Known limitations
- A path with an external reference is listed as a GET placeholder with a warning
- Check results pass through Redis, not the planned ingest API; Redis has no ACL
- Open registration over plain HTTP; keep ports bound to 127.0.0.1

## Run
Copy `.env.example` to `.env`, set POSTGRES_PASSWORD (letters and digits), then `docker compose up --build`.
Web: http://localhost:3000

## Error log
| Phase | Symptom | Cause | Fix | Test added | Status |
|---|---|---|---|---|---|
| 1 | Alembic TypeError on connect | Local test database used SQL_ASCII | Created it as UTF-8 | none (environment only) | Fixed |

Also copy `worker.env.example` to `.env.worker`.
