[1mdiff --git a/app/backend/tasteos_api/main.py b/app/backend/tasteos_api/main.py[m
[1mindex 8af2f2f..9b60cc3 100644[m
[1m--- a/app/backend/tasteos_api/main.py[m
[1m+++ b/app/backend/tasteos_api/main.py[m
[36m@@ -68,11 +68,12 @@[m [mdef create_app(settings: Settings | None = None) -> FastAPI:[m
         st.engine = make_engine(settings.database_url)[m
         Base.metadata.create_all(st.engine)[m
         st.SessionLocal = make_sessionmaker(st.engine)[m
[31m-        st.catalog = Catalog.load(settings.catalog_path)[m
[32m+[m[32m        st.catalog = Catalog.load_first(settings.catalog_path)[m
         st.recommender, st.recommender_error = load_recommender([m
             settings.recommender_backend, st.catalog, settings.mlflow_model_uri[m
         )[m
         st.modifier, st.modifier_error = load_modifier(settings.modifier_backend)[m
[32m+[m[32m        st.app_emits_llm_metrics = metrics.ensure_llm_metrics()[m
         st.fallback_recommender = MockRecommender(st.catalog)[m
         st.fallback_modifier = MockModifier()[m
         if settings.seed_demo:[m
[36m@@ -112,9 +113,8 @@[m [mdef create_app(settings: Settings | None = None) -> FastAPI:[m
         try:[m
             response = await call_next(request)[m
         except Exception:[m
[31m-            route = getattr(request.scope.get("route"), "path", "unmatched")[m
[31m-            metrics.ERRORS.labels(route).inc()[m
[31m-            metrics.REQUESTS.labels(request.method, route, "500").inc()[m
[32m+[m[32m            endpoint = getattr(request.scope.get("route"), "path", "unmatched")[m
[32m+[m[32m            metrics.REQUESTS.labels(metrics.SERVICE, endpoint, request.method, "500").inc()[m
             log.exception("unhandled error", extra={"request_id": rid, "path": request.url.path})[m
             return JSONResponse([m
                 {"detail": "internal server error", "request_id": rid},[m
[36m@@ -122,19 +122,21 @@[m [mdef create_app(settings: Settings | None = None) -> FastAPI:[m
                 headers={"X-Request-ID": rid},[m
             )[m
         elapsed = time.perf_counter() - start[m
[31m-        route = getattr(request.scope.get("route"), "path", "unmatched")[m
[31m-        metrics.REQUESTS.labels(request.method, route, str(response.status_code)).inc()[m
[31m-        metrics.LATENCY.labels(request.method, route).observe(elapsed)[m
[31m-        if response.status_code >= 500:[m
[31m-            metrics.ERRORS.labels(route).inc()[m
[32m+[m[32m        # route template (e.g. /recipes/{recipe_id}) keeps label cardinality bounded[m
[32m+[m[32m        endpoint = getattr(request.scope.get("route"), "path", "unmatched")[m
         response.headers["X-Request-ID"] = rid[m
[31m-        if route not in ("/metrics", "/health"):[m
[32m+[m[32m        if endpoint != "/metrics":[m
[32m+[m[32m            metrics.REQUESTS.labels([m
[32m+[m[32m                metrics.SERVICE, endpoint, request.method, str(response.status_code)[m
[32m+[m[32m            ).inc()[m
[32m+[m[32m            metrics.LATENCY.labels(metrics.SERVICE, endpoint).observe(elapsed)[m
[32m+[m[32m        if endpoint not in ("/metrics", "/health"):[m
             log.info([m
                 "request",[m
                 extra={[m
                     "request_id": rid,[m
                     "method": request.method,[m
[31m-                    "route": route,[m
[32m+[m[32m                    "route": endpoint,[m
                     "status": response.status_code,[m
                     "latency_ms": round(elapsed * 1000, 2),[m
                 },[m
[1mdiff --git a/app/backend/tasteos_api/metrics.py b/app/backend/tasteos_api/metrics.py[m
[1mindex 95ee43f..e506e82 100644[m
[1m--- a/app/backend/tasteos_api/metrics.py[m
[1m+++ b/app/backend/tasteos_api/metrics.py[m
[36m@@ -1,64 +1,94 @@[m
 """Prometheus metrics exposed on GET /metrics.[m
 [m
[31m-Names follow the team fallback convention ({service}_requests_total,[m
[31m-_latency_seconds, _errors_total) until E publishes the final contract.[m
[31m-Derived KPIs for Grafana (E):[m
[31m-  click-through rate = rate(tasteos_feedback_events_total{event_type="click"}[5m])[m
[31m-                       / rate(tasteos_recommend_impressions_total[5m])[m
[31m-  rating rate        = rate(tasteos_feedback_events_total{event_type="rating"}[5m])[m
[31m-                       / rate(tasteos_recommend_impressions_total[5m])[m
[32m+[m[32mNames and labels follow E's frozen contract (contracts/metrics.md) so the provisioned[m
[32m+[m[32mGrafana dashboard and alert rules work unchanged:[m
[32m+[m
[32m+[m[32m  tasteos_http_requests_total{service, endpoint, method, status}[m
[32m+[m[32m  tasteos_http_request_latency_seconds{service, endpoint}[m
[32m+[m[32m  tasteos_feedback_events_total{type}[m
[32m+[m[32m  tasteos_model_score[m
[32m+[m[32m  tasteos_llm_tokens_total{kind}, tasteos_llm_cost_usd_total, tasteos_llm_fallback_total{reason}[m
[32m+[m[32m      (owned by C; the app emits them from modify()'s `usage` only if C's package has not[m
[32m+[m[32m       registered them itself, see ensure_llm_metrics())[m
[32m+[m
[32m+[m[32mExtra app-only metrics (additive, not in the contract) are prefixed tasteos_recommend_*,[m
[32m+[m[32mtasteos_modify_* and tasteos_feedback_rating. Business KPIs for Grafana:[m
[32m+[m[32m  click-through rate = sum(rate(tasteos_feedback_events_total{type="click"}[5m]))[m
[32m+[m[32m                       / sum(rate(tasteos_recommend_impressions_total[5m]))[m
[32m+[m[32m  rating rate        = sum(rate(tasteos_feedback_events_total{type="rating"}[5m]))[m
[32m+[m[32m                       / sum(rate(tasteos_recommend_impressions_total[5m]))[m
 """[m
 [m
[31m-from prometheus_client import Counter, Histogram[m
[32m+[m[32mfrom __future__ import annotations[m
[32m+[m
[32m+[m[32mfrom prometheus_client import REGISTRY, Counter, Histogram[m
 [m
[31m-REQUESTS = Counter("tasteos_api_requests_total", "HTTP requests", ["method", "route", "status"])[m
[32m+[m[32mSERVICE = "api"[m
[32m+[m
[32m+[m[32m# --- E's contract ----------------------------------------------------------------[m
[32m+[m[32mREQUESTS = Counter([m
[32m+[m[32m    "tasteos_http_requests_total", "HTTP requests", ["service", "endpoint", "method", "status"][m
[32m+[m[32m)[m
 LATENCY = Histogram([m
[31m-    "tasteos_api_latency_seconds",[m
[31m-    "HTTP request latency",[m
[31m-    ["method", "route"],[m
[32m+[m[32m    "tasteos_http_request_latency_seconds",[m
[32m+[m[32m    "HTTP latency",[m
[32m+[m[32m    ["service", "endpoint"],[m
     buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),[m
 )[m
[31m-ERRORS = Counter("tasteos_api_errors_total", "Unhandled errors (HTTP 5xx)", ["route"])[m
[32m+[m[32mFEEDBACK = Counter("tasteos_feedback_events_total", "Feedback events", ["type"])[m
[32m+[m[32mMODEL_SCORE = Histogram([m
[32m+[m[32m    "tasteos_model_score",[m
[32m+[m[32m    "Recommendation score distribution",[m
[32m+[m[32m    buckets=[round(0.1 * i, 1) for i in range(11)],[m
[32m+[m[32m)[m
 [m
[32m+[m[32m# --- app extras --------------------------------------------------------------------[m
 RECOMMEND_REQUESTS = Counter([m
     "tasteos_recommend_requests_total", "Recommendation calls", ["model_version", "fallback"][m
 )[m
[31m-RECOMMEND_SCORE = Histogram([m
[31m-    "tasteos_recommend_score",[m
[31m-    "Scores of recommended items",[m
[31m-    buckets=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),[m
[31m-)[m
 RECOMMEND_IMPRESSIONS = Counter("tasteos_recommend_impressions_total", "Recipes shown in feeds")[m
 RECOMMEND_SAFETY_FILTERED = Counter([m
     "tasteos_recommend_safety_filtered_total",[m
     "Recipes the model returned that violated diet/allergy and were removed by the app",[m
 )[m
[31m-[m
[31m-FEEDBACK = Counter("tasteos_feedback_events_total", "Feedback events", ["event_type"])[m
 RATING = Histogram("tasteos_feedback_rating", "Star ratings", buckets=(1, 2, 3, 4, 5))[m
[31m-[m
 MODIFY_REQUESTS = Counter([m
     "tasteos_modify_requests_total",[m
     "Recipe modification calls",[m
     ["modifier_version", "guardrail_passed", "fallback_used"],[m
 )[m
[31m-MODIFY_TOKENS = Counter("tasteos_modify_tokens_total", "LLM tokens used", ["kind"])[m
[31m-MODIFY_COST = Counter("tasteos_modify_cost_usd_total", "LLM cost in USD")[m
 MODIFY_LATENCY = Histogram([m
     "tasteos_modify_latency_seconds",[m
     "Modification latency",[m
     buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20),[m
 )[m
[31m-MODIFY_RETRIES = Counter([m
[31m-    "tasteos_modify_retries_total",[m
[31m-    "Guardrail and JSON retry calls made by the recipe modifier",[m
[31m-)[m
[31m-MODIFY_REFUSALS = Counter([m
[31m-    "tasteos_modify_refusals_total",[m
[31m-    "Modification calls refused or replaced by fallback",[m
[31m-    ["reason"],[m
[31m-)[m
[31m-MODIFY_BUDGET_SHUTDOWN = Counter([m
[31m-    "tasteos_modify_budget_shutdowns_total",[m
[31m-    "Modification calls blocked by the Gemini budget",[m
[31m-)[m
[32m+[m
[32m+[m
[32m+[m[32m# --- LLM metrics (C's names) ---------------------------------------------------------[m
[32m+[m[32mclass _LLM:[m
[32m+[m[32m    tokens: Counter | None = None[m
[32m+[m[32m    cost: Counter | None = None[m
[32m+[m[32m    fallback: Counter | None = None[m
[32m+[m
[32m+[m
[32m+[m[32mLLM = _LLM()[m
[32m+[m
[32m+[m
[32m+[m[32mdef _registered(name: str) -> bool:[m
[32m+[m[32m    return name in getattr(REGISTRY, "_names_to_collectors", {})[m
[32m+[m
[32m+[m
[32m+[m[32mdef ensure_llm_metrics() -> bool:[m
[32m+[m[32m    """Register C's tasteos_llm_* metrics unless C's package already did.[m
[32m+[m
[32m+[m[32m    Returns True if the app owns them (and must increment them from `usage`).[m
[32m+[m[32m    Called at startup, after the modifier backend has been imported.[m
[32m+[m[32m    """[m
[32m+[m[32m    if LLM.tokens is not None:[m
[32m+[m[32m        return True[m
[32m+[m[32m    if _registered("tasteos_llm_tokens_total") or _registered("tasteos_llm_tokens"):[m
[32m+[m[32m        return False[m
[32m+[m[32m    LLM.tokens = Counter("tasteos_llm_tokens_total", "LLM tokens", ["kind"])[m
[32m+[m[32m    LLM.cost = Counter("tasteos_llm_cost_usd_total", "LLM cost in USD")[m
[32m+[m[32m    LLM.fallback = Counter("tasteos_llm_fallback_total", "LLM fallbacks", ["reason"])[m
[32m+[m[32m    return True[m
