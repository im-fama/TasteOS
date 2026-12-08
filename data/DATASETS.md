# TasteOS datasets: what we use and why

> **Branch rule:** do not merge into `main` until the last day. Push all code to `hafsa/data`.

Owner: A. Starting point: the team's dataset shortlist (9 sources + TheMealDB). The final schedule then capped the
dataset at about 50k recipes and froze code on Thu Dec 10, so we used every source that adds something the others
don't and can be ingested reliably in that time. The rest are deferred, with the reason recorded.

## Used in data-v2

| # | Source | Role in TasteOS | Licence | Limitations |
|---|---|---|---|---|
| 1 | **Food.com Recipes and User Interactions** (Kaggle `shuyangli94/food-com-recipes-and-user-interactions`; Li, Majumder et al., EMNLP 2019) | The core: the only source with real user ratings, needed for collaborative filtering, evaluation (Precision@K, NDCG@K) and the feedback loop. 50k most-reviewed recipes kept. | **[FILL: licence shown on the Kaggle page]**; cite the paper | Western-heavy; ratings skewed to 5 stars; reviews end in 2018; the most-reviewed subset favours popular recipes |
| 4 | **Indian Food Recipes, Archana's Kitchen** (Kaggle `kanishk307/6000-indian-food-recipes-dataset`; also Mendeley Data `xsphgmmh7b`) | South Asian dishes for the Pakistan market; its own diet labels give an independent check of our tagger; its Hindi/Urdu ingredient names seed the alias dictionary (dhania → coriander) | CC BY 4.0 (credit the authors) | No ratings (content-only); some translations are automatic; ingredient lists are comma-joined strings. data-v2 file: `IndianFoodDatasetCSV.csv`, sha256 `273f8d45…46be`, matching the hash Mendeley publishes |
| — | **TheMealDB** (public JSON API, test key "1") | 25+ cuisines; demonstrates API ingestion, run weekly by the `data-ci` workflow | Free test key for development and education; check the site's terms before any commercial use | ~800 meals (790 on Dec 8, 2026); no cooking times or ratings |

All three go through the same normalisation (`normalize.py`), diet and allergen rules (`tagger.py`) and validation.
Food.com recipes are in `processed/recipes.parquet`; the other two in `processed/catalogue_extra.parquet`.

## Deferred, with the reason

| # | Source | Why not now | When it would be worth adding |
|---|---|---|---|
| 2 | RecipeNLG (sampled) | 2.2M recipes behind a download form; even a 100–200k sample is 2–4× the 50k cap; non-commercial licence | If content-based recall needs a larger catalogue |
| 3 | Food.com Recipe Pairs (Hugging Face) | Serves recipe modification, which is C's slice; C's rules + LLM approach does not need training pairs | If C wants an evaluation set of real diet adaptations |
| 5 | USDA FoodData Central | Matching free-text ingredients to FDC foods (with quantities) is a project in itself; Food.com nutrition is already cleaned of impossible values | For nutrition-aware ranking after the demo |
| 6 | Pakistan Food Composition Table (2001) | PDF from 2001; needs manual extraction | Local nutrient values, together with USDA |
| 7 | IFCT 2017 | PDF; needs manual extraction | South Asian nutrient values |
| 8 | FoodOn | An ontology, not data to explore; our alias dictionary covers the synonyms we see | If ingredient matching across many more sources is needed |
| 9 | FlavorDB2 | Supports flavour-based substitution (C's slice); bulk-download terms unclear | For C's substitution feature |

## Versions

| Tag | Contents |
|---|---|
| `data-v1` | Food.com 50k subset, cleaned, 7 diet flags |
| `data-v2` | + halal flag, allergens, normalised ingredients, Indian Food + TheMealDB catalogue, time-based splits, feedback ingestion |
