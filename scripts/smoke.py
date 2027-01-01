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
seeds = [{"id": "project", "owner_field": "org", "seed": {"create_path": "/projects", "body": {"name": "{marker}"},
          "read_path": "/projects/{id}", "delete_path": "/projects/{id}"}},
         {"id": "document", "owner_field": "org", "parent": "project", "seed": {
             "create_path": "/projects/{parent_id}/documents", "body": {"text": "{marker}"},
             "read_path": "/documents/{id}", "delete_path": "/documents/{id}"}}]
model = {"roles": ["owner"], "resource_types": seeds, "principals": [
    {"id": n, "credential_ref": f"TM_SECRET_{n.upper()}", "login": {"path": "/login", "username": n}}
    for n in ("alice", "bob")], "tenants": [
    {"id": t, "application_id": f"org-{t}", "members": [{"principal": p, "role": "owner"}]}
    for t, p in (("a", "alice"), ("b", "bob"))]}
call(f"/environments/{env}/model?version=0", model, token, "PUT", "application/yaml")
job = call(f"/environments/{env}/check", {"path": "/me"}, token)["job_id"]
for _ in range(30):
    out = call(f"/environments/{env}/check/{job}", token=token)
    if out["state"] == "done":
        break
    time.sleep(1)
print(json.dumps(out))
assert out["result"]["ok"], "connectivity check failed"


def wait(run, *states):
    for _ in range(60):
        out = call(f"/runs/{run}", token=token)
        if out["state"] in states:
            return out
        time.sleep(1)
    raise AssertionError(f"run stuck in {out['state']}")


run = call(f"/environments/{env}/runs", {"seed": 48291}, token)["run_id"]
seeded = wait(run, "seeded", "seed_incomplete")
assert seeded["state"] == "seeded" and len(seeded["ledger"]) == 4, seeded
call(f"/runs/{run}/cleanup", {}, token)
cleaned = wait(run, "cleaned", "cleanup_incomplete")
assert cleaned["state"] == "cleaned", cleaned
print("seeded and cleaned 4 synthetic records")
