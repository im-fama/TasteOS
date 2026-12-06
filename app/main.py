"""STUB API. D replaces the mock bodies with real calls to B's recommend() and C's modify().
The routes, payload shapes and /metrics names are the contract - change them only via PR."""

import time

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel

app = FastAPI(title="TasteOS API (stub)")

REQUESTS = Counter(
    "tasteos_http_requests_total", "HTTP requests", ["service", "endpoint", "method", "status"]
)
LATENCY = Histogram("tasteos_http_request_latency_seconds", "HTTP latency", ["service", "endpoint"])
FEEDBACK = Counter("tasteos_feedback_events_total", "Feedback events", ["type"])
SCORES = Histogram(
    "tasteos_model_score", "Recommendation score distribution", buckets=[0.1 * i for i in range(11)]
)
SERVICE = "api"


@app.middleware("http")
async def track(request: Request, call_next):
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        endpoint = request.url.path
        if endpoint != "/metrics":
            LATENCY.labels(SERVICE, endpoint).observe(time.perf_counter() - start)
            REQUESTS.labels(SERVICE, endpoint, request.method, str(status)).inc()


class RecommendRequest(BaseModel):
    user_id: str
    pantry: list[str] = []
    diet: list[str] = []
    k: int = 5


class ModifyRequest(BaseModel):
    recipe_id: str
    constraints: list[str]


class FeedbackEvent(BaseModel):
    user_id: str
    recipe_id: str
    type: str  # rating | cooked | skip
    value: float | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/recommend")
def recommend(req: RecommendRequest):
    items = [{"recipe_id": f"r{i}", "score": round(0.9 - i * 0.1, 2)} for i in range(req.k)]
    for it in items:
        SCORES.observe(it["score"])
    return {"items": items, "source": "stub"}


@app.post("/modify")
def modify(req: ModifyRequest):
    return {
        "recipe_id": req.recipe_id,
        "constraints": req.constraints,
        "diff": ["butter -> olive oil"],
        "tokens": 0,
        "cost_usd": 0.0,
        "source": "stub",
    }


@app.post("/feedback")
def feedback(ev: FeedbackEvent):
    FEEDBACK.labels(ev.type).inc()
    return {"stored": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
