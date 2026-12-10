# App REST API contract (owner: D)

The full machine-readable spec is [`openapi.json`](openapi.json), generated from `app/backend/tasteos_api/schemas.py`. `python -m tasteos_api.openapi_export --check` fails CI if it is stale.

## Authentication (applies to every REST caller, including E's smoke tests)

* `POST /auth/signup {display_name, email, password}` returns 201 `{token, expires_in, user}`.
* `POST /auth/login {email, password}` returns the same shape, or 401.
* `POST /auth/demo {username}` is a passwordless login for the seeded personas (`vegan_vera`, `gf_gabe`, `omni_omar`).
* Send `Authorization: Bearer <token>` to `/recommend`, `/modify`, `/feedback`, `/auth/me` and `/users/{id}/*`.
  No token or a bad token returns 401; another user's data returns 403.
* Public, no token: `/health`, `/metrics`, `/meta`, `/recipes`, `/recipes/{id}`, `/ingredients`, `/auth/personas`.
* `GET /feedback/export` is open unless `ADMIN_TOKEN` is set on the API. If it is set, send `X-Admin-Token: <value>`.

Smoke-test example:
```bash
AUTH=$(curl -s -X POST localhost:8000/auth/demo -H 'content-type: application/json' -d '{"username":"vegan_vera"}')
TOKEN=$(echo "$AUTH" | jq -r .token); UID_=$(echo "$AUTH" | jq -r .user.id)
curl -s -X POST localhost:8000/recommend -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' -d "{\"user_id\":$UID_,\"k\":5}"
```

Sections marked **ASSUMPTION** are D's best guess. The owner should confirm them or open a PR to correct them.


## Feedback export (D → A, used by E's retrain loop)

Format owned by A: [`feedback_schema.md`](https://github.com/im-fama/TasteOS/blob/hafsa/data/contracts/feedback_schema.md)
(feedback-v1, on `hafsa/data` until it merges). The app writes exactly that format; a test checks
it, and A's own `clean_feedback()` keeps 100% of a real export.

* HTTP: `GET /feedback/export?since=2026-12-08T00:00:00` returns the CSV
  (file name `feedback_<YYYYmmdd_HHMMSS>.csv`).
* CLI (from `app/backend`): `python -m tasteos_api.export [--since ...]` writes the file into
  `data/feedback/inbox/`, where A's `tasteos_data.feedback` stage picks it up.

| column | example | notes |
|---|---|---|
| event_id | tasteos-42-1765360010123 | row id + creation time (ms): stable per event, so re-exports are de-duplicated, and unique across databases |
| user_id | app_3 | A maps it to an int id above every Food.com id |
| recipe_id | 100001 | |
| event_type | rating | `rating` or `click` only (A ingests nothing else; saves, skips etc. stay in the app) |
| rating | 5 | 1–5 for ratings, empty for clicks |
| timestamp | 2026-12-08T14:03:11Z | UTC |
| diet | vegan | user's main diet in A's names: vegan > vegetarian > pescatarian > halal > gluten_free > dairy_free, else none |
| model_version | mock-heuristic-v1 | model that served the recommendation, for per-model evaluation |


## Recipe catalogue (owner: A), what the app reads

`CATALOG_PATH` is a comma-separated list of candidates; the first file that exists is loaded
(`.parquet`, `.csv` or `.json`). Deployments use:

```
/srv/data/processed/recipes.parquet,/srv/data/processed/sample/recipes_sample.parquet
```

i.e. A's full data-v1 when `dvc pull` has run on the server, else A's committed 1,000-recipe
sample. If neither exists the app falls back to its bundled 46-recipe sample (with photos),
which is also what local dev and the tests use.

**data-v1 is read natively** ([`data_schema.md`](data_schema.md)):

| data-v1 column | how the app uses it |
|---|---|
| `recipe_id`, `name`, `description`, `minutes`, `steps`, `ingredients`, `avg_rating`, `n_ratings` | shown as-is; lower-case text is tidied for display (title-case names, capitalised steps) |
| `is_vegan`, `is_vegetarian`, `is_pescatarian`, `is_gluten_free`, `is_dairy_free` | diet tags. **Safety first:** a tag is kept only if A's flag AND the app's own tagger agree |
| `is_gluten_free` / `is_dairy_free` / `is_egg_free` / `is_nut_free` = False | adds the gluten / dairy / egg / tree-nut allergen |
| `cuisine` | mapped onto the app's 19 cuisines (`southern-united-states` → american, `tex-mex` → mexican, ...); `other` → none |
| `course` | shown on recipe covers and as an Explore filter |
| `tags` | fallback for cuisine |

Not in data-v1, so the app derives it: **halal** (no pork or alcohol, app tagger) and soy, sesame,
fish and shellfish allergens. data-v1 has no quantities, so recipe pages show ingredient names
only. Older formats (`diet_tags`/`allergens` lists, `ingredients_raw`, `image_url`) still work.

**Photos.** data-v1 has no images, so `tasteos_api/photos.py` matches the recipe name to a dish
type (cobbler, curry, salad, ...) and serves a free-licence photo of that kind of dish
(TheMealDB, TheCocktailDB, Wikimedia Commons). Such recipes have `image_representative: true` and
the recipe page labels the photo "Representative photo". Meat and fish photos are never used for
vegetarian or vegan recipes; sauces and unmatched names keep the illustrated cover. About 75% of
the sample gets a photo. A real `image_url` column, if A ever adds one, always wins.

## Recipe search

`GET /recipes?q=&cuisine=&course=&diet=vegan&diet=...&exclude_allergen=gluten&limit=&offset=` (public).
Sorted by a Bayesian-smoothed rating so a single 5-star review does not outrank 200 4.8-star ones.

## Metrics exposed by the API (`GET /metrics`, Prometheus text format)

Names and labels follow E's frozen contract in [`metrics.md`](metrics.md):

These metrics are served by D's API process on port `8000` at `/metrics`
(`http://localhost:8000/metrics` from the host, or `http://api:8000/metrics` inside
the Docker Compose network). Prometheus is a separate service and scrapes this endpoint
using the `tasteos-api` job; there is no separate API metrics exporter.
LLM token and cost counters reflect `modify()` usage. The default `MODIFIER_BACKEND=mock`
reports zero LLM usage; set `MODIFIER_BACKEND=python:genai.service:modify` and configure
`GEMINI_API_KEY` on the API service to report actual Gemini usage.

| metric | type | labels | notes |
|---|---|---|---|
| `tasteos_http_requests_total` | counter | service=`api`, endpoint, method, status | endpoint is the route template, e.g. `/recipes/{recipe_id}` |
| `tasteos_http_request_latency_seconds` | histogram | service, endpoint | |
| `tasteos_feedback_events_total` | counter | type | rating, cooked, skip, click, modify, save, unsave |
| `tasteos_model_score` | histogram | - | scores of recommended items (0-1) |
| `tasteos_llm_tokens_total`, `tasteos_llm_cost_usd_total`, `tasteos_llm_fallback_total` | counters | kind / - / reason | C's names. Emitted by the app from `modify()`'s `usage` **only if C's package has not registered them itself** (no double counting) |

Extra app metrics (additive, not in the contract):

| metric | type | labels |
|---|---|---|
| `tasteos_recommend_requests_total` | counter | model_version, fallback |
| `tasteos_recommend_impressions_total` | counter | - |
| `tasteos_recommend_safety_filtered_total` | counter | - (should stay ~0: the model returned unsafe food) |
| `tasteos_feedback_rating` | histogram | - |
| `tasteos_modify_requests_total` | counter | modifier_version, guardrail_passed, fallback_used |
| `tasteos_modify_latency_seconds` | histogram | - |

Business KPIs for Grafana:

```
CTR         = sum(rate(tasteos_feedback_events_total{type="click"}[5m]))  / sum(rate(tasteos_recommend_impressions_total[5m]))
rating rate = sum(rate(tasteos_feedback_events_total{type="rating"}[5m])) / sum(rate(tasteos_recommend_impressions_total[5m]))
error rate  = sum(rate(tasteos_http_requests_total{status=~"5.."}[5m]))  / sum(rate(tasteos_http_requests_total[5m]))
```

Logs are JSON lines on stdout, and every line carries `request_id`, which is also returned in the `X-Request-ID` header.
