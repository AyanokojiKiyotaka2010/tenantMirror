import hmac
import json
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from redis import Redis
from sqlalchemy.orm import Session

from tm_api import db
from tm_api.config import settings
from tm_api.routes import Db, Me, audit, get_environment, sha

router = APIRouter()


class RunIn(BaseModel):
    seed: int = Field(ge=0, le=2**31)
    per_type: int = Field(1, ge=1, le=5)


class Report(BaseModel):
    entry: dict | None = None
    state: str | None = Field(None, max_length=30)


def push(job: dict) -> None:
    """Call only after commit, so the worker's first report finds the run."""
    Redis.from_url(settings().redis_url, socket_timeout=2).xadd("tm:jobs", {"type": "data", "job": json.dumps(job)})


def prepare(run: db.Run, env: db.Environment, action: str) -> dict:
    token = secrets.token_urlsafe(32)
    run.token_hash, run.updated_at = sha(token), datetime.now(UTC)
    run.state = "cleaning" if action == "cleanup" else "seeding"
    job = {"action": action, "run_id": str(run.id), "token": token, "seed": run.seed, "per_type": run.per_type,
           "base_url": env.base_url, "allowed_hosts": env.allowed_hosts, "model": run.model, "ledger": run.ledger}
    return job


def owned_run(s: Session, me: uuid.UUID, run_id: uuid.UUID) -> tuple[db.Run, db.Environment]:
    run = s.get(db.Run, run_id)
    if not run:
        raise HTTPException(404, "not found")
    env = get_environment(s, me, run.environment_id)
    s.refresh(run, with_for_update=True)
    return run, env


@router.post("/api/v1/environments/{env_id}/runs", status_code=202)
def start_run(env_id: uuid.UUID, body: RunIn, s: Db, me: Me) -> dict:
    env = get_environment(s, me, env_id)
    if not env.model or not any(t.get("seed") for t in env.model["resource_types"]):
        raise HTTPException(409, "the model needs a resource type with a seed recipe")
    run = db.Run(id=uuid.uuid4(), environment_id=env.id, seed=body.seed, per_type=body.per_type,
                 model=env.model, ledger=[])
    job = prepare(run, env, "seed")
    s.add(run)
    audit(s, me, "run.seed", run.id)
    s.commit()
    push(job)
    return {"run_id": run.id}


@router.get("/api/v1/runs/{run_id}")
def get_run(run_id: uuid.UUID, s: Db, me: Me) -> dict:
    run, _ = owned_run(s, me, run_id)
    return {"state": run.state, "seed": run.seed, "ledger": run.ledger}


@router.post("/api/v1/runs/{run_id}/cleanup", status_code=202)
def cleanup_run(run_id: uuid.UUID, s: Db, me: Me) -> dict:
    run, env = owned_run(s, me, run_id)
    if run.state in ("seeding", "cleaning") and datetime.now(UTC) - run.updated_at < timedelta(minutes=5):
        raise HTTPException(409, "the run is still active")
    job = prepare(run, env, "cleanup")
    audit(s, me, "run.cleanup", run.id)
    s.commit()
    push(job)
    return {"run_id": run.id}


@router.post("/internal/runs/{run_id}", status_code=204)
def ingest(run_id: uuid.UUID, body: Report, s: Db, x_run_token: str = Header("")) -> None:
    run = s.get(db.Run, run_id, with_for_update=True)
    if not run or not hmac.compare_digest(run.token_hash, sha(x_run_token)):
        raise HTTPException(403, "not allowed")
    if body.entry:
        ledger = {e["ref"]: e for e in run.ledger}
        ledger[body.entry["ref"]] = body.entry
        run.ledger = list(ledger.values())
    run.state = body.state or run.state
    run.updated_at = datetime.now(UTC)
    s.commit()
