import pytest

from tm_worker.check import secret
from tm_worker.guard import Guard, Refused


@pytest.mark.parametrize("url", ["http://other.test/", "file:///etc/passwd", "http://u:p@127.0.0.1/"])
def test_off_allowlist_is_refused(url):
    with pytest.raises(Refused):
        Guard(["127.0.0.1"]).request("GET", url)


def test_private_and_metadata_addresses(monkeypatch):
    monkeypatch.delenv("TM_PRIVATE_HOSTS", raising=False)
    with pytest.raises(Refused):
        Guard(["127.0.0.1"]).request("GET", "http://127.0.0.1/")
    monkeypatch.setenv("TM_PRIVATE_HOSTS", "169.254.169.254")
    with pytest.raises(Refused):
        Guard(["169.254.169.254"]).request("GET", "http://169.254.169.254/")


def test_secret_is_bound_to_host(monkeypatch):
    monkeypatch.setenv("TM_SECRET_X", "v")
    monkeypatch.setenv("TM_SECRET_X__HOSTS", "demo")
    monkeypatch.setenv("TM_REDIS_URL__HOSTS", "demo")
    assert secret("TM_SECRET_X", "demo") == "v"
    for ref, host in (("TM_SECRET_X", "evil.test"), ("TM_REDIS_URL", "demo")):
        with pytest.raises(Refused):
            secret(ref, host)
