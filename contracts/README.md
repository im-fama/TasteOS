# TasteOS interface contracts

Frozen interfaces between the five slices. **To change one, open a PR that changes
the contract and its stub together; the consuming role reviews it.**

| Contract | Owner | Consumers | Where |
|---|---|---|---|
| REST API (OpenAPI) | D | E, all | [`openapi.json`](openapi.json), generated from `app/backend/tasteos_api/schemas.py` |
| `recommend()` | B | D, E | Section 1 below. App-side stub: `app/backend/tasteos_api/adapters/recommender.py` |
| `modify()` | C | D, E | Section 2 below. App-side stub: `app/backend/tasteos_api/adapters/modifier.py` |
| Feedback export format | D → A | A, E | Section 3 below |
| Processed recipe schema | A | B, C, D | Section 4 below (what the app reads today) |
| `/metrics` names | E | B, C, D | Section 5 below (what the app exposes today) |

### Authentication (applies to every REST caller, including E's smoke tests)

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

---

## 1. `recommend()` (owner: B) **ASSUMPTION**

```python
def recommend(user_profile: dict, pantry: list[str], k: int) -> list[dict]:
    ...
# user_profile
{
  "user_id": 3,
  "diets": ["vegan"],                 # vocab: vegan vegetarian pescatarian gluten-free dairy-free halal
  "allergies": ["tree-nut"],          # vocab: gluten dairy egg peanut tree-nut soy fish shellfish sesame
  "cuisines": ["indian", "thai"],
  "liked_ingredients": ["chickpeas"],
  "disliked_ingredients": ["mushrooms"],
  "ratings": {"100001": 5},           # recipe_id (str) -> latest 1..5 rating by this user
  "cooked": [100037],
  "skipped": [100019]
}
# pantry: normalised ingredient names, e.g. ["chickpeas", "rice", "spinach"]
# returns, best first:
[{"recipe_id": 100001, "score": 0.83, "reasons": ["Similar to recipes you rated 5★"]}, ...]
```

* `score` is in [0, 1]. `reasons` is optional; the app adds pantry, diet and cuisine reasons itself.
* The app asks for about 3×k items, then **re-applies a hard diet/allergy filter** and drops skipped
  recipes. A model bug can never show unsafe food, but the filtered count is exported as
  `tasteos_recommend_safety_filtered_total`, so B should keep it near 0.
* **How to plug in:** set `RECOMMENDER_BACKEND` on the API container to one of these:
  * `python:models.serve:recommend` for any importable function with the signature above, or
  * `mlflow` with `MLFLOW_MODEL_URI=models:/tasteos-recommender/Production` (plus `MLFLOW_TRACKING_URI`).
    The app calls `pyfunc.predict(pd.DataFrame([{"user_profile": json, "pantry": json, "k": k}]))`
    and expects rows with `recipe_id` and `score`. If your pyfunc takes a different input, tell D.
* If loading or calling fails, the app falls back to the mock. `/health` shows `degraded` and the
  `model_version` ends in `+fallback`.

## 2. `modify()` (owner: C) **ASSUMPTION**

```python
def modify(recipe_id: int, constraints: dict, recipe: dict) -> dict:
    ...
# constraints
{"diets": ["vegan"], "allergies": ["gluten"], "exclude_ingredients": [],
 "missing_ingredients": ["parmesan"], "notes": "less spicy"}
# recipe: full catalogue record (see section 4), so genai/ needs no data access of its own
# returns
{
  "modified":  {"name", "ingredients", "ingredients_raw", "steps", "diet_tags", "allergens"},
  "diff":      [{"action": "replace|remove|add|step_change", "original": "butter",
                 "replacement": "olive oil", "reason": "contains dairy"}],
  "guardrail": {"passed": true, "violations": [], "checked_by": "tagger-v1"},
  "usage":     {"model": "gemini-…", "prompt_tokens": 812, "completion_tokens": 640,
                "cost_usd": 0.0004, "latency_ms": 2300},
  "fallback_used": false,
  "notice": null,              # user-facing message, e.g. "AI unavailable, rules-only version"
  "version": "prompt-v3"       # logged with every request + feedback event
}
```

* The **Gemini API key, prompts, retries, guardrail and cost calculation are all inside C's
  package**. The app only forwards the call and displays the result. The key is passed to the API
  container as `GEMINI_API_KEY` so C's package can read it.
* **How to plug in:** set `MODIFIER_BACKEND=python:genai.service:modify`.
* If C's function raises, the app serves the rules-only mock and says so to the user.
* The app exports `tasteos_modify_tokens_total{kind}`, `tasteos_modify_cost_usd_total`,
  `tasteos_modify_latency_seconds` and `tasteos_modify_requests_total{guardrail_passed,fallback_used}`
  from whatever C returns in `usage` and `guardrail`.

## 3. Feedback export (D → A, used by E's retrain loop) **ASSUMPTION**

* HTTP: `GET /feedback/export?since=2026-12-08T00:00:00` returns CSV.
* CLI: `python -m tasteos_api.export --out data/feedback/feedback_export.csv [--since ...]`

| column | example | notes |
|---|---|---|
| user_id | 3000000003 | app user id + 3,000,000,000, so it never collides with Food.com ids |
| recipe_id | 100001 | |
| date | 2026-12-08 | same format as Food.com `RAW_interactions.csv` |
| rating | 5 | 1–5 for `rating` events, empty for implicit ones |
| review | | |
| event_type | rating | rating, cooked, skip, click, modify, save, unsave |
| timestamp | 2026-12-08T14:03:11+00:00 | UTC |
| request_id | 9f2c… | the `/recommend` call that showed the recipe |
| model_version | mock-heuristic-v1 | model that served it, for per-model evaluation |
| source | tasteos_app | |

The first five columns are exactly Food.com's interaction schema, so A can append the
`rating` rows to the interactions table and treat the rest as implicit signals.

## 4. Recipe catalogue (owner: A), what the app reads

`CATALOG_PATH` points at `.json`, `.csv` or `.parquet`. Columns used:
`recipe_id` (or `id`), `name`, `description`, `minutes`, `cuisine`, `ingredients` (normalised names),
`ingredients_raw` (with quantities), `steps`, `diet_tags`, `allergens`, `avg_rating`, `n_ratings`,
and optional `image_url` (the UI shows a designed placeholder when it is missing).
List columns may be JSON or Python-repr strings (Food.com style). If `diet_tags`/`allergens` are
missing, the app derives them with its own mock tagger. A's tags take precedence when present.
**Diet and allergen ids must match the vocab above.**

The bundled sample (`app/backend/tasteos_api/data/sample_recipes.json`, 46 recipes) has this shape.

## 5. Metrics exposed by the API (`GET /metrics`, Prometheus text format)

Until E publishes the final names, the app uses the team fallback convention:

| metric | type | labels |
|---|---|---|
| `tasteos_api_requests_total` | counter | method, route, status |
| `tasteos_api_latency_seconds` | histogram | method, route |
| `tasteos_api_errors_total` | counter | route |
| `tasteos_recommend_requests_total` | counter | model_version, fallback |
| `tasteos_recommend_score` | histogram | |
| `tasteos_recommend_impressions_total` | counter | |
| `tasteos_recommend_safety_filtered_total` | counter | |
| `tasteos_feedback_events_total` | counter | event_type |
| `tasteos_feedback_rating` | histogram | |
| `tasteos_modify_requests_total` | counter | modifier_version, guardrail_passed, fallback_used |
| `tasteos_modify_tokens_total` | counter | kind (prompt, completion) |
| `tasteos_modify_cost_usd_total` | counter | |
| `tasteos_modify_latency_seconds` | histogram | |

Example PromQL for the business KPIs:

```
CTR         = rate(tasteos_feedback_events_total{event_type="click"}[5m]) / rate(tasteos_recommend_impressions_total[5m])
rating rate = rate(tasteos_feedback_events_total{event_type="rating"}[5m]) / rate(tasteos_recommend_impressions_total[5m])
error rate  = sum(rate(tasteos_api_requests_total{status=~"5.."}[5m])) / sum(rate(tasteos_api_requests_total[5m]))
```

Logs are JSON lines on stdout, and every line carries `request_id`, which is also returned in the `X-Request-ID` header.
