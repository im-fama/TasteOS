from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_recommend_shape():
    r = client.post("/recommend", json={"user_id": "u1", "k": 3})
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 3 and {"recipe_id", "score"} <= set(items[0])


def test_modify_has_diff_and_cost_fields():
    r = client.post("/modify", json={"recipe_id": "r1", "constraints": ["vegan"]})
    body = r.json()
    assert "diff" in body and "tokens" in body and "cost_usd" in body


def test_feedback_and_metrics():
    client.post(
        "/feedback", json={"user_id": "u1", "recipe_id": "r1", "type": "rating", "value": 5}
    )
    text = client.get("/metrics").text
    assert "tasteos_http_requests_total" in text
    assert "tasteos_feedback_events_total" in text
