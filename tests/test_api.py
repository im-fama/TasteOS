"""Repo-level smoke test of the real API (app/backend/tasteos_api).

The detailed contract tests live in app/backend/tests; this checks the deployable entry point
(`app.main:app`), the endpoints E's smoke test and dashboards rely on, and the /metrics names
in contracts/metrics.md.
"""

import pytest
from fastapi.testclient import TestClient
from tasteos_api.config import Settings
from tasteos_api.main import create_app

import app.main  # noqa: F401  (puts app/backend on sys.path, as uvicorn app.main:app does)


@pytest.fixture()
def client(tmp_path):
    settings = Settings(database_url=f"sqlite:///{(tmp_path / 'smoke.db').as_posix()}")
    with TestClient(create_app(settings)) as c:
        yield c


def _login(client):
    auth = client.post("/auth/demo", json={"username": "vegan_vera"}).json()
    client.headers["Authorization"] = f"Bearer {auth['token']}"
    return auth["user"]["id"]


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["catalog_recipes"] > 0


def test_recommend_shape(client):
    uid = _login(client)
    r = client.post("/recommend", json={"user_id": uid, "k": 3})
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 3 and {"recipe", "score", "reasons"} <= set(items[0])


def test_recommend_requires_login(client):
    assert client.post("/recommend", json={"user_id": 1, "k": 3}).status_code == 401


def test_modify_has_diff_and_cost_fields(client):
    uid = _login(client)
    r = client.post(
        "/modify",
        json={"user_id": uid, "recipe_id": 100003, "constraints": {"diets": ["vegan"]}},
    )
    body = r.json()
    assert r.status_code == 200
    assert body["diff"] and {"prompt_tokens", "cost_usd"} <= set(body["usage"])


def test_feedback_and_metrics(client):
    uid = _login(client)
    r = client.post(
        "/feedback",
        json={"user_id": uid, "recipe_id": 100001, "event_type": "rating", "rating": 5},
    )
    assert r.status_code == 201
    text = client.get("/metrics").text
    assert "tasteos_http_requests_total" in text
    assert "tasteos_http_request_latency_seconds" in text
    assert 'tasteos_feedback_events_total{type="rating"}' in text
