import demo_app
from fastapi.testclient import TestClient

from tm_worker import seed

demo = TestClient(demo_app.app)


class FakeGuard:
    def request(self, method, url, **kwargs):
        return demo.request(method, url.removeprefix("http://demo"), **kwargs)


def job():
    def recipe(create, read, field):
        return {"create_path": create, "body": {field: "{marker}"}, "id_field": "id",
                "read_path": read, "delete_path": read}

    return {"base_url": "http://demo", "seed": 7, "per_type": 1, "ledger": [], "model": {
        "principals": [{"id": n, "credential_ref": "TM_SECRET_T",
                        "login": {"path": "/login", "username": n, "token_field": "token"}} for n in ("alice", "bob")],
        "tenants": [{"id": t, "application_id": t, "members": [{"principal": p}]}
                    for t, p in (("a", "alice"), ("b", "bob"))],
        "resource_types": [
            {"id": "doc", "parent": "project",
             "seed": recipe("/projects/{parent_id}/documents", "/documents/{id}", "text")},
            {"id": "project", "parent": None, "seed": recipe("/projects", "/projects/{id}", "name")}]}}


def test_seed_then_clean_only_own_records(monkeypatch):
    for key, value in (("TM_SECRET_T", "pw"), ("TM_SECRET_T__HOSTS", "demo"), ("DEMO_PASSWORD", "pw")):
        monkeypatch.setenv(key, value)
    task, ledger = job(), {}

    def report(entry):
        ledger[entry["ref"]] = dict(entry)

    assert seed.create(task, seed.Target(task, FakeGuard()), report) == "seeded"
    assert len(ledger) == 4 and len({e["marker"] for e in ledger.values()}) == 4
    assert seed.marker(7, "a", "doc", 0) == ledger["a/doc/0"]["marker"]
    # A ledger id that points at someone's other record must survive cleanup.
    foreign = ledger["a/doc/0"] | {"ref": "x", "id": "da"}
    task["ledger"] = [*ledger.values(), foreign]
    assert seed.cleanup(task, seed.Target(task, FakeGuard()), report) == "cleanup_incomplete"
    assert "da" in demo_app.DOCUMENTS and ledger["x"]["status"] == "cleanup_failed"
    assert all(e["status"] == "deleted" for k, e in ledger.items() if k != "x")


def test_ingest_needs_the_run_token():
    from test_projects import client

    url = "/internal/runs/00000000-0000-0000-0000-000000000000"
    assert client.post(url, json={"state": "cleaned"}).status_code == 403
