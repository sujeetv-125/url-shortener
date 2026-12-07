import pytest
from fastapi.testclient import TestClient

import main


class FakeRedis:
    def __init__(self):
        self.values = {}

    def ping(self):
        return True

    def set(self, key, value, ex=None, nx=False):
        if nx and key in self.values:
            return None
        self.values[key] = value
        return True

    def get(self, key):
        return self.values.get(key)


@pytest.fixture
def api(monkeypatch):
    fake_redis = FakeRedis()
    monkeypatch.setattr(main, "redis_client", fake_redis)
    return TestClient(main.app), fake_redis


def test_shorten_normalizes_bare_domain(api):
    client, store = api

    response = client.post("/api/shorten", json={"url": "example.com/path"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["short_code"]
    assert len(payload["short_code"]) == 8
    assert payload["expires_in"] == 86400
    assert store.get(f"url:{payload['short_code']}") == "https://example.com/path"


@pytest.mark.parametrize("url", ["javascript:alert(1)", "ftp://example.com/file"])
def test_rejects_non_http_schemes(api, url):
    client, _ = api

    response = client.post("/api/shorten", json={"url": url})

    assert response.status_code == 422


def test_short_code_collision_retries(api, monkeypatch):
    client, store = api
    store.values["url:collision"] = "https://existing.example/"
    codes = iter(["collision", "unique123"])
    monkeypatch.setattr(main, "generate_short_id", lambda: next(codes))

    response = client.post("/api/shorten", json={"url": "https://new.example"})

    assert response.status_code == 200
    assert response.json()["short_code"] == "unique123"


def test_lookup_returns_saved_url(api):
    client, store = api
    store.values["url:abc123XY"] = "https://example.com/"

    response = client.get("/r/abc123XY")

    assert response.status_code == 200
    assert response.json() == {"url": "https://example.com/"}


def test_unknown_or_expired_code_returns_404(api):
    client, _ = api

    response = client.get("/r:missing")

    assert response.status_code == 404


def test_health_reports_redis_unavailable(api, monkeypatch):
    client, _ = api

    def fail_ping():
        raise main.redis.RedisError("offline")

    monkeypatch.setattr(main.redis_client, "ping", fail_ping)
    response = client.get("/api/health")

    assert response.status_code == 503
