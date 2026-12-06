from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tasteos_api.config import Settings
from tasteos_api.main import create_app


@pytest.fixture()
def settings(tmp_path) -> Settings:
    return Settings(database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}", seed_demo=True,
                    secret_key="test-secret")


@pytest.fixture()
def client(settings) -> TestClient:
    with TestClient(create_app(settings)) as c:
        yield c


def _sign_in(client: TestClient, auth: dict) -> dict:
    """Make `client` act as this user; returns the user dict."""
    client.headers["Authorization"] = f"Bearer {auth['token']}"
    return auth["user"]


@pytest.fixture()
def vera(client) -> dict:
    """Signed-in demo persona (vegan, tree-nut allergy)."""
    r = client.post("/auth/demo", json={"username": "vegan_vera"})
    assert r.status_code == 200, r.text
    return _sign_in(client, r.json())


@pytest.fixture()
def new_user(client) -> dict:
    r = client.post("/auth/signup", json={"display_name": "Test", "email": "Test.User@Example.com",
                                          "password": "s3cret-pass"})
    assert r.status_code == 201, r.text
    return _sign_in(client, r.json())
