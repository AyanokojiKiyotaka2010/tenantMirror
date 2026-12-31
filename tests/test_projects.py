import uuid

import yaml
from fastapi.testclient import TestClient

from tm_api.main import app

client = TestClient(app)
MODEL = {
    "roles": ["owner", "member"],
    "principals": [{"id": "a1", "credential_ref": "A1_TOKEN"}, {"id": "b1", "credential_ref": "B1_TOKEN"}],
    "tenants": [
        {"id": "a", "application_id": "1", "members": [{"principal": "a1", "role": "owner"}]},
        {"id": "b", "application_id": "2", "members": [{"principal": "b1", "role": "owner"},
                                                       {"principal": "a1", "role": "member"}]},
    ],
    "resource_types": [{"id": "project", "owner_field": "tenant_id"},
                       {"id": "doc", "parent": "project", "owner_field": "tenant_id"}],
    "resources": [{"id": "p1", "type": "project", "tenant": "a"},
                  {"id": "d1", "type": "doc", "tenant": "a", "parent": "p1"}],
    "policies": [{"resource": "doc", "action": "read", "allowed_roles": ["owner", "member"]}],
}


def sign_up() -> dict:
    body = {"email": f"{uuid.uuid4()}@example.test", "password": "synthetic-password"}
    assert client.post("/api/v1/register", json=body).status_code == 201
    return {"Authorization": "Bearer " + client.post("/api/v1/login", json=body).json()["token"]}


def environment(auth: dict) -> tuple[str, str]:
    project = client.post("/api/v1/projects", json={"name": "p"}, headers=auth).json()["id"]
    body = {"name": "local", "kind": "local", "base_url": "http://demo.test", "allowed_hosts": ["demo.test"],
            "authorization_confirmed": True}
    res = client.post(f"/api/v1/projects/{project}/environments", json=body, headers=auth)
    assert res.status_code == 201
    bad = client.post(f"/api/v1/projects/{project}/environments", json=body | {"kind": "production"}, headers=auth)
    assert bad.status_code == 422
    return project, res.json()["id"]


def put(auth: dict, env: str, doc: dict, version: int = 0):
    return client.put(f"/api/v1/environments/{env}/model?version={version}", content=yaml.safe_dump(doc),
                      headers=auth | {"Content-Type": "application/yaml"})


def test_model_round_trip_and_edit():
    auth = sign_up()
    _, env = environment(auth)
    assert put(auth, env, MODEL).json() == {"version": 1}
    assert put(auth, env, MODEL).status_code == 409
    assert put(auth, env, MODEL | {"roles": ["owner", "member", "viewer"]}, 1).status_code == 200
    saved = client.get(f"/api/v1/environments/{env}/model", headers=auth).json()
    assert saved["version"] == 2 and saved["model"]["resources"][1]["parent"] == "p1"


def test_invalid_model_reports_path():
    auth = sign_up()
    _, env = environment(auth)
    doc = MODEL | {"resources": [MODEL["resources"][0], MODEL["resources"][1] | {"tenant": "b"}]}
    res = put(auth, env, doc)
    assert res.status_code == 422
    assert res.json()["detail"][0]["path"] == "resources.1.parent"


def test_other_workspace_gets_nothing():
    owner, other = sign_up(), sign_up()
    project, env = environment(owner)
    assert put(owner, env, MODEL).status_code == 200
    assert client.get("/api/v1/projects", headers=other).json() == []
    assert client.patch(f"/api/v1/projects/{project}", json={"name": "x"}, headers=other).status_code == 404
    assert client.delete(f"/api/v1/projects/{project}", headers=other).status_code == 404
    assert client.get(f"/api/v1/projects/{project}/environments", headers=other).status_code == 404
    assert client.get(f"/api/v1/environments/{env}/model", headers=other).status_code == 404
    assert put(other, env, MODEL, 1).status_code == 404
    assert client.get("/api/v1/projects").status_code == 401


def test_delete_requires_archive():
    auth = sign_up()
    project, _ = environment(auth)
    url = f"/api/v1/projects/{project}"
    assert client.delete(url, headers=auth).status_code == 409
    assert client.patch(url, json={"archived": True}, headers=auth).status_code == 200
    assert client.delete(url, headers=auth).status_code == 204


def test_logout_ends_session():
    auth = sign_up()
    assert client.post("/api/v1/logout", headers=auth).status_code == 204
    assert client.get("/api/v1/projects", headers=auth).status_code == 401


def test_login_is_rate_limited():
    body = {"email": f"{uuid.uuid4()}@example.test", "password": "wrong-password"}
    codes = [client.post("/api/v1/login", json=body).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
