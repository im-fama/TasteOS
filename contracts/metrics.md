# /metrics contract (owner: E, frozen Mon Dec 7 noon)

Every service exposes `GET /metrics` in Prometheus text format using these names.
Change only by PR touching this file AND the stub together.

| Metric | Type | Labels | Who emits |
|---|---|---|---|
| tasteos_http_requests_total | counter | service, endpoint, method, status | D (middleware in app/main.py) |
| tasteos_http_request_latency_seconds | histogram | service, endpoint | D |
| tasteos_feedback_events_total | counter | type (rating/cooked/skip) | D |
| tasteos_model_score | histogram | - | B's model via D |
| tasteos_llm_tokens_total | counter | kind (prompt/completion) | C |
| tasteos_llm_cost_usd_total | counter | - | C |
| tasteos_llm_fallback_total | counter | reason | C |
| tasteos_drift_status | gauge | - (1 = ok, 0 = drift detected) | A (drift check) |
| tasteos_model_ndcg_at_10 | gauge | stage (production/candidate) | B / E retrain run |

Python: `from prometheus_client import Counter, Histogram, Gauge` - copy the pattern in `app/main.py`.
