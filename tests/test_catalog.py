import json

import pytest
from demo_app import app as demo
from test_projects import MODEL, client, environment, put, sign_up

from tm_api import catalog


def test_import_correct_and_reimport():
    auth = sign_up()
    _, env = environment(auth)
    put(auth, env, MODEL)
    url = f"/api/v1/environments/{env}"
    spec = json.dumps(demo.openapi())
    added = client.post(f"{url}/openapi", content=spec, headers=auth).json()["added"]
    assert "GET /documents/{doc_id}" in added
    ops = client.get(f"{url}/operations", headers=auth).json()
    op = next(o for o in ops if o["path"] == "/documents/{doc_id}") | {"resource_ids": {"doc_id": "doc"}}
    assert client.put(f"{url}/operations", json=op, headers=auth).status_code == 200
    assert client.put(f"{url}/operations", json={"method": "GET", "path": "/hidden"}, headers=auth).status_code == 200
    changes = client.post(f"{url}/openapi", content=spec, headers=auth).json()
    assert changes == {"added": [], "changed": [], "removed": []}
    saved = client.get(f"{url}/operations", headers=auth).json()
    assert {"doc_id": "doc"} in [o["resource_ids"] for o in saved]
    assert "/hidden" in [o["path"] for o in saved]
    assert client.get(f"{url}/operations", headers=sign_up()).status_code == 404


def test_refs_are_local_and_cycles_stop():
    schema = {"$ref": "#/components/schemas/Node"}
    doc = {"openapi": "3.1.0", "paths": {"/n": {"post": {"requestBody": {"content": {"application/json": {
        "schema": schema}}}}}, "/r": {"$ref": "http://evil.test/x"}, "/g": {"get": {}}},
        "components": {"schemas": {"Node": {"properties": {"child": schema}}}}}
    ops = {o.path: o for o in catalog.parse(json.dumps(doc))}
    assert "child" in ops["/n"].body_fields and ops["/n"].warnings
    assert ops["/r"].warnings


@pytest.mark.parametrize("text", ["a: &a [*a]", "swagger: '2.0'", "[", "openapi: 3.0.0"])
def test_bad_documents(text):
    with pytest.raises(ValueError):
        catalog.parse(text)


def test_template_cannot_carry_credentials():
    with pytest.raises(ValueError):
        catalog.Template(headers={"Authorization": "x"})
