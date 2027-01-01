"""Create synthetic records through the target's own API, and remove only those."""
import hashlib
import json
from collections.abc import Callable

import httpx

from tm_worker.check import token_for
from tm_worker.guard import Guard, Refused

ERRORS = (Refused, httpx.HTTPError, OSError, ValueError, KeyError, AttributeError)


def marker(seed: int, tenant: str, rtype: str, index: int) -> str:
    digest = hashlib.sha256(json.dumps([seed, tenant, rtype, index]).encode()).hexdigest()[:8]
    return f"TM_{tenant}_{digest}_{rtype}".upper()


def fill(value: object, values: dict) -> object:
    if isinstance(value, str):
        for key, replacement in values.items():
            value = value.replace("{" + key + "}", str(replacement))
        return value
    if isinstance(value, dict):
        return {k: fill(v, values) for k, v in value.items()}
    return [fill(v, values) for v in value] if isinstance(value, list) else value


class Target:
    def __init__(self, job: dict, guard: Guard | None = None):
        self.guard = guard or Guard(job["allowed_hosts"], max_requests=300)
        self.base = job["base_url"].rstrip("/")
        self.host = httpx.URL(self.base).host
        self.model = job["model"]
        self.tokens: dict[str, str] = {}

    def call(self, tenant: str, method: str, path: str, body: object = None) -> httpx.Response:
        """Act as the tenant's first member, who owns the seeded records."""
        members = next(t for t in self.model["tenants"] if t["id"] == tenant)["members"]
        if not members:
            raise Refused(f"tenant {tenant} has no member")
        name = members[0]["principal"]
        if name not in self.tokens:
            principal = next(p for p in self.model["principals"] if p["id"] == name)
            self.tokens[name] = token_for(self.guard, self.base, self.host, principal)
        headers = {"Authorization": f"Bearer {self.tokens[name]}"}
        return self.guard.request(method, self.base + path, headers=headers,
                                  **({} if body is None else {"json": body}))


def ordered(types: list[dict]) -> list[dict]:
    done: list[dict] = []
    while True:
        ready = [t for t in types if t not in done and t.get("seed")
                 and (t["parent"] is None or t["parent"] in [d["id"] for d in done])]
        if not ready:
            return done
        done += ready


def create(job: dict, target: Target, report: Callable[[dict], None]) -> str:
    ids: dict[tuple, str] = {}
    failed = False
    for rtype in ordered(target.model["resource_types"]):
        recipe = rtype["seed"]
        for tenant in target.model["tenants"]:
            for index in range(job["per_type"]):
                entry = {"ref": f"{tenant['id']}/{rtype['id']}/{index}", "tenant": tenant["id"], "type": rtype["id"],
                         "marker": marker(job["seed"], tenant["id"], rtype["id"], index), "id": None,
                         "parent_id": None, "method": "api", "status": "creating"}
                if rtype["parent"]:
                    entry["parent_id"] = ids.get((tenant["id"], rtype["parent"], index))
                    if entry["parent_id"] is None:
                        failed = True
                        continue
                values = {"marker": entry["marker"], "parent_id": entry["parent_id"],
                          "application_id": tenant["application_id"]}
                report(entry)  # recorded before the request, so a crash leaves a trace
                try:
                    res = target.call(tenant["id"], "POST", fill(recipe["create_path"], values),
                                      fill(recipe["body"], values))
                    if res.status_code not in (200, 201):
                        raise Refused(f"create returned {res.status_code}")
                    entry["id"] = str(res.json()[recipe["id_field"]])
                    report(entry)
                    read = target.call(tenant["id"], "GET", fill(recipe["read_path"], values | {"id": entry["id"]}))
                    if read.status_code != 200 or entry["marker"] not in read.text:
                        raise Refused("owner could not confirm the record")
                    entry["status"] = "created"
                    ids[(tenant["id"], rtype["id"], index)] = entry["id"]
                except ERRORS as exc:
                    entry["status"] = "unverified" if entry["id"] else "unknown"
                    entry["error"] = str(exc) if isinstance(exc, Refused) else type(exc).__name__
                    failed = True
                report(entry)
    return "seed_incomplete" if failed or not ids else "seeded"


def cleanup(job: dict, target: Target, report: Callable[[dict], None]) -> str:
    recipes = {t["id"]: t.get("seed") for t in target.model["resource_types"]}
    left = False
    for entry in reversed(job["ledger"]):
        if entry["status"] == "deleted":
            continue
        if entry["id"] is None:
            left = True  # may exist on the target; never guess which record it is
            continue
        recipe = recipes[entry["type"]]
        values = {"id": entry["id"], "parent_id": entry["parent_id"], "marker": entry["marker"]}
        try:
            path = fill(recipe["read_path"], values)
            before = target.call(entry["tenant"], "GET", path)
            if before.status_code not in (404, 410):
                if before.status_code != 200 or entry["marker"] not in before.text:
                    raise Refused("record does not carry this run's marker, not deleted")
                for _ in range(3):
                    if target.call(entry["tenant"], "DELETE", fill(recipe["delete_path"], values)).status_code < 500:
                        break
                if target.call(entry["tenant"], "GET", path).status_code not in (404, 410):
                    raise Refused("record is still present after delete")
            entry = entry | {"status": "deleted", "error": None}
        except ERRORS as exc:
            entry = entry | {"status": "cleanup_failed",
                             "error": str(exc) if isinstance(exc, Refused) else type(exc).__name__}
            left = True
        report(entry)
    return "cleanup_incomplete" if left else "cleaned"


def run(job: dict, ingest: str) -> None:
    def post(body: dict) -> None:
        httpx.post(f"{ingest}/internal/runs/{job['run_id']}", json=body, timeout=10, trust_env=False,
                   headers={"X-Run-Token": job["token"]}).raise_for_status()

    action = cleanup if job["action"] == "cleanup" else create
    state = action(job, Target(job), lambda entry: post({"entry": entry}))
    post({"state": state})
