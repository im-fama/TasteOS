# Load test (Locust), owner: D

`locustfile.py` replays the main user journey with demo personas: sign in, load the
personalised feed (`/recommend`), search (`/recipes?q=`), open a recipe, log click and rating
feedback, and occasionally rewrite a recipe (`/modify`).

```bash
pip install locust
locust -f app/loadtest/locustfile.py --host http://localhost:8000 \
       --headless -u 50 -r 10 -t 90s --csv app/loadtest/results/run
```

## Results (Tue Dec 8)

Setup: Docker stack from `app/compose.app.yml` (API container on Python 3.11 + Postgres 16)
on a laptop, catalogue = A's data-v1 sample (1,000 recipes), mock recommender and rules-only
modifier, 50 concurrent users (ramp 10/s), 90 seconds.

| Endpoint | Requests | Failures | Median | p95 | p99 |
|---|---:|---:|---:|---:|---:|
| `POST /recommend` | 657 | 0 | 67 ms | 100 ms | 160 ms |
| `POST /feedback` | 739 | 0 | 61 ms | 90 ms | 110 ms |
| `POST /modify` | 111 | 0 | 58 ms | 80 ms | 119 ms |
| `GET /recipes?q=` | 430 | 0 | 11 ms | 26 ms | 41 ms |
| `GET /recipes/{id}` | 508 | 0 | 8 ms | 22 ms | 32 ms |
| `GET /health` | 123 | 0 | 11 ms | 45 ms | 72 ms |
| **All** | **2,618** | **0 (0%)** | **55 ms** | **90 ms** | **130 ms** |

Throughput: about 29 requests/s sustained, no errors. Raw CSVs are in `results/`.

**Scaling to the full data-v1 (49k recipes).** Measured in-process with the catalogue
replicated to 49,000 recipes: one feed (`recommend`, k=48) takes about 85 ms and a text search
about 90 ms, both linear scans; the catalogue loads in about 9 s at startup.
Feed latency will therefore rise to roughly 150-250 ms p95 at this load on the full
catalogue, still well inside a 1 s budget.

**What this does not cover.** `/modify` here is the rules-only fallback. With C's Gemini
call the latency is dominated by the LLM (seconds), which is why the web server allows 60 s
for `/api/` and the app shows a loading state. B's real model will change `/recommend`
latency; rerun this test after it is plugged in (`RECOMMENDER_BACKEND`).
