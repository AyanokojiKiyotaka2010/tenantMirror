"""Execution worker. It talks to Redis only and never receives database credentials."""
import logging
import os
import signal
import socket
import time

from redis import Redis
from redis.exceptions import RedisError, ResponseError

STREAM, GROUP, HEARTBEAT = "tm:jobs", "workers", "tm:worker:heartbeat"
log = logging.getLogger("tm.worker")


def ensure_group(r: Redis) -> None:
    try:
        r.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
    except ResponseError as exc:
        if "BUSYGROUP" not in str(exc):
            raise


def step(r: Redis, consumer: str, block_ms: int = 2000) -> int:
    r.set(HEARTBEAT, consumer, ex=15)
    handled = 0
    for _, messages in r.xreadgroup(GROUP, consumer, {STREAM: ">"}, count=1, block=block_ms) or []:
        for message_id, fields in messages:
            if fields.get("type") != "ping":
                log.warning("unsupported job discarded: %s", message_id)
            r.xack(STREAM, GROUP, message_id)
            handled += 1
    return handled


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    r = Redis.from_url(os.environ["TM_REDIS_URL"], decode_responses=True, socket_timeout=10)
    running = True

    def stop(*_: object) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    consumer = socket.gethostname()
    while running:
        try:
            ensure_group(r)
            step(r, consumer)
        except RedisError:
            log.warning("redis unavailable, retrying")
            time.sleep(2)


if __name__ == "__main__":
    main()
