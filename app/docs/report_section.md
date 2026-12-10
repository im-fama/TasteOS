# Report section: production application (D)

*For C to merge into the final report. Brief item 7 (production application); also covers
D's parts of items 5 (testing), 8 (monitoring signals) and 9 (feedback capture).*

## 7. Production application

TasteOS is a web application with a React (Vite, Tailwind) frontend and a FastAPI backend
backed by PostgreSQL. A user signs up (email and password, PBKDF2-hashed, signed bearer
tokens), sets their diet, allergies and favourite cuisines, and enters their pantry. The home
feed then shows recommendations with the reasons behind each one ("matches 4 of 7
ingredients in your pantry", "fits your vegan diet"). From any recipe the user can ask for a
modified version, e.g. vegan or without gluten, and sees a before-and-after diff, the
result of the safety check, and the tokens and cost of the rewrite. Users rate, save, skip and
mark recipes as cooked; every one of these actions is stored as a feedback event. Three demo
personas (vegan, coeliac, halal) let an evaluator try the app without signing up.

The app never depends on a model being available. B's recommender and C's modification
service plug in through two adapters selected by environment variables
(`RECOMMENDER_BACKEND`, `MODIFIER_BACKEND`); if loading or calling either fails, the app
falls back to a rules-based version, reports `degraded` on `/health`, and tells the user.
Independently of the model, the API re-applies a hard diet and allergen filter to every
recommendation, so a model error can never show a vegan user a meat dish; filtered items are
counted in a metric that should stay at zero. During integration this filter also caught
mislabelled recipes in the dataset (for example "elk roast" tagged vegan), which we reported
back to the data stage.

B's recommender is pulled from the MLflow registry when the API starts
(`models:/tasteos-recommender/Production`), so no model file is baked into the image and a
promotion or rollback in the registry only needs an API restart. B's model takes a user id,
one diet and k, so an adapter translates the app's request. The app user is sent under the
same id that A's feedback ingestion gives them; new users get the model's cold-start
(popularity) ranking, and once a retrain includes their ratings the model personalises for
them. The user's strictest diet is passed in A's vocabulary. The raw scores are scaled to 0-1
and blended 75/25 with how much of the recipe the user's pantry covers, because the model
itself does not see the pantry. The registered version (e.g. `tasteos-recommender:v3`) is shown
on `/health` and stored with every feed and feedback event. C's modification service
(`genai.service.modify`) is called in-process in the same way; without a Gemini key or over
its budget it returns the rules-only version, and the app shows that notice to the user.

The app reads A's versioned dataset (data-v1, 49k Food.com recipes; data-v2's halal flag and
allergen list too) directly, mapping its diet flags and cuisines onto the app's vocabulary. Feedback flows back the other way: an
export job (`GET /feedback/export`, or a CLI that drops a file into A's inbox) writes ratings
and clicks in A's feedback-v1 format, which A's ingestion validates row by row. This is the
input to the drift check and retraining loop. Every recommendation request is logged with its
request id and model version, so each rating can be attributed to the model that produced it.

**Testing.** 63 backend tests cover the API contract, authentication and ownership rules,
the safety filter, fallbacks, the mapping to B's model, the export format and metrics; repo-level smoke tests check the
deployable entry point. Six Playwright tests run the main user journeys end to end in a real
browser (sign-up to feed, safe feed with skip, save and rate, recipe modification with diff,
search and filters). The OpenAPI spec is generated from the code and CI fails if it is stale.
A Locust load test with 50 concurrent users ran 2,618 requests with no failures, a median
latency of 55 ms and a 95th percentile of 90 ms (details in `app/loadtest/README.md`).

**Monitoring.** The API exposes Prometheus metrics using the team contract: request count and
latency per endpoint, feedback events by type and the recommendation score distribution, plus
impressions, safety-filtered items and modification outcomes. Click-through and rating rate
are computed in Grafana from feedback and impressions. Logs are one JSON object per line and
every line carries the request id, also returned to the client in `X-Request-ID`.

**Deployment.** The API and web images build in CI and run in the same `docker compose` stack
as MLflow, Prometheus and Grafana on EC2. The web container serves the built React app with
nginx and proxies `/api` to the API.

*Limitations.* data-v1 has no ingredient quantities or photos, so recipe pages list ingredient
names, and photos are representative pictures matched by dish type (labelled as such: a photo of the dish type, a
sauce or spread photo, or a meat-free photo for the course, so every recipe has one). Recommendation and search scan the catalogue in memory, which
is fast enough at 49k recipes (about 85 ms per feed) but would need an index beyond that.
