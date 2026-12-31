# Dependency baseline

Checked 2026-12-31. Package versions are the newest non-prerelease published before 2026-12-17.
Lock files are created in Phase 1; compatibility is unproven until CI passes.

| Component | Version |
|---|---|
| Python | 3.14 |
| Node.js | 26 LTS |
| PostgreSQL | 18.7 (19.0 is new and has no patch release yet) |
| FastAPI | 0.168.1 |
| Pydantic / pydantic-settings | 2.14.4 / 2.16.4 |
| SQLAlchemy / Alembic | 2.1.10 / 1.20.1 |
| Uvicorn | 0.58.0 |
| redis (Python client) | 8.2.1 |
| psycopg | 3.3.10 |
| HTTPX | 0.29.0 |
| pytest / Hypothesis | 9.2.0 / 6.177.0 |
| Ruff / mypy | 0.17.7 / 2.5.0 |
| Next.js / React | 16.5.2 / 19.3.1 |
| TypeScript | 6.x (move to 7 once the lint and build tooling is confirmed compatible) |
| Tailwind CSS | 4.3.5 |
| Playwright | 1.66.0 |
| pnpm | 12.30.0 |

Images to verify and pin in Phase 1: Redis, SeaweedFS (S3), OpenSearch.
SeaweedFS replaces MinIO, whose community repository is archived.
