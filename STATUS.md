# Project status

**Current phase:** 2a, projects and tenancy model API (awaiting CI)

## Completed
- Phases 0 and 1
- 2a: register and login, workspace isolation, project and environment API, tenancy model with YAML validation, audit events

## Not done yet (2b)
- Web screens for login, projects and the model
- Login rate limiting, logout, expired session cleanup
- Environment edit and delete, configuration duplication, more than one workspace per user

## Known limitations
- Open registration; keep ports bound to 127.0.0.1
- Redis has no ACL; image tags are not pinned by digest

## Run
Copy `.env.example` to `.env`, set POSTGRES_PASSWORD (letters and digits), then `docker compose up --build`.
Web: http://localhost:3000

## Error log
| Phase | Symptom | Cause | Fix | Test added | Status |
|---|---|---|---|---|---|
| 1 | Alembic TypeError on connect | Local test database used SQL_ASCII | Created it as UTF-8 | none (environment only) | Fixed |
