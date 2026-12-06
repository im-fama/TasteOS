# data/ (owner: A, Data & Pipeline)

Turns the raw Food.com dump into the versioned, schema-checked TasteOS dataset.

```
raw/RAW_*.csv ──ingest──> interim/*_subset.csv ──clean + validate──> processed/*.parquet  (tag: data-v1)
```

| Stage | What it does |
|---|---|
| `ingest` | Keeps the 50,000 most-reviewed recipes (deterministic: ties broken by id) and their interactions. |
| `clean` | Parses Food.com list strings, normalises text, splits nutrition into 7 columns, drops outliers (minutes > 2 days, calories > 5000, 1-ingredient recipes, broken rows), turns raw rating 0 into null (review without stars), keeps the latest review per (user, recipe), adds cuisine, course, 7 diet flags and rating summary, then validates against `schema.py`. Nothing is written if validation fails. |

Every dropped row is counted per rule in `processed/stats.json`.

Schema contract: [`contracts/data_schema.md`](../contracts/data_schema.md) (generated from `tasteos_data/schema.py`).

## For B, C, D: using the data

```python
import pandas as pd
recipes = pd.read_parquet("data/processed/recipes.parquet")
interactions = pd.read_parquet("data/processed/interactions.parquet")
# quick work / unit tests (committed to git, no download needed):
recipes = pd.read_parquet("data/processed/sample/recipes_sample.parquet")
```

Get the full files with `gh release download data-v1 -D data/processed` (or `dvc pull` once the S3 remote is set up).

Diet rules (C's guardrail, B's filters):

```python
from tasteos_data.tagger import tag_recipe, find_violations
find_violations(["tofu", "soy sauce", "parmesan cheese"], "vegan")  # [('parmesan cheese', 'dairy')]
```

Supported diets: vegetarian, pescatarian, vegan, gluten_free, dairy_free, egg_free, nut_free.

## Reproduce

```bash
cd data
pip install -r requirements.txt
# put RAW_recipes.csv and RAW_interactions.csv in data/raw/
dvc repro          # or: python -m tasteos_data.ingest && python -m tasteos_data.clean
pytest -q          # 36 tests: tagger rules, subset rule, cleaning, schema
```

Settings (subset size, outlier thresholds, sample size) live in `params.yaml`.

## Data source and licence

Food.com Recipes and User Interactions (Li, Majumder et al., "Generating Personalized Recipes from Historical User Preferences", EMNLP 2019), Kaggle `shuyangli94/food-com-recipes-and-user-interactions`. About 231k recipes and 1.1M reviews, 2000 to 2018. Check the licence shown on the Kaggle page and cite the paper in the report.

## Known limits (for the report)

- Diet flags are keyword rules, deliberately conservative: an unclear ingredient counts as unsafe. "Broth" or "stock" with no qualifier is treated as meat; oats count as gluten.
- Most-reviewed subset is biased towards popular recipes. This is intended (CF needs signal) but popularity baselines will look strong.
- Ratings are heavily skewed to 5 stars, as in the original data.
