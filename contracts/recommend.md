# recommend() contract

Owner: B. Drafted by D so the app could be built against it; the owner confirms or corrects it by PR.

## `recommend()` (owner: B)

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
  * `mlflow` with `MLFLOW_MODEL_URI=models:/tasteos-recommender/Production` (plus `MLFLOW_TRACKING_URI`).
    This is what B's registered model uses; see "B's MLflow model" below.
  * `python:models.serve:recommend` for any importable function with the signature above.
* If loading or calling fails, the app falls back to the mock. `/health` shows `degraded` and the
  `model_version` ends in `+fallback`.


## B's MLflow model (confirmed with B, Dec 10)

B's pyfunc does not take the dict above. It takes
`predict(pd.DataFrame(columns=["user_id", "diet", "k"]))` and returns one list of
`{"recipe_id": int, "score": float}` per input row, best first. The app's adapter
(`app/backend/tasteos_api/adapters/recommender.py`, `MlflowRecommender`) maps between the two:

| App side | Sent to / read from B's model |
|---|---|
| `user_profile["user_id"]` (app user 7) | `user_id = 10_000_000_000 + crc32("app_7")`, the same id A's feedback ingest gives that user, so a retrain on app feedback personalises for them. Until then the model does not know the id and serves its popularity ranking. |
| `user_profile["diets"]` | `diet`: the most restrictive one in A's vocabulary (vegan > vegetarian > pescatarian > halal > gluten_free > dairy_free), or `None` |
| `k` | `k`, asked again ×10 (up to 20,000) while too few returned ids exist in the app's catalogue, e.g. when the API only has A's 1,000-recipe sample |
| returned `score` (raw, unbounded) | min-max scaled to [0, 1] over the returned list, then blended 75/25 with the pantry overlap (B's model does not see the pantry) |

Allergies and any second diet are still enforced by the app's safety filter.
`model_version` (shown in `/health`, logged with every feed and exported with feedback) is
`tasteos-recommender:v<registry version>`.

## Packaging

The API image is built from the repo root (`app/Dockerfile`). It installs `mlflow-skinny`, copies
`models/` and A's `data/tasteos_data/` (B's model imports `tasteos_data.tagger` when it is
unpickled) and installs `models/requirements.txt`.
Recipe ids you return must exist in data-v1, which is what the deployed app now serves.
