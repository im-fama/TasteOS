# recommend() contract

Owner: B. Drafted by D so the app could be built against it; the owner confirms or corrects it by PR.

## `recommend()` (owner: B) **ASSUMPTION**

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


## Packaging

The API image is built from the repo root (`app/Dockerfile`), copies `models/` and installs
`models/requirements.txt` if it exists (put `mlflow` there if you use `RECOMMENDER_BACKEND=mlflow`).
Recipe ids you return must exist in data-v1, which is what the deployed app now serves.
