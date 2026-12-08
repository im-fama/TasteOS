# TasteOS Backend Context

## Architecture

FastAPI application for personalized recipe discovery, dietary/allergen-safe recommendations, recipe modification, feedback capture, and retraining exports. It uses SQLAlchemy for users/profiles/pantry/feedback data, Pydantic for API contracts, Prometheus for metrics, and pluggable recommender/modifier adapters. A mock implementation is available for every external seam, with fallbacks on startup/runtime failures.

## `app/backend/` project files

- `pyproject.toml` — Python 3.11 package metadata, pytest discovery/settings, and Ruff lint configuration.
- `requirements.txt` — Runtime dependencies: FastAPI, Uvicorn, SQLAlchemy, PostgreSQL/SQLite driver support, Pydantic, and Prometheus.
- `requirements-dev.txt` — Adds the runtime requirements plus pytest, HTTPX, and Ruff for tests and linting.
- `tasteos.db` — Local SQLite database file used by default; runtime-created application data is stored here.
- `.dockerignore` — Excludes the virtualenv, caches, SQLite DB, bytecode, and tests from Docker build contexts.

## `app/backend/tasteos_api/`

- `__init__.py` — Package marker and the backend API version (`0.1.0`).
- `main.py` — Builds the FastAPI app, initializes database/catalog/adapters at startup, adds CORS and request-ID middleware, logs structured JSON, and exposes global exception/latency/error handling.
- `routes.py` — Defines all REST endpoints for health, metadata, metrics, auth/users, profiles, pantry, saved recipes, catalogue search, recommendations, modifications, feedback, export, and stats.
- `db.py` — Defines SQLAlchemy ORM models and engine/session helpers for `User`, `Profile`, `PantryItem`, `FeedbackEvent`, and `RecommendationLog`; supports SQLite and PostgreSQL.
- `schemas.py` — Pydantic request/response models that define the REST and OpenAPI contract, including validation and normalization for auth, profiles, recipes, recommendations, modifications, and feedback.
- `services.py` — Shared business logic for profile creation, username generation, saved-item replay, pantry updates, feedback/profile aggregation, hard diet/allergy filtering, pantry matching, and recommendation explanations.
- `security.py` — PBKDF2-HMAC-SHA256 password hashing and HMAC-signed, expiring Bearer session tokens implemented with the standard library.
- `config.py` — Loads runtime settings from environment variables: database/catalog paths, model backends, demo seeding, CORS, secret/token TTL, admin token, and external feedback user-ID offset.
- `catalog.py` — Loads and normalizes recipe catalogues from JSON, CSV, or Parquet; provides recipe lookup, search/filter/pagination, ingredient vocabulary, and ingredient autocomplete.
- `vocab.py` — Controlled diets, allergens, cuisines, event types, and staple ingredients shared by schemas and mock behavior.
- `metrics.py` — Defines Prometheus counters/histograms for HTTP traffic, recommendation impressions/safety filters/scores, feedback/ratings, and modification cost/tokens/latency.
- `export.py` — Converts feedback database rows to a retraining-oriented CSV and provides the CLI/CSV writer for exports.
- `seed.py` — Idempotently seeds three demo personas, their profiles/pantries, and limited feedback history.
- `openapi_export.py` — Generates `contracts/openapi.json` or checks that the committed contract matches the live FastAPI schema.

## `app/backend/tasteos_api/adapters/`

- `__init__.py` — Describes the adapter package as the integration seam for the recommender and modifier teams.
- `recommender.py` — Implements the recommender protocol, deterministic mock scoring, MLflow loading, arbitrary Python-callable loading, and startup fallback behavior.
- `modifier.py` — Implements the modifier protocol, rules-based mock substitutions/diff/guardrails, arbitrary Python-callable loading, and startup fallback behavior.
- `kb.py` — Mock-only ingredient knowledge base for ingredient categorization, diet/allergen tagging, forbidden-category resolution, and safe substitution selection.

## `app/backend/tasteos_api/data/`

- `sample_recipes.json` — Bundled demo catalogue of normalized recipe objects with IDs, ingredients, steps, cuisine, rating, diet, and allergen data.

## `app/backend/tests/`

- `conftest.py` — Pytest fixtures that create an isolated SQLite app/client and signed-in demo/new-user sessions.
- `test_api.py` — End-to-end FastAPI contract tests covering auth, ownership, profiles, pantry, saved recipes, search, recommendations, safety, fallbacks, modifications, feedback, export, metrics, and admin protection.
- `test_units.py` — Unit tests for ingredient tagging/substitutions, catalogue loading, mock modification, password hashing, and signed-token behavior.

## Current API surface

System endpoints: `GET /health`, `GET /metrics`, and `GET /meta`.  
Auth/user endpoints: signup/login/demo/persona lookup plus authenticated `/auth/me`, owned `/users/{id}` profile/pantry/saved/feedback operations.  
Recipe endpoints: paginated/filterable `GET /recipes`, `GET /recipes/{id}`, and `GET /ingredients`.  
ML/feedback endpoints: authenticated `POST /recommend`, authenticated `POST /modify`, authenticated `POST /feedback`, `GET /feedback/export`, `GET /feedback/stats`, and `/users/{id}/feedback`.