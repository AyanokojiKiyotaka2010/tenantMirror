"""The only way the worker sends HTTP to a target."""
import ipaddress
import os
import socket
from urllib.parse import urlsplit

import httpx

MAX_BODY = 1_000_000


class Refused(Exception):
    pass


class Guard:
    def __init__(self, allowed_hosts: list[str], max_requests: int = 50):
        self.allowed = {h.lower() for h in allowed_hosts}
        self.remaining = max_requests

    def resolve(self, host: str, port: int) -> str:
        private = {h for h in os.environ.get("TM_PRIVATE_HOSTS", "").lower().split(",") if h}
        addresses = [ipaddress.ip_address(i[4][0]) for i in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
        for ip in addresses:
            if ip.is_link_local or ip.is_multicast or ip.is_unspecified:
                raise Refused("address is never allowed")
            if not ip.is_global and host not in private:
                raise Refused("private address: the operator must list the host in TM_PRIVATE_HOSTS")
        return str(addresses[0])

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        if parts.scheme not in ("http", "https") or parts.username or host not in self.allowed:
            raise Refused("URL is not on the allowlist")
        if self.remaining <= 0:
            raise Refused("request limit reached")
        self.remaining -= 1
        port = parts.port or (443 if parts.scheme == "https" else 80)
        # Connect to the address that was checked, so DNS cannot change in between.
        pinned = httpx.URL(url).copy_with(host=self.resolve(host, port))
        headers = {"Host": parts.netloc} | kwargs.pop("headers", {})
        with httpx.Client(timeout=10, follow_redirects=False, trust_env=False) as client:
            req = client.build_request(method, pinned, headers=headers,
                                       extensions={"sni_hostname": host}, **kwargs)
            res = client.send(req, stream=True)
            body = b""
            for chunk in res.iter_bytes():
                body += chunk
                if len(body) > MAX_BODY:
                    raise Refused("response too large")
        if res.is_redirect:
            raise Refused("redirects are not followed")
        return httpx.Response(res.status_code, content=body)
