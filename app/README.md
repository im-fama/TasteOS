# TasteOS application (`app/`, owner: D)

FastAPI backend + React (Vite, Tailwind) frontend. This is the production application from
brief item 7, and it captures the feedback that drives retraining (item 9).

```
app/
  Dockerfile               API image (build from the REPO ROOT so models/ and genai/ are importable)
  main.py                  `app.main:app` entry point kept from the repo skeleton
  requirements.txt         API runtime dependencies (also used by the root requirements-dev.txt)
  backend/
    tasteos_api/
      main.py              app factory, request-id + metrics middleware, JSON logs
      routes.py            all endpoints (see /docs)
      schemas.py           Pydantic models = the REST contract (contracts/openapi.json)
      security.py          password hashing + signed login tokens
      db.py                SQLAlchemy models (users, profiles, pantry, feedback, recommendation logs)
      catalog.py           loads A's data-v1 (or the bundled sample) and serves search
      adapters/            recommender.py (B), modifier.py (C), kb.py (app-side safety tagger, swaps)
      export.py            feedback -> A's ingestion CSV (CLI + GET /feedback/export)
      metrics.py           Prometheus metrics, names from contracts/metrics.md
      seed.py              3 demo personas
    tests/                 pytest: API contract + unit tests
  frontend/                React app; e2e/ holds the Playwright tests and the screenshot script
  loadtest/                Locust load test + results (README.md)
  docs/                    demo script, report section
  compose.app.yml          app-only stack (Postgres + API + web) for working on the app
```

## Run it

### Whole stack (what runs on EC2)

```bash
cp .env.example .env              # set SECRET_KEY (and passwords) - required
docker compose up -d --build      # web :8080, API :8000, MLflow :5000, Prometheus :9090, Grafana :3000
```

The API serves A's data-v1: the full `data/processed/recipes.parquet` if `dvc pull` has run,
otherwise A's committed sample (1,000 recipes). See `contracts/app_api.md`.

### App only (no MLflow/Grafana)

```bash
docker compose -f app/compose.app.yml up --build
# ports in use? API_PORT=18000 WEB_PORT=18080 docker compose -f app/compose.app.yml up --build
```

### Local dev (hot reload)

```bash
# backend (terminal 1)
cd app/backend
python -m venv .venv
.venv/Scripts/activate            # Windows (Git Bash); macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn tasteos_api.main:app --reload --env-file ../../.env  # loads the repo-root .env
# API: http://localhost:8000/docs and Prometheus metrics: http://localhost:8000/metrics
# with A's data: CATALOG_PATH=../../data/processed/sample/recipes_sample.parquet uvicorn ...

# frontend (terminal 2)
cd app/frontend
npm install
npm run dev                                    # http://localhost:5173 (proxies /api -> :8000)
```

Locally this uses SQLite (`app/backend/tasteos.db`). Delete the file to reset the database.

Users sign up with email + password (PBKDF2-hashed) and get a signed bearer token; the landing
page also has one-click demo personas. See `contracts/app_api.md` (Authentication).

## Tests

All of these run in CI (`.github/workflows/ci.yml`):

```bash
pytest                                          # from the repo root: root smoke tests + app/backend/tests
ruff check . && black --check .                 # line length 100, same config everywhere
cd app/backend  && python -m tasteos_api.openapi_export --check   # contract is up to date
cd app/frontend && npx tsc --noEmit && npm run build
cd app/frontend && npx playwright install chromium && npx playwright test   # own servers on 8765/5174
```

Load test: see [`loadtest/README.md`](loadtest/README.md) (0 failures, p95 90 ms at 50 users).
Screenshots of every page: `cd app/frontend && node e2e/screenshots.mjs <outDir>` (servers must be running).

## Configuration (env vars on the API)

| var | default | |
|---|---|---|
| `DATABASE_URL` | sqlite file | `postgresql+psycopg://user:pw@host:5432/db` in Docker |
| `CATALOG_PATH` | bundled sample | comma-separated candidates, first existing file wins |
| `RECOMMENDER_BACKEND` | `mock` | `mlflow` or `python:models.serve:recommend` |
| `MLFLOW_MODEL_URI` | `models:/tasteos-recommender/Production` | |
| `MODIFIER_BACKEND` | `mock` | `python:genai.service:modify` |
| `GEMINI_API_KEY` | unset | read by C's package |
| `SEED_DEMO` | `true` | creates vegan_vera, gf_gabe and omni_omar |
| `SECRET_KEY` | dev value (warns) | signs login tokens. **Required** by the root compose |
| `TOKEN_TTL_HOURS` | `168` | how long a login lasts |
| `ADMIN_TOKEN` | unset | if set, `/feedback/export` requires header `X-Admin-Token` |

## Integration checklist

- [x] **A:** data-v1 is read natively (sample now, full file after `dvc pull`).
- [x] **B:** `RECOMMENDER_BACKEND=mlflow` loads `models:/tasteos-recommender/Production`; the adapter maps
  the app's call to B's `predict(user_id, diet, k)` (see `contracts/recommend.md`). `/health` shows
  `recommender.healthy: true` and `version: tasteos-recommender:v<N>`.
- [x] **C:** `MODIFIER_BACKEND=python:genai.service:modify` works through `/modify` (rules-only with a
  notice until `GEMINI_API_KEY` is set).
- [x] **E:** API + web are in the root `docker-compose.yml`; `/metrics` uses the contract names.
- [x] **Loop:** the export is A's feedback-v1 format. E's retrain job pulls `GET /feedback/export?since=...`
      (plus `X-Admin-Token` if set), or runs `python -m tasteos_api.export` to drop a file in `data/feedback/inbox/`.

See [`../contracts/app_api.md`](../contracts/app_api.md) for the exact interfaces.
