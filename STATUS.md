# Project status

**Current phase:** 2b, web screens (awaiting CI)

## Completed
- Phases 0, 1 and 2a
- 2b: sign in and out, login rate limit, project and environment screens, model editor

## Not done yet
- Environment edit and delete, configuration duplication, more than one workspace per user
- Automated browser tests (Playwright, Phase 9)

## Known limitations
- Open registration over plain HTTP; keep ports bound to 127.0.0.1
- Redis has no ACL; image tags are not pinned by digest

## Run
Copy `.env.example` to `.env`, set POSTGRES_PASSWORD (letters and digits), then `docker compose up --build`.
Web: http://localhost:3000

## Error log
| Phase | Symptom | Cause | Fix | Test added | Status |
|---|---|---|---|---|---|
| 1 | Alembic TypeError on connect | Local test database used SQL_ASCII | Created it as UTF-8 | none (environment only) | Fixed |
