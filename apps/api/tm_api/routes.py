import hashlib
import hmac
import json
import os
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Body, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from redis import Redis
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tm_api import catalog, db, model
from tm_api.config import settings

router = APIRouter(prefix="/api/v1")
Db = Annotated[Session, Depends(db.session)]


class Credentials(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+$", max_length=254)
    password: str = Field(min_length=12, max_length=128)


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class ProjectPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    archived: bool | None = None


class EnvironmentIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: Literal["local", "development", "testing", "staging"]
    base_url: str = Field(max_length=500)
    allowed_hosts: list[str] = Field(min_length=1, max_length=20)
    authorization_confirmed: Literal[True]


def hash_password(password: str, salt: bytes) -> str:
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{digest.hex()}"


def sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(s: Db, authorization: str = Header("")) -> uuid.UUID:
    row = s.get(db.LoginSession, sha(authorization.removeprefix("Bearer ")))
    if not row or row.expires_at < datetime.now(UTC):
        raise HTTPException(401, "sign in required")
    return row.user_id


Me = Annotated[uuid.UUID, Depends(current_user)]


def audit(s: Session, user: uuid.UUID, action: str, obj: uuid.UUID) -> None:
    s.add(db.AuditEvent(action=action, user_id=user, object_id=obj))


def owned_projects(user: uuid.UUID):
    return select(db.Project).join(
        db.WorkspaceMember, db.WorkspaceMember.workspace_id == db.Project.workspace_id
    ).where(db.WorkspaceMember.user_id == user)


def get_project(s: Session, user: uuid.UUID, project_id: uuid.UUID) -> db.Project:
    project = s.scalar(owned_projects(user).where(db.Project.id == project_id))
    if not project:
        raise HTTPException(404, "not found")
    return project


def get_environment(s: Session, user: uuid.UUID, env_id: uuid.UUID) -> db.Environment:
    env = s.get(db.Environment, env_id, with_for_update=True)
    if not env:
        raise HTTPException(404, "not found")
    get_project(s, user, env.project_id)
    return env


def view(p: db.Project) -> dict:
    return {"id": p.id, "name": p.name, "archived": p.archived}


def env_view(e: db.Environment) -> dict:
    return {"id": e.id, "name": e.name, "kind": e.kind, "base_url": e.base_url, "allowed_hosts": e.allowed_hosts}


def limit_login(email: str) -> None:
    """At most 10 attempts per email in 5 minutes."""
    pipe = Redis.from_url(settings().redis_url, socket_timeout=2).pipeline()
    key = "tm:login:" + sha(email)
    pipe.set(key, 0, ex=300, nx=True)
    pipe.incr(key)
    if pipe.execute()[1] > 10:
        raise HTTPException(429, "too many attempts, wait 5 minutes")


@router.post("/logout", status_code=204)
def logout(s: Db, me: Me, authorization: str = Header("")) -> None:
    s.execute(delete(db.LoginSession).where(db.LoginSession.token_hash == sha(authorization.removeprefix("Bearer "))))
    s.commit()


@router.post("/register", status_code=201)
def register(body: Credentials, s: Db) -> dict:
    user = db.User(id=uuid.uuid4(), email=body.email.lower(),
                   password_hash=hash_password(body.password, os.urandom(16)))
    workspace = db.Workspace(id=uuid.uuid4(), name="Default")
    try:
        s.add_all([user, workspace])
        s.flush()
        s.add(db.WorkspaceMember(workspace_id=workspace.id, user_id=user.id))
        audit(s, user.id, "user.register", user.id)
        s.commit()
    except IntegrityError:
        raise HTTPException(409, "email already registered") from None
    return {"id": user.id}


@router.post("/login")
def login(body: Credentials, s: Db) -> dict:
    limit_login(body.email.lower())
    user = s.scalar(select(db.User).where(db.User.email == body.email.lower()))
    stored = user.password_hash if user else "00" * 16 + ":"
    given = hash_password(body.password, bytes.fromhex(stored.split(":")[0]))
    if not user or not hmac.compare_digest(stored, given):
        raise HTTPException(401, "wrong email or password")
    s.execute(delete(db.LoginSession).where(db.LoginSession.expires_at < datetime.now(UTC)))
    token = secrets.token_urlsafe(32)
    s.add(db.LoginSession(token_hash=sha(token), user_id=user.id, expires_at=datetime.now(UTC) + timedelta(hours=12)))
    s.commit()
    return {"token": token}


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn, s: Db, me: Me) -> dict:
    workspace = s.scalar(select(db.WorkspaceMember.workspace_id).where(db.WorkspaceMember.user_id == me))
    project = db.Project(id=uuid.uuid4(), workspace_id=workspace, name=body.name, archived=False)
    s.add(project)
    audit(s, me, "project.create", project.id)
    s.commit()
    return view(project)


@router.get("/projects")
def list_projects(s: Db, me: Me, limit: int = 50, offset: int = 0) -> list[dict]:
    query = owned_projects(me).order_by(db.Project.name, db.Project.id)
    return [view(p) for p in s.scalars(query.limit(max(1, min(limit, 100))).offset(max(0, offset)))]


@router.patch("/projects/{project_id}")
def update_project(project_id: uuid.UUID, body: ProjectPatch, s: Db, me: Me) -> dict:
    project = get_project(s, me, project_id)
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(project, key, value)
    audit(s, me, "project.update", project.id)
    s.commit()
    return view(project)


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: uuid.UUID, s: Db, me: Me) -> None:
    project = get_project(s, me, project_id)
    if not project.archived:
        raise HTTPException(409, "archive the project before deleting it")
    open_runs = s.scalar(select(db.Run.id).join(db.Environment).where(
        db.Environment.project_id == project.id, db.Run.state != "cleaned"))
    if open_runs:
        raise HTTPException(409, "clean up this project's test runs first")
    audit(s, me, "project.delete", project.id)
    s.delete(project)
    s.commit()


@router.post("/projects/{project_id}/environments", status_code=201)
def create_environment(project_id: uuid.UUID, body: EnvironmentIn, s: Db, me: Me) -> dict:
    get_project(s, me, project_id)
    url = urlsplit(body.base_url)
    if url.scheme not in ("http", "https") or url.username or url.password or url.hostname not in body.allowed_hosts:
        raise HTTPException(422, "base_url must be http(s), without credentials, on an allowed host")
    env = db.Environment(id=uuid.uuid4(), project_id=project_id, model_version=0,
                         **body.model_dump(exclude={"authorization_confirmed"}))
    s.add(env)
    audit(s, me, "environment.create_authorized", env.id)
    s.commit()
    return env_view(env)


@router.get("/projects/{project_id}/environments")
def list_environments(project_id: uuid.UUID, s: Db, me: Me) -> list[dict]:
    get_project(s, me, project_id)
    return [env_view(e) for e in s.scalars(select(db.Environment).where(db.Environment.project_id == project_id))]


@router.put("/environments/{env_id}/model")
def put_model(env_id: uuid.UUID, text: Annotated[str, Body(media_type="application/yaml", max_length=200_000)],
              s: Db, me: Me, version: int) -> dict:
    env = get_environment(s, me, env_id)
    if version != env.model_version:
        raise HTTPException(409, f"model is at version {env.model_version}")
    parsed, errors = model.parse(text)
    if parsed is None:
        raise HTTPException(422, errors)
    env.model, env.model_version = parsed.model_dump(), version + 1
    audit(s, me, "model.save", env.id)
    s.commit()
    return {"version": env.model_version}


@router.get("/environments/{env_id}/model")
def get_model(env_id: uuid.UUID, s: Db, me: Me) -> dict:
    env = get_environment(s, me, env_id)
    return {"version": env.model_version, "model": env.model}


class CheckIn(BaseModel):
    path: str = Field(pattern=r"^/", max_length=500)


@router.post("/environments/{env_id}/check", status_code=202)
def start_check(env_id: uuid.UUID, body: CheckIn, s: Db, me: Me) -> dict:
    env = get_environment(s, me, env_id)
    if not env.model:
        raise HTTPException(409, "save a tenancy model first")
    job_id = uuid.uuid4()
    job = {"result_key": f"tm:result:{env_id}:{job_id}", "base_url": env.base_url,
           "allowed_hosts": env.allowed_hosts, "path": body.path, "principals": env.model["principals"]}
    Redis.from_url(settings().redis_url, socket_timeout=2).xadd("tm:jobs", {"type": "check", "job": json.dumps(job)})
    audit(s, me, "environment.check", env.id)
    s.commit()
    return {"job_id": job_id}


@router.get("/environments/{env_id}/check/{job_id}")
def get_check(env_id: uuid.UUID, job_id: uuid.UUID, s: Db, me: Me) -> dict:
    get_environment(s, me, env_id)
    raw = Redis.from_url(settings().redis_url, socket_timeout=2).get(f"tm:result:{env_id}:{job_id}")
    return {"state": "done", "result": json.loads(raw)} if raw else {"state": "pending"}


@router.post("/environments/{env_id}/openapi")
def import_openapi(env_id: uuid.UUID, text: Annotated[str, Body(media_type="application/yaml", max_length=500_000)],
                   s: Db, me: Me) -> dict:
    env = get_environment(s, me, env_id)
    try:
        parsed = catalog.parse(text)
        env.operations, changes = catalog.merge(env.operations or [], parsed)
    except (ValueError, TypeError, AttributeError) as exc:
        message = str(exc) if type(exc) is ValueError else "the document structure is invalid"
        raise HTTPException(422, message) from None
    audit(s, me, "operations.import", env.id)
    s.commit()
    return changes


@router.get("/environments/{env_id}/operations")
def list_operations(env_id: uuid.UUID, s: Db, me: Me) -> list[dict]:
    return get_environment(s, me, env_id).operations or []


@router.put("/environments/{env_id}/operations")
def save_operation(env_id: uuid.UUID, op: catalog.Operation, s: Db, me: Me) -> dict:
    env = get_environment(s, me, env_id)
    known = {t["id"] for t in (env.model or {}).get("resource_types", [])}
    if set(op.resource_ids.values()) - known:
        raise HTTPException(422, "resource type is not in the tenancy model")
    ops = {f"{o['method']} {o['path']}": o for o in env.operations or []}
    op.manual = ops[op.key]["manual"] if op.key in ops else True
    ops[op.key] = op.model_dump()
    env.operations = list(ops.values())
    audit(s, me, "operations.save", env.id)
    s.commit()
    return ops[op.key]
