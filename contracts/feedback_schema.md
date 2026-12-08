# TasteOS feedback format (feedback-v1)

> **Branch rule:** do not merge into `main` until the last day. Push all code to `hafsa/data`.

Owner: A (Data & Pipeline). Producer: D (feedback export job). Consumer: A's `tasteos_data.feedback` stage.
Generated from `data/tasteos_data/feedback.py`, do not edit by hand.

## Where files go

D's export job writes one CSV per export into `data/feedback/inbox/`, named
`feedback_<YYYYmmdd_HHMMSS>.csv`. UTF-8, comma-separated, header row, one row per event.
Old files stay in the inbox; duplicates are removed by `event_id`.

## Columns (in this order)

| Column | Type | Required | Description |
|---|---|---|---|
| `event_id` | str | yes | Unique id for the event (uuid4 is fine). Used to drop duplicates across exports. |
| `user_id` | str | yes | App user id or persona name, e.g. 'persona_vegan_1'. Mapped to an int id on ingest. |
| `recipe_id` | int | yes | Food.com recipe id. Must exist in processed/recipes.parquet. |
| `event_type` | str | yes | One of ['rating', 'click']. 'click' = user opened the recipe. |
| `rating` | int | no | 1-5 stars. Required when event_type = 'rating', empty for clicks. |
| `timestamp` | str | yes | ISO 8601 in UTC, e.g. 2026-12-09T14:03:22Z. |
| `diet` | str | no | User's selected diet at the time: one of ['none', 'vegetarian', 'pescatarian', 'vegan', 'halal', 'gluten_free', 'dairy_free', 'egg_free', 'nut_free']. Empty = 'none'. |
| `model_version` | str | no | MLflow model version that produced the recommendation, e.g. 'hybrid:3'. |

## Example

```csv
event_id,user_id,recipe_id,event_type,rating,timestamp,diet,model_version
3f2a...-01,persona_vegan_1,38,rating,5,2026-12-09T14:03:22Z,vegan,hybrid:3
3f2a...-02,persona_vegan_1,4065,click,,2026-12-09T14:04:10Z,vegan,hybrid:3
```

## What happens on ingest

- Bad rows are dropped and counted per rule in `reports/feedback_ingest.json`.
- If more than 5% of rows are bad, the stage fails and retraining stops.
- Ratings become rows in `processed/feedback_interactions.parquet` with the same schema as
  `processed/interactions.parquet`. App users get int ids above 10,000,000,000, so they never collide with Food.com users.
- The drift report compares these ratings with data-v1 once there are at least 500 of them.

