# data/ (owner: A, Data & Pipeline)

> **Branch rule:** do not merge into `main` until the last day. Push all code to `hafsa/data`.

Turns the raw Food.com dump into the versioned, schema-checked TasteOS dataset, and turns app feedback into new training data plus a drift signal.

```
raw/RAW_*.csv ─validate_raw─> ingest ─> clean ─> validate_processed ─> ingest_feedback ─> drift_report
                 (gate)                             (gate)          (gate, D's exports)   (signal)
```
`dvc dag` draws this graph. A failing gate exits 1, which stops `dvc repro` and fails CI.

| Stage | What it does |
|---|---|
| `validate_raw` | 15 named checks on the Kaggle files: columns present, row counts, unique ids, list and date fields parse (≥ 99%), ratings in 0–5, null rates, no orphan reviews. Report: `reports/validation_raw.json`. |
| `ingest` | Keeps the 50,000 most-reviewed recipes (deterministic: ties broken by id) and their interactions. |
| `clean` | Parses Food.com list strings, normalises text, splits nutrition into 7 columns, drops outliers (minutes > 2 days, calories > 5000, 1-ingredient recipes, broken rows), turns raw rating 0 into null (review without stars), keeps the latest review per (user, recipe), adds cuisine, course, 7 diet flags and rating summary, then validates against `schema.py`. Nothing is written if validation fails. |
| `validate_processed` | Schema contract, row-count range, no orphan interactions, plausible mean rating and diet-flag rates, no future dates. Report: `reports/validation_processed.json`. |
| `ingest_feedback` | Reads D's CSV exports from `feedback/inbox/`, checks each row against `contracts/feedback_schema.md`, drops bad rows with a count per rule, and writes app ratings in the interactions schema. Fails if more than 5% of rows are bad. Report: `reports/feedback_ingest.json`. |
| `drift_report` | PSI per feature, reference vs current. Once the app has ≥ 500 ratings it compares **app feedback vs all of data-v1**; before that, older vs newer Food.com reviews. Writes `reports/drift_report.json`, `.md` and `drift.prom` (Prometheus metrics). Never fails the pipeline: drift is a signal for retraining. |

Every dropped row is counted per rule in `processed/stats.json`. All thresholds live in `params.yaml`.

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

## For B: training data

Training data after feedback = `processed/interactions.parquet` + `processed/feedback_interactions.parquet` (same columns, concat them). App users have ids above 10,000,000,000.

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

data-v1 has no new data yet, so today's report compares Food.com reviews before 2016 with reviews from 2016 on. From Wednesday, `python -m tasteos_data.drift --current <feedback file>` compares new feedback with all of data-v1.

Schema contract: [`contracts/data_schema.md`](../contracts/data_schema.md) (generated from `tasteos_data/schema.py`).

## For B, C, D: using the data

```python
import pandas as pd
recipes = pd.read_parquet("data/processed/recipes.parquet")
interactions = pd.read_parquet("data/processed/interactions.parquet")
# quick work / unit tests (committed to git, no download needed):
recipes = pd.read_parquet("data/processed/sample/recipes_sample.parquet")
```

Get the full files with `dvc pull` (needs bucket access from E) or `gh release download data-v1 -D data/processed`.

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
pytest -q          # 58 tests: tagger, subset rule, cleaning, schema, validation, drift, feedback loop
```

Settings (subset size, outlier thresholds, sample size) live in `params.yaml`.

## Data source and licence

Food.com Recipes and User Interactions (Li, Majumder et al., "Generating Personalized Recipes from Historical User Preferences", EMNLP 2019), Kaggle `shuyangli94/food-com-recipes-and-user-interactions`. About 231k recipes and 1.1M reviews, 2000 to 2018. Check the licence shown on the Kaggle page and cite the paper in the report.

## Known limits (for the report)

- Diet flags are keyword rules, deliberately conservative: an unclear ingredient counts as unsafe. "Broth" or "stock" with no qualifier is treated as meat; oats count as gluten.
- Most-reviewed subset is biased towards popular recipes. This is intended (CF needs signal) but popularity baselines will look strong.
- Ratings are heavily skewed to 5 stars, as in the original data.
