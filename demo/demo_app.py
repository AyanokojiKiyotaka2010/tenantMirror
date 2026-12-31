"""Synthetic two-tenant demo target. Secure behaviour only; defects arrive in Phase 5."""
import os
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Tenant Mirror demo target")
USERS = {"alice": "org-a", "bob": "org-b"}
PROJECTS = {"pa": "org-a", "pb": "org-b"}
DOCUMENTS = {"da": {"project": "pa", "text": "TM_A_DOCUMENT"}, "db": {"project": "pb", "text": "TM_B_DOCUMENT"}}
TOKENS: dict[str, str] = {}


class Login(BaseModel):
    username: str
    password: str


def user(authorization: str = Header("")) -> str:
    name = TOKENS.get(authorization.removeprefix("Bearer "))
    if not name:
        raise HTTPException(401)
    return name


@app.post("/login")
def login(body: Login) -> dict:
    expected = os.environ.get("DEMO_PASSWORD", "")
    if body.username not in USERS or not expected or not secrets.compare_digest(body.password.encode(), expected.encode()):
        raise HTTPException(401)
    token = secrets.token_urlsafe(24)
    TOKENS[token] = body.username
    return {"token": token}


@app.get("/me")
def me(name: str = Depends(user)) -> dict:
    return {"user": name, "organization": USERS[name]}


@app.get("/documents/{doc_id}")
def document(doc_id: str, name: str = Depends(user)) -> dict:
    doc = DOCUMENTS.get(doc_id)
    if not doc or PROJECTS[doc["project"]] != USERS[name]:
        raise HTTPException(404)
    return doc
