# Role D: Production Application

**Fatima** | Role D - Application Engineer | TasteOS | 10 Dec 2026

The full write-up for the report is in [`app/docs/report_section.md`](app/docs/report_section.md) (brief item 7, plus D's parts of items 5, 8 and 9). The 3-minute demo run-through is in [`app/docs/demo_script.md`](app/docs/demo_script.md).

## At a glance

I built the TasteOS web app (the product users actually see) and wired every other role's work into it: A's data, B's model, C's modifier, E's monitoring and deployment, and the feedback that flows back into A's pipeline.

| Area | What was delivered |
|---|---|
| Frontend | React 19 + Vite + Tailwind app: landing page, sign-up, onboarding (diet, allergies, cuisines, pantry), personalised feed, search and filters, recipe page, profile, saved recipes |
| Backend | FastAPI + PostgreSQL API (20 endpoints): auth, profiles, pantry, recipes, `/recommend`, `/modify`, `/feedback`, `/health`, `/metrics` |
| Accounts | Email and password sign-up (PBKDF2-hashed, signed bearer tokens), ownership checks, 3 demo personas (vegan Vera, coeliac Gabe, halal Omar) |
| Recommendations with reasons | Each pick explains itself ("matches 4 of 7 pantry ingredients", "fits your vegan diet", "you like Indian food") |
| Safety filter | The API re-checks every recommendation against the user's diet and allergens, whatever the model returns; filtered items are counted in a metric that should stay at 0 |
| B integration | MLflow adapter: loads `models:/tasteos-recommender/Production`, maps the app's request to B's `predict(user_id, diet, k)` and back, blends in the pantry, shows the model version on `/health` |
| C integration | `/modify` calls C's `genai.service.modify`; shows the before/after diff, the guardrail result, tokens and cost; falls back to rules-only with a notice |
| Fallbacks | If the model or the LLM fails, the app keeps working on rules and reports `degraded` on `/health` |
| Feedback loop | Every rating, save, skip, cook and click is stored; exported in A's feedback-v1 format to `data/feedback/inbox/`. A real export (76 events) passed A's ingest with 0 bad rows |
| Monitoring | Prometheus metrics on the team contract (requests, latency, feedback events, score distribution, impressions, safety-filtered, modify outcomes); JSON logs with a request id |
| Testing | 63 backend tests, 6 Playwright browser journeys, OpenAPI spec checked in CI, Locust load test (2,618 requests, 0 failures, p95 90 ms at 50 users) |
| Deployment | API and web Docker images (nginx serves the React build and proxies `/api`), running in E's Compose stack on EC2 |

**Where D sits in the MLOps Level 2 diagram:** stage 5 (model serving: the app loads the Production model from the registry) and the start of stage 6 (the app produces the live metrics and the feedback that triggers retraining).

## 1. The app (what to show in the demo)

A new user signs up, picks their diet, allergies and favourite cuisines, and types in what is in their pantry. The home page then shows "Recommended for you": a top pick plus a feed, each with the reasons it was chosen. From any recipe they can ask for a modified version (e.g. vegan or gluten-free) and see exactly what changed. Users rate, save, skip and mark recipes as cooked.

Three demo accounts let anyone try it without signing up: **Vera** (vegan, tree-nut allergy), **Gabe** (coeliac / gluten-free) and **Omar** (halal).

**Talking point:** "It's a real product, not a notebook. Every click here becomes training data."

## 2. How the app connects to everyone else

- **A (data):** the app reads A's versioned dataset directly (49k Food.com recipes from data-v1, plus data-v2's halal flag and allergen list) and maps A's diet flags and cuisines onto the app's vocabulary.
- **B (model):** B's model is pulled from the MLflow registry when the API starts, so nothing is baked into the image. Promoting or rolling back in MLflow only needs an API restart. The adapter:
  - sends the app user under the same id A's feedback ingest gives them (`app_<id>`), so a retrain personalises for them;
  - sends the user's strictest diet in A's vocabulary;
  - asks for more results if some ids aren't in the app's catalogue;
  - scales the scores to 0-1 and blends them 75/25 with pantry coverage, because B's model doesn't see the pantry.
- **C (GenAI):** `/modify` calls C's service in the same process. Without a Gemini key, or over budget, it returns the rules-only version and the app tells the user.
- **E (platform):** the images build in CI and deploy to EC2; `/metrics` feeds E's Grafana dashboard; E's retrain job reads the feedback export.

Settings on the server (`.env`):

```
RECOMMENDER_BACKEND=mlflow
MLFLOW_MODEL_URI=models:/tasteos-recommender/Production
```

## 3. Safety: the model can't show a vegan a meat dish

The model's output is never trusted on its own. The API re-applies a hard diet and allergen filter to every recommendation. During integration this filter caught mislabelled recipes in the data (e.g. "elk roast" tagged vegan), which we reported back to A.

**Talking point:** "Safety doesn't depend on the model being right."

## 4. Never down because a model is down

The recommender and modifier plug in through adapters picked by environment variables. If loading or calling either one fails, the app falls back to a rules-based version, `/health` says `degraded`, and the user sees a notice instead of an error page.

## 5. Feedback loop

Every action is a feedback event, logged with the request id and model version, so each rating can be traced to the model that produced it. The export (`GET /feedback/export` or `python -m tasteos_api.export`) writes A's feedback-v1 CSV into `data/feedback/inbox/`. A's ingest validates it row by row and fails the stage if more than 5% of rows are bad. Our real export (76 events from 5 users: 45 clicks, 31 ratings) passed with 0 bad rows. This is the input to A's drift check and E's retraining loop.

## 6. Testing and performance

| Test | Result |
|---|---|
| Backend unit + API tests (pytest) | 63 passing: API contract, auth and ownership, safety filter, fallbacks, mapping to B's model, export format, metrics |
| Browser journeys (Playwright) | 6 passing: sign-up to feed, safe feed with skip, save and rate, modify with diff, search and filters |
| API contract | OpenAPI spec generated from code; CI fails if it is stale |
| Load test (Locust, 50 users, 90 s) | 2,618 requests, 0 failures, median 55 ms, p95 90 ms, about 29 req/s |
| End-to-end with a real registered model | `/health` showed `tasteos-recommender:v1` and gave vegan recommendations |

## 7. Monitoring

`/metrics` uses the team's `tasteos_*` names: request count and latency per endpoint, feedback events by type, recommendation score distribution, impressions, safety-filtered items and modify outcomes. Click-through and rating rate are computed in Grafana from feedback and impressions. Logs are one JSON object per line, each with the request id (also returned to the browser as `X-Request-ID`).

## 8. Likely questions

- **Why blend in the pantry yourself?** B's model only takes user, diet and k. The pantry is the app's feature, so the app adds it (25% weight).
- **What happens to a brand-new user?** B's model gives them the popularity ranking (cold start). Once a retrain includes their ratings, it personalises.
- **How do you know which model made a recommendation?** The model version is stored with every feed and every feedback event, and shown on `/health`.
- **What if the LLM makes a recipe unsafe?** C's guardrail checks it; the app shows the result and falls back to rules if it fails.

## 9. Limitations

- data-v1 has no ingredient quantities or photos, so recipe pages list ingredient names, and photos are representative pictures matched by dish type (every recipe gets one: a dish-type photo, a sauce/spread photo, or a meat-free photo for its course).
- Recommendation and search scan the catalogue in memory: fast enough at 49k recipes (about 85 ms per feed) but it would need an index at a bigger scale.
- The load test ran on a laptop with the mock recommender and 1,000 sample recipes, not on EC2 with the real model.
