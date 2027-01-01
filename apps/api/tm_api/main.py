import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from redis import Redis
from sqlalchemy import create_engine, text

from tm_api import logs, routes, runs
from tm_api.config import settings

logs.setup()
log = logging.getLogger("tm.api")
app = FastAPI(title="Tenant Mirror API", version="0.1.0")
app.include_router(routes.router)
app.include_router(runs.router)


def check_database() -> None:
    engine = create_engine(settings().database_url, connect_args={"connect_timeout": 2})
    try:
        with engine.connect() as conn:
            conn.execute(text("select 1 from audit_events limit 1"))
    finally:
        engine.dispose()


def redis_client() -> Redis:
    return Redis.from_url(settings().redis_url, socket_timeout=2, socket_connect_timeout=2)


def check_redis() -> None:
    redis_client().ping()


def check_worker() -> None:
    if not redis_client().exists("tm:worker:heartbeat"):
        raise RuntimeError("no heartbeat")


@app.get("/health/live")
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
def ready() -> JSONResponse:
    checks = {}
    for name, check in (("database", check_database), ("redis", check_redis), ("worker", check_worker)):
        try:
            check()
            checks[name] = "ok"
        except Exception:
            log.warning("health check failed: %s", name, exc_info=True)
            checks[name] = "unavailable"
    healthy = all(v == "ok" for v in checks.values())
    return JSONResponse({"status": "ok" if healthy else "degraded", "checks": checks},
                        status_code=200 if healthy else 503)


@app.exception_handler(Exception)
def unhandled(_: Request, exc: Exception) -> JSONResponse:
    error_id = str(uuid.uuid4())
    log.error("unhandled error %s", error_id, exc_info=exc)
    return JSONResponse({"error": {"code": "internal_error", "id": error_id}}, status_code=500)
