"""Prometheus metrics exposed on GET /metrics.

Names and labels follow E's frozen contract (contracts/metrics.md) so the provisioned
Grafana dashboard and alert rules work unchanged:

  tasteos_http_requests_total{service, endpoint, method, status}
  tasteos_http_request_latency_seconds{service, endpoint}
  tasteos_feedback_events_total{type}
  tasteos_model_score
  tasteos_llm_tokens_total{kind}, tasteos_llm_cost_usd_total, tasteos_llm_fallback_total{reason}
      (owned by C; the app emits them from modify()'s `usage` only if C's package has not
       registered them itself, see ensure_llm_metrics())

Extra app-only metrics (additive, not in the contract) are prefixed tasteos_recommend_*,
tasteos_modify_* and tasteos_feedback_rating. Business KPIs for Grafana:
  click-through rate = sum(rate(tasteos_feedback_events_total{type="click"}[5m]))
                       / sum(rate(tasteos_recommend_impressions_total[5m]))
  rating rate        = sum(rate(tasteos_feedback_events_total{type="rating"}[5m]))
                       / sum(rate(tasteos_recommend_impressions_total[5m]))
"""

from __future__ import annotations

from prometheus_client import REGISTRY, Counter, Histogram

SERVICE = "api"

# --- E's contract ----------------------------------------------------------------
REQUESTS = Counter(
    "tasteos_http_requests_total", "HTTP requests", ["service", "endpoint", "method", "status"]
)
LATENCY = Histogram(
    "tasteos_http_request_latency_seconds",
    "HTTP latency",
    ["service", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
FEEDBACK = Counter("tasteos_feedback_events_total", "Feedback events", ["type"])
MODEL_SCORE = Histogram(
    "tasteos_model_score",
    "Recommendation score distribution",
    buckets=[round(0.1 * i, 1) for i in range(11)],
)

# --- app extras --------------------------------------------------------------------
RECOMMEND_REQUESTS = Counter(
    "tasteos_recommend_requests_total", "Recommendation calls", ["model_version", "fallback"]
)
RECOMMEND_IMPRESSIONS = Counter("tasteos_recommend_impressions_total", "Recipes shown in feeds")
RECOMMEND_SAFETY_FILTERED = Counter(
    "tasteos_recommend_safety_filtered_total",
    "Recipes the model returned that violated diet/allergy and were removed by the app",
)
RATING = Histogram("tasteos_feedback_rating", "Star ratings", buckets=(1, 2, 3, 4, 5))
MODIFY_REQUESTS = Counter(
    "tasteos_modify_requests_total",
    "Recipe modification calls",
    ["modifier_version", "guardrail_passed", "fallback_used"],
)
MODIFY_LATENCY = Histogram(
    "tasteos_modify_latency_seconds",
    "Modification latency",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20),
)


# --- LLM metrics (C's names) ---------------------------------------------------------
class _LLM:
    tokens: Counter | None = None
    cost: Counter | None = None
    fallback: Counter | None = None


LLM = _LLM()


def _registered(name: str) -> bool:
    return name in getattr(REGISTRY, "_names_to_collectors", {})


def ensure_llm_metrics() -> bool:
    """Register C's tasteos_llm_* metrics unless C's package already did.

    Returns True if the app owns them (and must increment them from `usage`).
    Called at startup, after the modifier backend has been imported.
    """
    if LLM.tokens is not None:
        return True
    if _registered("tasteos_llm_tokens_total") or _registered("tasteos_llm_tokens"):
        return False
    LLM.tokens = Counter("tasteos_llm_tokens_total", "LLM tokens", ["kind"])
    LLM.cost = Counter("tasteos_llm_cost_usd_total", "LLM cost in USD")
    LLM.fallback = Counter("tasteos_llm_fallback_total", "LLM fallbacks", ["reason"])
    return True
