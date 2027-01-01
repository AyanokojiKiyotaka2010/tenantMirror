import uuid
from collections.abc import Iterator
from datetime import datetime
from functools import lru_cache

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    ForeignKey,
    String,
    create_engine,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from tm_api.config import settings


class Base(DeclarativeBase):
    pass


def pk() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def fk(target: str, **kw) -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey(target, ondelete="CASCADE"), index=True, **kw)


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = pk()
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))


class LoginSession(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = fk("users.id")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Workspace(Base):
    __tablename__ = "workspaces"
    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str] = mapped_column(String(100))


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"
    workspace_id: Mapped[uuid.UUID] = fk("workspaces.id", primary_key=True)
    user_id: Mapped[uuid.UUID] = fk("users.id", primary_key=True)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[uuid.UUID] = pk()
    workspace_id: Mapped[uuid.UUID] = fk("workspaces.id")
    name: Mapped[str] = mapped_column(String(100))
    archived: Mapped[bool] = mapped_column(default=False)


class Environment(Base):
    __tablename__ = "environments"
    id: Mapped[uuid.UUID] = pk()
    project_id: Mapped[uuid.UUID] = fk("projects.id")
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20))
    base_url: Mapped[str] = mapped_column(String(500))
    allowed_hosts: Mapped[list] = mapped_column(JSON)
    model: Mapped[dict | None] = mapped_column(JSON)
    model_version: Mapped[int] = mapped_column(default=0)
    operations: Mapped[list | None] = mapped_column(JSON)


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[uuid.UUID] = pk()
    environment_id: Mapped[uuid.UUID] = fk("environments.id")
    seed: Mapped[int] = mapped_column(BigInteger)
    per_type: Mapped[int]
    state: Mapped[str] = mapped_column(String(30))
    model: Mapped[dict] = mapped_column(JSON)
    ledger: Mapped[list] = mapped_column(JSON)
    token_hash: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[uuid.UUID] = pk()
    action: Mapped[str] = mapped_column(String(100))
    user_id: Mapped[uuid.UUID | None]
    object_id: Mapped[uuid.UUID | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


@lru_cache
def engine():
    return create_engine(settings().database_url, pool_pre_ping=True)


def session() -> Iterator[Session]:
    with Session(engine()) as s:
        yield s
