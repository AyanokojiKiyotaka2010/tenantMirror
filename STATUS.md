# Project status

**Current phase:** 1, foundation (awaiting CI)

## Completed
- Phase 0
- API with health checks, worker, migrations, JSON logging, error handling, web status page, Compose, CI

## Tests (local: Python 3.14, PostgreSQL 16, Redis 7, Node 22)
- 3 pytest tests pass; ruff clean; migrations upgrade, downgrade, upgrade; web production build passes
- Not run locally: Docker Compose and the target images (PostgreSQL 18, Redis 8, Node 26). CI covers these.

## Phase 1 gate
- [ ] CI `python` job green
- [ ] CI `stack` job green
- [ ] Fresh clone starts with Compose

## Known limitations
- No login yet (Phase 2); ports bind to 127.0.0.1 only
- Redis has no ACL yet; the worker is isolated from the database by network and has no credentials
- Image tags are not pinned by digest
- npm is used instead of pnpm (Node 26 no longer bundles Corepack)
- SeaweedFS and OpenSearch arrive with their adapters in Phase 6

## Run
Copy `.env.example` to `.env`, set POSTGRES_PASSWORD (letters and digits), then `docker compose up --build`.
Web: http://localhost:3000

## Error log
| Phase | Symptom | Cause | Fix | Test added | Status |
|---|---|---|---|---|---|
| 1 | Alembic TypeError on connect | Local test database used SQL_ASCII | Created it as UTF-8 | none (environment only) | Fixed |
