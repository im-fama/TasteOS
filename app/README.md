# TasteOS application (`app/`, owner: D)

FastAPI backend + React (Vite, Tailwind) frontend. This is the production application from
brief item 7, and it captures the feedback that drives retraining (item 9).

```
app/
  backend/                 FastAPI service
    tasteos_api/
      main.py              app factory, request-id + metrics middleware, JSON logs
      routes.py            all endpoints (see /docs)
      schemas.py           Pydantic models = the REST contract
      security.py          password hashing + signed login tokens
      db.py                SQLAlchemy models (users, profiles, pantry, feedback, recommendation logs)
      catalog.py           loads the recipe catalogue (sample now, A's data-v1 later)
      adapters/            recommender.py (B), modifier.py (C), kb.py (mock tagger and swaps)
      export.py            feedback -> A's ingestion CSV (CLI + GET /feedback/export)
      seed.py              3 demo personas
      openapi_export.py    writes contracts/openapi.json
    tests/                 pytest: API contract + unit tests
  frontend/                React app; e2e/ holds the Playwright tests
  compose.app.yml          Postgres + API + web
```

## Run it

### Option A: Docker (easiest, no Python or Node needed)

```bash
docker compose -f app/compose.app.yml up --build
```

* App: http://localhost:8080
* API docs: http://localhost:8000/docs
* Metrics: http://localhost:8000/metrics

Ports already in use? Override them: `API_PORT=18000 WEB_PORT=18080 docker compose -f app/compose.app.yml up --build`

Upgrading from a build before sign-up existed? Reset the database once:
`docker compose -f app/compose.app.yml down -v` (the users table gained columns).

### Option B: local dev (hot reload)

```bash
# backend (terminal 1)
cd app/backend
python -m venv .venv
.venv/Scripts/activate            # Windows (Git Bash); macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn tasteos_api.main:app --reload          # http://localhost:8000/docs

# frontend (terminal 2)
cd app/frontend
npm install
npm run dev                                    # http://localhost:5173 (proxies /api -> :8000)
```

Users sign up with email + password (PBKDF2-hashed) and get a signed bearer token; see
`contracts/README.md` (Authentication). The landing page also has one-click demo personas.

Locally this uses SQLite (`app/backend/tasteos.db`). Delete the file to reset the database.

## Tests

```bash
cd app/backend  && pytest                       # 37 API + unit tests
cd app/backend  && ruff check .
cd app/backend  && python -m tasteos_api.openapi_export --check   # contract is up to date
cd app/frontend && npx tsc --noEmit && npm run build
cd app/frontend && npx playwright install chromium && npm run test:e2e   # starts its own servers on ports 8765/5174
cd app/frontend && node e2e/screenshots.mjs <outDir>   # desktop + mobile screenshots of every page (servers must be running)
```

CI suggestion for E (all of these must pass on every PR):
`pytest`, `ruff check`, `openapi_export --check`, `tsc --noEmit`, `npm run build`, `playwright test`
(in CI, set `PYTHON=python` for Playwright).

## Configuration (env vars on the API)

| var | default | |
|---|---|---|
| `DATABASE_URL` | sqlite file | `postgresql+psycopg://user:pw@host:5432/db` in Docker |
| `CATALOG_PATH` | bundled sample | point at A's processed `recipes.parquet/.csv` |
| `RECOMMENDER_BACKEND` | `mock` | `mlflow` or `python:models.serve:recommend` |
| `MLFLOW_MODEL_URI` | `models:/tasteos-recommender/Production` | |
| `MLFLOW_MODIFIER_MODEL_NAME` | `tasteos-modifier` | C model card/pyfunc registration name |
| `MODIFIER_BACKEND` | `mock` | `python:genai.service:modify` |
| `GEMINI_REQUEST_COST_CEILING_USD` | `0.02` | Maximum estimated cost for one C LLM call |
| `GEMINI_DAILY_BUDGET_USD` | `5.0` | Daily Gemini spend before C shuts off LLM calls |
| `SEED_DEMO` | `true` | creates vegan_vera, gf_gabe and omni_omar |
| `SECRET_KEY` | dev value (warns at startup) | signs login tokens. **Set a long random value when deployed** |
| `TOKEN_TTL_HOURS` | `168` | how long a login lasts |
| `ADMIN_TOKEN` | unset | if set, `/feedback/export` requires header `X-Admin-Token` |

## Integration checklist

- [ ] **A (Mon, data-v1):** set `CATALOG_PATH` to the processed recipes. Check that the diet and allergen vocab matches.
- [ ] **B (Tue 12pm):** set `RECOMMENDER_BACKEND`. Confirm `/health` shows `recommender.healthy: true`.
- [ ] **C (Tue 3pm):** set `MODIFIER_BACKEND=python:genai.service:modify` and `GEMINI_API_KEY`.
- [ ] **E (Tue 8pm):** deploy `api` + `web` images with a real `SECRET_KEY`; scrape `api:8000/metrics`. Smoke tests need a bearer token (see contracts).
- [ ] **Loop (Wed):** E's retrain job pulls `GET /feedback/export?since=...` (plus `X-Admin-Token` if set), or runs `python -m tasteos_api.export`.

See [`../contracts/README.md`](../contracts/README.md) for the exact interfaces.
