"""Locust load test for the TasteOS API (owner: D).

Simulates the main user journey: sign in as a demo persona, load the feed, browse and open
recipes, give feedback, and occasionally ask for a modified recipe.

    pip install locust
    locust -f app/loadtest/locustfile.py --host http://localhost:8000 \
           --headless -u 50 -r 10 -t 2m --csv app/loadtest/results/run

Results and how to read them: app/loadtest/README.md
"""

import random

from locust import HttpUser, between, task

PERSONAS = ["vegan_vera", "gf_gabe", "omni_omar"]
SEARCHES = ["curry", "chicken", "salad", "soup", "pasta", "chickpeas", "tacos", "cake"]


class Cook(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        auth = self.client.post("/auth/demo", json={"username": random.choice(PERSONAS)}).json()
        self.client.headers["Authorization"] = f"Bearer {auth['token']}"
        self.user_id = auth["user"]["id"]
        self.recipe_ids: list[int] = []
        self.request_id: str | None = None

    @task(5)
    def feed(self):
        r = self.client.post("/recommend", json={"user_id": self.user_id, "k": 16})
        if r.ok:
            body = r.json()
            self.request_id = body["request_id"]
            self.recipe_ids = [i["recipe"]["recipe_id"] for i in body["items"]] or self.recipe_ids

    @task(3)
    def explore(self):
        self.client.get(
            "/recipes", params={"q": random.choice(SEARCHES), "limit": 24}, name="/recipes?q=..."
        )

    @task(4)
    def open_recipe(self):
        if not self.recipe_ids:
            return
        rid = random.choice(self.recipe_ids)
        self.client.get(f"/recipes/{rid}", name="/recipes/{recipe_id}")
        self.client.post(
            "/feedback",
            json={
                "user_id": self.user_id,
                "recipe_id": rid,
                "event_type": "click",
                "request_id": self.request_id,
            },
        )

    @task(2)
    def rate(self):
        if not self.recipe_ids:
            return
        self.client.post(
            "/feedback",
            json={
                "user_id": self.user_id,
                "recipe_id": random.choice(self.recipe_ids),
                "event_type": "rating",
                "rating": random.randint(3, 5),
                "request_id": self.request_id,
            },
        )

    @task(1)
    def modify(self):
        if not self.recipe_ids:
            return
        self.client.post(
            "/modify",
            json={
                "user_id": self.user_id,
                "recipe_id": random.choice(self.recipe_ids),
                "constraints": {"diets": ["vegan"]},
            },
        )

    @task(1)
    def health(self):
        self.client.get("/health")
