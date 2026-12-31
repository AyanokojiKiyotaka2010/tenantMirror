"""End to end: two synthetic users authenticate to the demo target through the worker."""
import json
import os
import time
import urllib.request
import uuid

API = "http://localhost:8000/api/v1"
TARGET = os.environ.get("DEMO_URL", "http://demo:9000")


def call(path, data=None, token="", method=None, kind="application/json"):
    body = data if isinstance(data, str) or data is None else json.dumps(data)
    req = urllib.request.Request(API + path, body.encode() if body else None, method=method,
                                 headers={"Content-Type": kind, "Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=10) as res:
        return json.load(res)


creds = {"email": f"{uuid.uuid4()}@example.test", "password": "synthetic-password"}
call("/register", creds)
token = call("/login", creds)["token"]
project = call("/projects", {"name": "smoke"}, token)["id"]
host = TARGET.split("//")[1].split(":")[0]
env = call(f"/projects/{project}/environments", {"name": "demo", "kind": "local", "base_url": TARGET,
           "allowed_hosts": [host], "authorization_confirmed": True}, token)["id"]
model = {"roles": ["owner"], "principals": [
    {"id": n, "credential_ref": f"TM_SECRET_{n.upper()}", "login": {"path": "/login", "username": n}}
    for n in ("alice", "bob")], "tenants": [{"id": "a", "application_id": "org-a"}, {"id": "b", "application_id": "org-b"}]}
call(f"/environments/{env}/model?version=0", model, token, "PUT", "application/yaml")
job = call(f"/environments/{env}/check", {"path": "/me"}, token)["job_id"]
for _ in range(30):
    out = call(f"/environments/{env}/check/{job}", token=token)
    if out["state"] == "done":
        break
    time.sleep(1)
print(json.dumps(out))
assert out["result"]["ok"], "connectivity check failed"
