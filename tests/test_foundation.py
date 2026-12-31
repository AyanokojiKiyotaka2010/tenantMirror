import os

from fastapi.testclient import TestClient
from redis import Redis

from tm_api.main import app
from tm_worker import main as worker

client = TestClient(app)


def redis() -> Redis:
    return Redis.from_url(os.environ["TM_REDIS_URL"], decode_responses=True)


def test_live():
    assert client.get("/health/live").json() == {"status": "ok"}


def test_worker_consumes_and_acknowledges():
    r = redis()
    r.delete(worker.STREAM, worker.HEARTBEAT)
    worker.ensure_group(r)
    worker.ensure_group(r)
    r.xadd(worker.STREAM, {"type": "ping"})
    assert worker.step(r, "test", block_ms=100) == 1
    assert r.xpending(worker.STREAM, worker.GROUP)["pending"] == 0


def test_ready_reflects_worker_heartbeat():
    r = redis()
    r.delete(worker.HEARTBEAT)
    assert client.get("/health/ready").status_code == 503
    r.set(worker.HEARTBEAT, "test", ex=5)
    assert client.get("/health/ready").json()["checks"] == {"database": "ok", "redis": "ok", "worker": "ok"}
