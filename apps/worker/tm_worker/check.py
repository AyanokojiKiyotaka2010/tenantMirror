"""Connectivity and authentication check. Results never contain tokens or response bodies."""
import os

import httpx

from tm_worker.guard import Guard, Refused


def secret(ref: str, host: str) -> str:
    """A secret is usable only if the operator bound it to the target host."""
    value = os.environ.get(ref)
    hosts = os.environ.get(f"{ref}__HOSTS", "").lower().split(",")
    if not ref.startswith("TM_SECRET_") or not value or host not in hosts:
        raise Refused(f"secret {ref} is unavailable for this host")
    return value


def token_for(guard: Guard, base: str, host: str, principal: dict) -> str:
    value = secret(principal["credential_ref"], host)
    login = principal.get("login")
    if not login:
        return value
    res = guard.request("POST", base + login["path"], json={"username": login["username"], "password": value})
    token = res.json().get(login["token_field"]) if res.status_code == 200 else None
    if not isinstance(token, str):
        raise Refused("login failed")
    return token


def run(job: dict) -> dict:
    guard = Guard(job["allowed_hosts"])
    base, url = job["base_url"].rstrip("/"), httpx.URL(job["base_url"])
    results, seen = [], set()
    try:
        anonymous = guard.request("GET", base + job["path"]).status_code
    except (Refused, httpx.HTTPError, OSError, ValueError) as exc:
        return {"ok": False, "error": str(exc) if isinstance(exc, Refused) else "target unreachable"}
    for principal in job["principals"]:
        try:
            token = token_for(guard, base, url.host, principal)
            if token in seen:
                raise Refused("same token as another principal")
            seen.add(token)
            status = guard.request("GET", base + job["path"], headers={"Authorization": f"Bearer {token}"}).status_code
            results.append({"principal": principal["id"], "ok": status == 200, "status": status})
        except Refused as exc:
            results.append({"principal": principal["id"], "ok": False, "error": str(exc)})
        except (httpx.HTTPError, OSError, ValueError, AttributeError):
            results.append({"principal": principal["id"], "ok": False, "error": "request failed"})
    protected = anonymous in (401, 403)
    return {"ok": protected and all(r["ok"] for r in results), "anonymous_rejected": protected, "principals": results}
