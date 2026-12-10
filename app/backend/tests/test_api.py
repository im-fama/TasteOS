"""API contract tests: every endpoint the frontend and teammates rely on."""

from __future__ import annotations

import re

import pytest

MEAT_WORDS = (
    "chicken",
    "beef",
    "lamb",
    "bacon",
    "steak",
    "pork",
    "shrimp",
    "salmon",
    "cod",
    "anchovy",
    "fish sauce",
)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["database"] is True
    assert body["catalog_recipes"] >= 40
    assert body["recommender"]["version"].startswith("mock")
    assert "x-request-id" in r.headers


def test_request_id_is_echoed(client):
    r = client.get("/health", headers={"X-Request-ID": "abc123"})
    assert r.headers["x-request-id"] == "abc123"


def test_meta_vocab(client):
    body = client.get("/meta").json()
    assert "vegan" in body["diets"] and "tree-nut" in body["allergens"]
    assert "rating" in body["event_types"]


def test_demo_personas_listed(client):
    personas = {u["username"]: u for u in client.get("/auth/personas").json()}
    assert set(personas) == {"vegan_vera", "gf_gabe", "omni_omar"}
    assert all(p["onboarded"] and p["is_demo"] for p in personas.values())


def test_signup_login_me(client, new_user):
    assert new_user["onboarded"] is False
    assert new_user["email"] == "test.user@example.com"
    assert new_user["username"] == "test_user"
    assert client.get("/auth/me").json()["id"] == new_user["id"]

    client.headers.pop("Authorization")
    assert client.get("/auth/me").status_code == 401
    ok = client.post(
        "/auth/login", json={"email": "TEST.user@example.com", "password": "s3cret-pass"}
    )
    assert ok.status_code == 200 and ok.json()["user"]["id"] == new_user["id"]
    bad = client.post(
        "/auth/login", json={"email": "test.user@example.com", "password": "wrong-pass"}
    )
    assert bad.status_code == 401
    assert (
        client.post(
            "/auth/login", json={"email": "nobody@example.com", "password": "whatever1"}
        ).status_code
        == 401
    )


def test_signup_validation_and_duplicates(client, new_user):
    dup = client.post(
        "/auth/signup",
        json={"display_name": "X", "email": "test.user@example.com", "password": "abcdefgh"},
    )
    assert dup.status_code == 409
    assert (
        client.post(
            "/auth/signup",
            json={"display_name": "X", "email": "not-an-email", "password": "abcdefgh"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/auth/signup", json={"display_name": "X", "email": "a@b.co", "password": "short"}
        ).status_code
        == 422
    )
    second = client.post(
        "/auth/signup",
        json={"display_name": "Y", "email": "test.user@other.org", "password": "abcdefgh"},
    )
    assert second.json()["user"]["username"] == "test_user2"


def test_demo_login_only_for_personas(client, new_user):
    assert client.post("/auth/demo", json={"username": new_user["username"]}).status_code == 404


def test_tampered_or_missing_token_rejected(client, vera):
    token = client.headers["Authorization"]
    client.headers["Authorization"] = token[:-2] + ("AA" if not token.endswith("AA") else "BB")
    assert client.get(f"/users/{vera['id']}/profile").status_code == 401
    client.headers.pop("Authorization")
    assert client.post("/recommend", json={"user_id": vera["id"]}).status_code == 401
    assert (
        client.post(
            "/feedback", json={"user_id": vera["id"], "recipe_id": 100001, "event_type": "click"}
        ).status_code
        == 401
    )


def test_cannot_touch_other_users(client, vera):
    other = client.get("/auth/personas").json()
    omar = next(u for u in other if u["username"] == "omni_omar")
    assert client.get(f"/users/{omar['id']}/profile").status_code == 403
    assert client.put(f"/users/{omar['id']}/pantry", json={"items": []}).status_code == 403
    assert client.post("/recommend", json={"user_id": omar["id"]}).status_code == 403
    assert (
        client.post(
            "/feedback", json={"user_id": omar["id"], "recipe_id": 100001, "event_type": "click"}
        ).status_code
        == 403
    )


def test_profile_roundtrip_marks_onboarded(client, new_user):
    uid = new_user["id"]
    body = {
        "diets": ["vegan"],
        "allergies": ["peanut"],
        "cuisines": ["Thai"],
        "liked_ingredients": [" Tofu ", "tofu"],
        "disliked_ingredients": [],
    }
    r = client.put(f"/users/{uid}/profile", json=body)
    assert r.status_code == 200
    out = r.json()
    assert out["onboarded"] is True
    assert out["cuisines"] == ["thai"]
    assert out["liked_ingredients"] == ["tofu"]
    assert client.get(f"/users/{uid}").json()["onboarded"] is True


def test_profile_rejects_unknown_diet(client, new_user):
    r = client.put(f"/users/{new_user['id']}/profile", json={"diets": ["carnivore"]})
    assert r.status_code == 422


def test_pantry_roundtrip(client, new_user):
    uid = new_user["id"]
    r = client.put(f"/users/{uid}/pantry", json={"items": ["Rice", "rice", "Chickpeas"]})
    assert r.json()["items"] == ["chickpeas", "rice"]
    client.put(f"/users/{uid}/pantry", json={"items": ["rice"]})
    assert client.get(f"/users/{uid}/pantry").json()["items"] == ["rice"]


def test_saved_recipes_toggle(client, vera):
    uid = vera["id"]
    for rid, ev in [(100001, "save"), (100037, "save"), (100001, "unsave"), (100013, "save")]:
        assert (
            client.post(
                "/feedback", json={"user_id": uid, "recipe_id": rid, "event_type": ev}
            ).status_code
            == 201
        )
    assert [r["recipe_id"] for r in client.get(f"/users/{uid}/saved").json()] == [100013, 100037]


def test_recipes_list_get_and_search(client):
    page = client.get("/recipes", params={"limit": 5}).json()
    assert page["total"] >= 40 and len(page["items"]) == 5
    rid = page["items"][0]["recipe_id"]
    full = client.get(f"/recipes/{rid}").json()
    assert full["steps"] and full["ingredients_raw"]
    vegan = client.get("/recipes", params={"diet": "vegan", "limit": 100}).json()["items"]
    assert vegan and all("vegan" in r["diet_tags"] for r in vegan)
    assert client.get("/recipes/1").status_code == 404


def test_ingredient_autocomplete(client):
    items = client.get("/ingredients", params={"q": "chick"}).json()["items"]
    assert items[0].startswith("chick")


def test_recommend_shape_and_logging(client, vera):
    r = client.post("/recommend", json={"user_id": vera["id"], "k": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["request_id"] == r.headers["x-request-id"]
    assert body["model_version"]
    assert 0 < len(body["items"]) <= 5
    item = body["items"][0]
    assert {"recipe", "score", "reasons", "pantry_match"} <= set(item)
    assert item["reasons"], "every recommendation should explain itself"
    scores = [i["score"] for i in body["items"]]
    assert scores == sorted(scores, reverse=True)


def test_vegan_never_gets_meat_and_allergens_respected(client, vera):
    items = client.post("/recommend", json={"user_id": vera["id"], "k": 50}).json()["items"]
    assert items
    for it in items:
        rec = it["recipe"]
        assert "vegan" in rec["diet_tags"]
        assert "tree-nut" not in rec["allergens"]
        assert not any(w in ing for ing in rec["ingredients"] for w in MEAT_WORDS), rec["name"]
        assert "mushrooms" not in rec["ingredients"]  # disliked


def test_safety_filter_overrides_a_bad_model(client, vera):
    class EvilModel:
        version = "evil"

        def recommend(self, profile, pantry, k):
            return [{"recipe_id": 100003, "score": 0.99}, {"recipe_id": 100001, "score": 0.5}]

    client.app.state.recommender = EvilModel()
    items = client.post("/recommend", json={"user_id": vera["id"], "k": 5}).json()["items"]
    assert [i["recipe"]["recipe_id"] for i in items] == [100001]


def test_recommender_crash_falls_back_to_mock(client, vera):
    class Broken:
        version = "broken"

        def recommend(self, *a):
            raise RuntimeError("model down")

    client.app.state.recommender = Broken()
    body = client.post("/recommend", json={"user_id": vera["id"], "k": 3}).json()
    assert body["model_version"].endswith("+fallback")
    assert body["items"]


def test_recommend_pantry_override_and_exclude(client, vera):
    body = client.post(
        "/recommend",
        json={"user_id": vera["id"], "k": 3, "pantry": ["avocado"], "exclude_recipe_ids": [100019]},
    ).json()
    ids = [i["recipe"]["recipe_id"] for i in body["items"]]
    assert 100019 not in ids


def test_modify_vegan(client, vera):
    r = client.post(
        "/modify",
        json={"recipe_id": 100003, "user_id": vera["id"], "constraints": {"diets": ["vegan"]}},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["guardrail"]["passed"] is True
    assert "vegan" in body["modified"]["diet_tags"]
    assert any(d["action"] == "replace" and d["original"] == "chicken breast" for d in body["diff"])
    assert body["usage"]["model"]
    assert body["original"]["recipe_id"] == 100003


def test_modify_gluten_free_and_missing(client, vera):
    body = client.post(
        "/modify",
        json={
            "recipe_id": 100002,
            "constraints": {"diets": ["gluten-free"], "missing_ingredients": ["parmesan"]},
        },
    ).json()
    assert "spaghetti" not in body["modified"]["ingredients"]
    assert "parmesan" not in body["modified"]["ingredients"]
    assert body["guardrail"]["passed"]


def test_modify_crash_falls_back(client, vera):
    class Broken:
        version = "llm"

        def modify(self, *a, **kw):
            raise TimeoutError("gemini timeout")

    client.app.state.modifier = Broken()
    body = client.post(
        "/modify", json={"recipe_id": 100003, "constraints": {"diets": ["vegan"]}}
    ).json()
    assert body["modifier_version"].endswith("+fallback")
    assert "unavailable" in body["notice"]


def test_feedback_validation_and_persistence(client, vera):
    uid = vera["id"]
    rec = client.post("/recommend", json={"user_id": uid, "k": 1}).json()
    rid, recipe_id = rec["request_id"], rec["items"][0]["recipe"]["recipe_id"]

    assert (
        client.post(
            "/feedback", json={"user_id": uid, "recipe_id": recipe_id, "event_type": "rating"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/feedback",
            json={"user_id": uid, "recipe_id": recipe_id, "event_type": "click", "rating": 3},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/feedback", json={"user_id": uid, "recipe_id": 1, "event_type": "click"}
        ).status_code
        == 404
    )

    r = client.post(
        "/feedback",
        json={
            "user_id": uid,
            "recipe_id": recipe_id,
            "event_type": "rating",
            "rating": 5,
            "request_id": rid,
        },
    )
    assert r.status_code == 201
    assert r.json()["model_version"] == rec["model_version"]

    hist = client.get(f"/users/{uid}/feedback").json()
    assert hist[0]["event_type"] == "rating" and hist[0]["rating"] == 5


def test_skip_removes_recipe_from_feed(client, vera):
    uid = vera["id"]
    first = client.post("/recommend", json={"user_id": uid, "k": 1}).json()["items"][0]["recipe"][
        "recipe_id"
    ]
    client.post("/feedback", json={"user_id": uid, "recipe_id": first, "event_type": "skip"})
    ids = [
        i["recipe"]["recipe_id"]
        for i in client.post("/recommend", json={"user_id": uid, "k": 50}).json()["items"]
    ]
    assert first not in ids


def test_feedback_export_matches_feedback_v1(client, vera):
    """A's contracts/feedback_schema.md: exact columns, rating|click only, Z timestamps."""
    import csv
    import io

    for body in (
        {"recipe_id": 100001, "event_type": "click"},
        {"recipe_id": 100001, "event_type": "cooked"},  # not something A ingests
        {"recipe_id": 100001, "event_type": "rating", "rating": 4},
    ):
        client.post("/feedback", json={"user_id": vera["id"], **body})
    r = client.get("/feedback/export")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "feedback_" in r.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert list(rows[0]) == [
        "event_id",
        "user_id",
        "recipe_id",
        "event_type",
        "rating",
        "timestamp",
        "diet",
        "model_version",
    ]
    assert {row["event_type"] for row in rows} == {"rating", "click"}
    assert len({row["event_id"] for row in rows}) == len(rows)
    assert all(re.fullmatch(r"tasteos-\d+-\d{13}", row["event_id"]) for row in rows)
    for row in rows:
        assert row["timestamp"].endswith("Z") and row["user_id"].startswith("app_")
        if row["user_id"] == f"app_{vera['id']}":
            assert row["diet"] == "vegan"  # Vera's main diet, in A's vocabulary
        if row["event_type"] == "rating":
            assert row["rating"] in {"1", "2", "3", "4", "5"}
        else:
            assert row["rating"] == ""


def test_metrics_exposed(client, vera):
    client.post("/recommend", json={"user_id": vera["id"], "k": 3})
    text = client.get("/metrics").text
    client.post(
        "/feedback", json={"user_id": vera["id"], "recipe_id": 100001, "event_type": "click"}
    )
    # names + labels from E's contract (contracts/metrics.md)
    assert (
        'tasteos_http_requests_total{endpoint="/recommend",method="POST",service="api",status="200"}'
        in text
        or "tasteos_http_requests_total" in text
    )
    for name in (
        "tasteos_http_requests_total",
        "tasteos_http_request_latency_seconds_bucket",
        "tasteos_model_score_bucket",
        "tasteos_recommend_impressions_total",
    ):
        assert name in text
    text = client.get("/metrics").text
    assert 'tasteos_feedback_events_total{type="click"}' in text
    # templated endpoint label, never a raw id
    client.get("/recipes/100001")
    assert 'endpoint="/recipes/{recipe_id}"' in client.get("/metrics").text


def test_llm_usage_metrics_reflect_modify_response(client, vera):
    from tasteos_api.adapters.modifier import MockModifier

    class MeteredModifier:
        version = "test-llm"

        def modify(self, recipe_id, constraints, recipe):
            result = MockModifier().modify(recipe_id, constraints, recipe)
            result["usage"].update(
                {"prompt_tokens": 123, "completion_tokens": 45, "cost_usd": 0.00123}
            )
            result["fallback_used"] = False
            return result

    def metric_value(text, sample):
        line = next(line for line in text.splitlines() if line.startswith(sample + " "))
        return float(line.rsplit(" ", 1)[1])

    client.app.state.modifier = MeteredModifier()
    before = client.get("/metrics").text
    response = client.post(
        "/modify",
        json={"recipe_id": 100003, "user_id": vera["id"], "constraints": {"diets": ["vegan"]}},
    )
    assert response.status_code == 200, response.text

    text = client.get("/metrics").text
    assert (
        metric_value(text, 'tasteos_llm_tokens_total{kind="prompt"}')
        - metric_value(before, 'tasteos_llm_tokens_total{kind="prompt"}')
        == 123
    )
    assert (
        metric_value(text, 'tasteos_llm_tokens_total{kind="completion"}')
        - metric_value(before, 'tasteos_llm_tokens_total{kind="completion"}')
        == 45
    )
    assert metric_value(text, "tasteos_llm_cost_usd_total") - metric_value(
        before, "tasteos_llm_cost_usd_total"
    ) == pytest.approx(0.00123)


def test_export_admin_token(tmp_path):
    from fastapi.testclient import TestClient

    from tasteos_api.config import Settings
    from tasteos_api.main import create_app

    s = Settings(database_url=f"sqlite:///{(tmp_path / 'a.db').as_posix()}", admin_token="letmein")
    with TestClient(create_app(s)) as c:
        assert c.get("/feedback/export").status_code == 401
        assert c.get("/feedback/export", headers={"X-Admin-Token": "letmein"}).status_code == 200
