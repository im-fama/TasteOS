# data/ (owner: A, Data & Pipeline)

> **Branch rule:** do not merge into `main` until the last day. Push all code to `hafsa/data`.

Turns three recipe sources into one versioned, validated, explored dataset (data-v2), and turns app feedback into new training data plus a drift signal.

```
raw/RAW_*.csv ─validate_raw─> ingest ─> clean ─> validate_processed ─> ingest_feedback ─> split ─> drift_report
                 (gate)                             (gate + Pandera)   (gate, D's exports)            (signal)
raw/external/ (Indian Food, TheMealDB) ─> ingest_external (gate)
clean + ingest_external + split ─> eda
```
`dvc dag` draws this graph. A failing gate exits 1, which stops `dvc repro` and fails CI.

## Sources

| Source | What it adds | Rows | Licence |
|---|---|---|---|
| Food.com Recipes and User Interactions (Kaggle) | Recipes **and** 1.1M user ratings: the only source for collaborative filtering and evaluation | 50k recipes kept | see Kaggle page; cite Li et al., EMNLP 2019 |
| Indian Food / Archana's Kitchen (Kaggle, also Mendeley Data) | South Asian coverage for the Pakistan market; its own diet labels let us cross-check the tagger | ~6,800 | CC BY 4.0 |
| TheMealDB (public JSON API) | 25+ cuisines; shows API ingestion (weekly scheduled run in CI) | ~300 | free test key for development and education |

Why the other shortlisted sources are deferred: see `DATASETS.md`.

Get everything reproducibly: `dvc pull` (teammates), or `python -m tasteos_data.fetch all` (first time, needs a Kaggle API token), then `dvc add` + `dvc push`.

## Stages

| Stage | What it does |
|---|---|
| `validate_raw` | 15 named checks on the Kaggle files: columns present, row counts, unique ids, list and date fields parse (≥ 99%), ratings in 0–5, null rates, no orphan reviews. Report: `reports/validation_raw.json`. |
| `ingest` | Keeps the 50,000 most-reviewed recipes (deterministic: ties broken by id) and their interactions. |
| `clean` | Parses Food.com list strings, normalises text and ingredient names (`normalize.py`), splits nutrition into 7 columns, drops outliers (minutes > 2 days, calories > 5000, 1-ingredient recipes, broken rows), turns raw rating 0 into null (review without stars), keeps the latest review per (user, recipe), adds cuisine, course, 8 diet flags (incl. halal), allergens and rating summary, then validates against `schema.py`. |
| `validate_processed` | Our checks plus a Pandera schema (`pandera_schemas.py`): contract, row-count range, no orphan interactions, plausible mean rating and diet-flag rates, no future dates. Report: `reports/validation_processed.json`. |
| `ingest_external` | Indian Food + TheMealDB → `processed/catalogue_extra.parquet`. Ingredient strings like "2 cups chopped onion" → `onion`; Urdu/Hindi names → English (dhania → coriander). Writes `reports/tagger_crosscheck.json` (our vegetarian flag vs the Indian dataset's own labels). |
| `ingest_feedback` | Reads D's CSV exports from `feedback/inbox/`, checks each row against `contracts/feedback_schema.md`, writes app ratings in the interactions schema. Fails if more than 5% of rows are bad. |
| `split` | Time-based train / val / test (80 / 10 / 10 by review date) for B; app feedback goes to train only. Cold-start counts in `reports/split_stats.json`. |
| `drift_report` | PSI per feature, reference vs current (app feedback vs data-v2 once there are ≥ 500 app ratings). Writes `drift_report.json`, `.md`, `drift.prom` (Prometheus) and `drift_evidently.html` (Evidently charts). Never fails the pipeline. |
| `eda` | 12 charts + `EDA.md` + `eda_summary.json` in `reports/eda/`: sparsity, cold start, cuisine/diet/allergen coverage per source, ingredient vocabulary, cooking time, activity over time, cleaning funnel. Notebook view: `notebooks/eda.ipynb`. |

Every dropped row is counted per rule in `processed/stats.json` and the reports. All thresholds live in `params.yaml`.

## For B: splits and training data

`processed/splits/{train,val,test}.parquet` (interactions schema). The test set is fixed for data-v2, so promote/reject compares models on the same reviews. App feedback is already in `train`. Content-only recipes (no ratings) are in `processed/catalogue_extra.parquet` for cold-start recommendations. Use `ingredients_norm` (Food.com) / `ingredients` (catalogue_extra) for content features: they share one vocabulary.

## Diet tagger accuracy

- Automatic cross-check: `reports/tagger_crosscheck.json` compares `is_vegetarian` with the Indian Food dataset's own diet labels.
- Hand spot-check of 100 recipes: `python scripts/spotcheck.py make`, fill the `human_*` columns (1 or 0), then `python scripts/spotcheck.py score` → `reports/spotcheck/tagger_spotcheck_results.md`.

## For E: the feedback loop in four commands

```bash
python -m tasteos_data.simulate --mode shifted --diet vegan   # demo only: a new all-vegan cohort lands in feedback/inbox/
dvc repro                                                     # ingest_feedback + drift_report (+ anything upstream that changed)
python -m tasteos_data.check_drift --from-report              # exit 0 = no drift, 10 = drift -> retrain
python -m tasteos_data.check_drift --force                    # always exit 10, to test the retrain/reject path
```

From Python (`retrain.py`): `from tasteos_data.check_drift import check_drift; r = check_drift(from_report=True); r.drifted, r.reason`.

`--mode baseline` writes users who behave like data-v1 instead; the check then reports no drift. Delete the simulated files from `feedback/inbox/` after a demo run.

Monitoring: `reports/drift.prom` holds `data_drift_detected`, `data_drift_status`, `data_drift_max_psi`, `data_drift_feature_psi{feature=...}`, `data_drift_current_rows` and `data_drift_last_run_timestamp_seconds`. Alert rules for Prometheus: `monitoring/drift_alerts.yml` (DataDriftDetected, DataDriftModerate, DriftReportStale). To rename metrics to match E's contract, change `METRIC_PREFIX` in `drift.py` and the rule file.

## Demo: the gate catching a bad file

```bash
python scripts/make_bad_file.py --dst /tmp/bad_raw          # 5% ratings = 9, 3% broken ingredient lists, 2% bad dates
python -m tasteos_data.validate raw --raw-dir /tmp/bad_raw --report-dir /tmp/bad_report
# -> 3 of 15 checks FAILED, exit code 1
```

## Drift: how PSI works (with a worked example)

PSI (Population Stability Index) measures how much a feature's distribution moved.

- Split the feature into bins. Numeric features get 10 bins cut at the reference data's deciles (each bin holds 10% of the reference rows). Categorical features use one bin per category.
- `e_i` = share of **reference** rows in bin `i` (what we expected)
- `a_i` = share of **current** rows in bin `i` (what we actually see)
- `ln` = natural logarithm
- PSI = sum over all bins of `(a_i − e_i) × ln(a_i / e_i)`

Worked example, feature `is_vegan` (2 bins: False / True):

| Bin | Reference share e | Current share a | a − e | ln(a / e) | (a − e) × ln(a / e) |
|---|---|---|---|---|---|
| False | 0.50 | 0.25 | −0.25 | ln(0.5) = −0.693 | 0.173 |
| True | 0.50 | 0.75 | +0.25 | ln(1.5) = 0.405 | 0.101 |
| | | | | **PSI** | **0.275** |

Every term is positive whichever way the share moves, so shifts never cancel out. 0.275 is above 0.25, so this counts as a **major** shift: drift detected.

| PSI | Status |
|---|---|
| below 0.10 | stable |
| 0.10 to 0.25 | moderate (warn) |
| above 0.25 | major (drift detected) |

Until the app has 500 ratings, the report compares Food.com reviews before 2016 with reviews from 2016 on. After that it compares app feedback with all of data-v2 automatically. `python -m tasteos_data.drift --current <file>` compares any interactions file.

Schema contract: [`contracts/data_schema.md`](../contracts/data_schema.md) (generated from `tasteos_data/schema.py`).

## For B, C, D: using the data

```python
import pandas as pd
recipes = pd.read_parquet("data/processed/recipes.parquet")
interactions = pd.read_parquet("data/processed/interactions.parquet")
# quick work / unit tests (committed to git, no download needed):
recipes = pd.read_parquet("data/processed/sample/recipes_sample.parquet")
```

Get the full files with `dvc pull` (needs bucket access from E).

Diet rules (C's guardrail, B's filters):

```python
from tasteos_data.tagger import tag_recipe, find_violations, allergens
from tasteos_data.normalize import normalize_ingredient
find_violations(["tofu", "soy sauce", "parmesan cheese"], "vegan")  # [('parmesan cheese', 'dairy')]
allergens(["shrimp", "soy sauce"])                                   # ['gluten', 'soy', 'shellfish']
normalize_ingredient("2 cups chopped onions")                       # 'onion'
```

Supported diets: vegetarian, pescatarian, vegan, halal (no pork, lard, gelatin or alcohol; cannot check slaughter), gluten_free, dairy_free, egg_free, nut_free.
Allergens: gluten, dairy, egg, nuts (tree nuts and peanuts), soy, sesame, fish, shellfish.

## Reproduce

```bash
cd data
pip install -r requirements.txt
dvc pull           # or, first time: python -m tasteos_data.fetch all  (needs a Kaggle API token)
dvc repro          # runs only the stages whose inputs changed
pytest -q          # 109 tests: tagger, normalisation, subset, cleaning, schema, Pandera, validation, external sources, split, EDA, drift, feedback loop
```

Settings (subset size, outlier thresholds, sample size) live in `params.yaml`.

## Data sources and licences

See `DATASETS.md` for every source on the shortlist, which ones are used, licences, limitations and why the rest are deferred.

## Known limits (for the report)

- Diet flags are keyword rules, deliberately conservative: an unclear ingredient counts as unsafe. "Broth" or "stock" with no qualifier is treated as meat; oats count as gluten.
- Most-reviewed subset is biased towards popular recipes. This is intended (CF needs signal) but popularity baselines will look strong.
- Ratings are heavily skewed to 5 stars, as in the original data.
- Halal means "no pork, lard, gelatin or alcohol ingredients". Keyword rules cannot check how meat was slaughtered.
- Indian Food and TheMealDB recipes have no ratings, so they only help content-based and cold-start recommendations.
- Ingredient strings are split on commas for the Indian dataset, so a note like "onion, finely chopped" can leave a stray fragment; normalisation drops most of them.
