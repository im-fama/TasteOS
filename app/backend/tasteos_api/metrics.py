"""Prometheus metrics exposed on GET /metrics.

Names follow the team fallback convention ({service}_requests_total,
_latency_seconds, _errors_total) until E publishes the final contract.
Derived KPIs for Grafana (E):
  click-through rate = rate(tasteos_feedback_events_total{event_type="click"}[5m])
                       / rate(tasteos_recommend_impressions_total[5m])
  rating rate        = rate(tasteos_feedback_events_total{event_type="rating"}[5m])
                       / rate(tasteos_recommend_impressions_total[5m])
"""

from prometheus_client import Counter, Histogram

REQUESTS = Counter(
    "tasteos_api_requests_total", "HTTP requests", ["method", "route", "status"]
)
LATENCY = Histogram(
    "tasteos_api_latency_seconds",
    "HTTP request latency",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
ERRORS = Counter("tasteos_api_errors_total", "Unhandled errors (HTTP 5xx)", ["route"])

RECOMMEND_REQUESTS = Counter(
    "tasteos_recommend_requests_total", "Recommendation calls", ["model_version", "fallback"]
)
RECOMMEND_SCORE = Histogram(
    "tasteos_recommend_score",
    "Scores of recommended items",
    buckets=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
)
RECOMMEND_IMPRESSIONS = Counter("tasteos_recommend_impressions_total", "Recipes shown in feeds")
RECOMMEND_SAFETY_FILTERED = Counter(
    "tasteos_recommend_safety_filtered_total",
    "Recipes the model returned that violated diet/allergy and were removed by the app",
)

FEEDBACK = Counter("tasteos_feedback_events_total", "Feedback events", ["event_type"])
RATING = Histogram("tasteos_feedback_rating", "Star ratings", buckets=(1, 2, 3, 4, 5))

MODIFY_REQUESTS = Counter(
    "tasteos_modify_requests_total",
    "Recipe modification calls",
    ["modifier_version", "guardrail_passed", "fallback_used"],
)
MODIFY_TOKENS = Counter("tasteos_modify_tokens_total", "LLM tokens used", ["kind"])
MODIFY_COST = Counter("tasteos_modify_cost_usd_total", "LLM cost in USD")
MODIFY_LATENCY = Histogram(
    "tasteos_modify_latency_seconds",
    "Modification latency",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20),
)
MODIFY_RETRIES = Counter(
    "tasteos_modify_retries_total",
    "Guardrail and JSON retry calls made by the recipe modifier",
)
MODIFY_REFUSALS = Counter(
    "tasteos_modify_refusals_total",
    "Modification calls refused or replaced by fallback",
    ["reason"],
)
MODIFY_BUDGET_SHUTDOWN = Counter(
    "tasteos_modify_budget_shutdowns_total",
    "Modification calls blocked by the Gemini budget",
)
