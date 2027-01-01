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
NAMES: dict[str, str] = {}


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


class NewProject(BaseModel):
    name: str


class NewDocument(BaseModel):
    text: str


def own_project(project_id: str, name: str) -> None:
    if PROJECTS.get(project_id) != USERS[name]:
        raise HTTPException(404)


@app.post("/projects", status_code=201)
def create_project(body: NewProject, name: str = Depends(user)) -> dict:
    project_id = secrets.token_hex(8)
    PROJECTS[project_id], NAMES[project_id] = USERS[name], body.name
    return {"id": project_id}


@app.get("/projects/{project_id}")
def project(project_id: str, name: str = Depends(user)) -> dict:
    own_project(project_id, name)
    return {"id": project_id, "name": NAMES.get(project_id, "")}


@app.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: str, name: str = Depends(user)) -> None:
    own_project(project_id, name)
    del PROJECTS[project_id]


@app.post("/projects/{project_id}/documents", status_code=201)
def create_document(project_id: str, body: NewDocument, name: str = Depends(user)) -> dict:
    own_project(project_id, name)
    doc_id = secrets.token_hex(8)
    DOCUMENTS[doc_id] = {"project": project_id, "text": body.text}
    return {"id": doc_id}


@app.delete("/documents/{doc_id}", status_code=204)
def delete_document(doc_id: str, name: str = Depends(user)) -> None:
    document(doc_id, name)
    del DOCUMENTS[doc_id]


@app.get("/documents/{doc_id}")
def document(doc_id: str, name: str = Depends(user)) -> dict:
    doc = DOCUMENTS.get(doc_id)
    if not doc or PROJECTS[doc["project"]] != USERS[name]:
        raise HTTPException(404)
    return doc
