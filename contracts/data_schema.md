# TasteOS processed data schema (data-v2)

> **Branch rule:** do not merge into `main` until the last day. Push all code to `hafsa/data`.

Owner: A (Data & Pipeline). Generated from `data/tasteos_data/schema.py`, do not edit by hand.
Any change to this file needs a PR reviewed by B and C, and a new data tag (data-v2, ...).

## Files

| File | Contents |
|---|---|
| `data/processed/recipes.parquet` | One row per recipe (about 50k). |
| `data/processed/interactions.parquet` | One row per (user, recipe) review, only for recipes in recipes.parquet. |
| `data/processed/sample/recipes_sample.parquet` | 1,000 recipes for quick local work and unit tests. |
| `data/processed/sample/interactions_sample.parquet` | Interactions for those 1,000 recipes. |
| `data/processed/stats.json` | Row counts, rows dropped per rule, diet-flag rates. |
| `data/processed/catalogue_extra.parquet` | Content-only recipes from Indian Food and TheMealDB (no ratings), schema below. |
| `data/processed/splits/{train,val,test}.parquet` | Time-based split of interactions (interactions schema). App feedback is appended to train only. |
| `data/processed/feedback_interactions.parquet` | App ratings in the interactions schema below (user ids above 10,000,000,000). Training data = interactions + this file. |
| `data/processed/feedback_events.parquet` | Every valid app event (ratings and clicks). Format: `contracts/feedback_schema.md`. |

Load with `pd.read_parquet(path)`. List columns come back as numpy arrays; use `list(x)` if you need a Python list.

Diet flags come from `tasteos_data.tagger`. Import that module rather than re-implementing the rules,
so the recommender filters and the GenAI guardrail agree on what 'vegan' means.

## recipes

| Column | Type | Nullable | Range | Description |
|---|---|---|---|---|
| `recipe_id` | int | no |  | Food.com recipe id. Primary key, unique. |
| `name` | str | no |  | Recipe name, lower-case, whitespace collapsed. |
| `description` | str | yes |  | Author description. Empty string if missing. |
| `minutes` | int | no | 1 to  | Total time in minutes. |
| `submitted` | datetime | no |  | Date the recipe was posted. |
| `contributor_id` | int | no |  | Food.com user id of the author. |
| `tags` | list[str] | no |  | Food.com tags, e.g. ['vegan', '30-minutes-or-less']. |
| `ingredients` | list[str] | no |  | Ingredient names as in Food.com, lower-case. |
| `ingredients_norm` | list[str] | no |  | Canonical names from normalize.py (aliases merged, singular, de-duplicated). |
| `n_ingredients` | int | no | 1 to  | len(ingredients). |
| `steps` | list[str] | no |  | Cooking steps in order. |
| `n_steps` | int | no | 1 to  | len(steps). |
| `calories` | float | no | 0 to  | Calories per serving. |
| `total_fat_pdv` | float | no | 0 to  | Total fat, % daily value. |
| `sugar_pdv` | float | no | 0 to  | Sugar, % daily value. |
| `sodium_pdv` | float | no | 0 to  | Sodium, % daily value. |
| `protein_pdv` | float | no | 0 to  | Protein, % daily value. |
| `saturated_fat_pdv` | float | no | 0 to  | Saturated fat, % daily value. |
| `carbs_pdv` | float | no | 0 to  | Carbohydrates, % daily value. |
| `cuisine` | str | no |  | First cuisine tag found, else 'other'. |
| `course` | str | no |  | First course tag found, else 'other'. |
| `is_vegetarian` | bool | no |  | True if no ingredient breaks the vegetarian rule (tagger.py). |
| `is_pescatarian` | bool | no |  | True if no ingredient breaks the pescatarian rule (tagger.py). |
| `is_vegan` | bool | no |  | True if no ingredient breaks the vegan rule (tagger.py). |
| `is_halal` | bool | no |  | True if no ingredient breaks the halal rule (tagger.py). |
| `is_gluten_free` | bool | no |  | True if no ingredient breaks the gluten-free rule (tagger.py). |
| `is_dairy_free` | bool | no |  | True if no ingredient breaks the dairy-free rule (tagger.py). |
| `is_egg_free` | bool | no |  | True if no ingredient breaks the egg-free rule (tagger.py). |
| `is_nut_free` | bool | no |  | True if no ingredient breaks the nut-free rule (tagger.py). |
| `allergens` | list[str] | no |  | Allergens present: subset of gluten, dairy, egg, nuts, soy, sesame, fish, shellfish. |
| `n_ratings` | int | no | 0 to  | Number of 1-5 ratings in the interactions subset. |
| `avg_rating` | float | yes | 1 to 5 | Mean 1-5 rating. Null if no ratings. |

## interactions

| Column | Type | Nullable | Range | Description |
|---|---|---|---|---|
| `user_id` | int | no |  | Food.com user id. |
| `recipe_id` | int | no |  | Foreign key to recipes.recipe_id. |
| `date` | datetime | no |  | Date of the review. |
| `rating` | float | yes | 1 to 5 | 1-5 stars. Null when the user left a review with no stars (raw rating 0). |
| `review` | str | yes |  | Review text. Empty string if missing. |

## catalogue_extra

| Column | Type | Nullable | Range | Description |
|---|---|---|---|---|
| `recipe_id` | int | no |  | 900,000,000+ = Indian Food, 910,000,000+ = TheMealDB. Never collides with Food.com ids. |
| `source` | str | no |  | indian_food or themealdb. |
| `name` | str | no |  | Recipe name, lower-case (English translation for Indian Food). |
| `cuisine` | str | no |  | Cuisine slug from the source, e.g. north-indian, pakistani, italian. |
| `course` | str | no |  | Mapped to the Food.com course names, else 'other'. |
| `minutes` | float | yes | 0 to  | Total time. Null for TheMealDB (not provided). |
| `ingredients_raw` | list[str] | no |  | Ingredient strings with quantities, as in the source. |
| `ingredients` | list[str] | no |  | Canonical names from normalize.py. |
| `n_ingredients` | int | no | 2 to  | len(ingredients). |
| `instructions` | str | no |  | Method text. |
| `source_diet_label` | str | no |  | The source's own diet label, if any (used to cross-check the tagger). |
| `url` | str | no |  | Source URL, empty if none. |
| `is_vegetarian` | bool | no |  | True if no ingredient breaks the vegetarian rule (tagger.py). |
| `is_pescatarian` | bool | no |  | True if no ingredient breaks the pescatarian rule (tagger.py). |
| `is_vegan` | bool | no |  | True if no ingredient breaks the vegan rule (tagger.py). |
| `is_halal` | bool | no |  | True if no ingredient breaks the halal rule (tagger.py). |
| `is_gluten_free` | bool | no |  | True if no ingredient breaks the gluten-free rule (tagger.py). |
| `is_dairy_free` | bool | no |  | True if no ingredient breaks the dairy-free rule (tagger.py). |
| `is_egg_free` | bool | no |  | True if no ingredient breaks the egg-free rule (tagger.py). |
| `is_nut_free` | bool | no |  | True if no ingredient breaks the nut-free rule (tagger.py). |
| `allergens` | list[str] | no |  | Allergens present (same rules as recipes). |

