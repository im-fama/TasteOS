# Report section — A: Problem, Data and Pipeline (draft)

> **Branch rule:** do not merge into `main` until the last day. Push all code to `hafsa/data`.

Draft written Tue Dec 8. Replace every **[FILL: …]** with the numbers from your real run
(`processed/stats.json`, `reports/*.json`) before C merges the report on Thu 8pm.

---

## 1. Problem and data

Home cooks with dietary needs (vegan, gluten-free, nut allergies) have to filter generic recipe sites by hand, and ratings on those sites ignore what an individual likes. TasteOS recommends recipes that match a user's taste and diet, and adapts recipes when they don't fit.

We use the **Food.com Recipes and User Interactions** dataset (Li, Majumder et al., EMNLP 2019; Kaggle `shuyangli94/food-com-recipes-and-user-interactions`), [FILL: licence as shown on Kaggle]. It has 231,637 recipes and 1,132,367 reviews from 2000–2018, with ingredients, steps, cooking time, nutrition, tags and 1–5 ratings. It is the only public source in our shortlist with real user–recipe ratings, which collaborative filtering and our evaluation (Precision@K, NDCG@K) need. We considered RecipeNLG, Recipe Pairs, an Indian recipes set and USDA FoodData Central, and deferred them to keep the first version within scope.

To keep training fast on one EC2 instance we keep the **50,000 most-reviewed recipes** (ties broken by id, so the subset is reproducible) and all their reviews. This gives 49,397 recipes, 786,115 interactions and 181,994 users (`processed/stats.json`). The subset is biased towards popular recipes; we accept this because collaborative filtering needs enough ratings per item, and we note that popularity baselines will look stronger than on the full catalogue. Ratings are heavily skewed to 5 stars (mean 4.695).

## 2. Data pipeline

The pipeline is a DVC graph of six stages (figure: `dvc dag`), run with one command, `dvc repro`. Raw files and outputs are versioned in an S3 DVC remote; the first processed version is tagged **data-v1** in git.

| Stage | Role |
|---|---|
| validate_raw | Gate: 15 checks on the raw files (columns, row counts, unique ids, parse rates, rating range, nulls, orphans) |
| ingest | Selects the 50k subset |
| clean | Parses list fields, normalises text, removes outliers, adds 7 diet flags, cuisine and course |
| validate_processed | Gate: schema contract, row counts, referential integrity, plausible rating and diet-flag rates |
| ingest_feedback | Gate: checks app feedback exports against a published contract, converts ratings to training rows |
| drift_report | Signal: PSI per feature, written as JSON, Markdown and Prometheus metrics |

Cleaning removed 8,072 rows (603 recipes, 7,469 interactions); the largest causes were reviews of recipes dropped during cleaning (7,469) and recipes with an implausible cooking time (355). Every dropped row is counted per rule, so the cleaning is auditable.

**Contracts.** The processed schema (`contracts/data_schema.md`) and the feedback format (`contracts/feedback_schema.md`) are generated from the same code that enforces them, so the documentation cannot drift from the checks. Diet rules live in one module (`tagger.py`) that both the recommender filters and the GenAI guardrail import, so "vegan" means the same thing everywhere. The rules are deliberately conservative: an unclear ingredient (e.g. unqualified "broth") counts as not vegan.

**Validation in action.** A deliberately corrupted copy of the raw data (5% invalid ratings, 3% unreadable ingredient lists, 2% bad dates) fails 3 of 15 checks; the pipeline stops with exit code 1 and no data reaches training (figure: [FILL: screenshot]).

**Tests.** 58 unit tests cover the tagger, subset rule, cleaning, schema, both validation gates, drift and the feedback loop. They run in CI on every pull request.

## 8. Monitoring (data side)

Drift is measured with the Population Stability Index. For each feature, the values are split into bins; with e = share of reference rows in a bin and a = share of current rows, PSI = Σ (a − e) · ln(a / e). Below 0.10 is stable, 0.10–0.25 moderate, above 0.25 major. We track 11 features of the recipes users rate: cooking time, calories, number of ingredients, protein, sugar, rating, cuisine, course and three diet flags. The result is exported as Prometheus gauges (`data_drift_detected`, `data_drift_max_psi`, PSI per feature), and alert rules fire on major drift and on a drift report older than 24 hours.

On data-v1 alone, reviews before 2016 vs from 2016 give **stable** (max PSI 0.071 on `course`; all 11 features below 0.10).

## 9. Feedback loop (data side)

The app's rating widget exports events in the feedback format; `ingest_feedback` validates them and turns ratings into training rows with the same schema as data-v1. Once 500 app ratings exist, the drift report compares app feedback with all of data-v1. `check_drift` gives E's retrain script a single decision (exit code 10 = drift, 0 = none).

To demonstrate the loop we simulate a new cohort of 150 vegan users who prefer quick recipes. Their 1,090 ratings give major drift, led by the vegan flag (PSI 9.53; 8 of 11 features above 0.25), which triggers retraining. A control cohort that behaves like data-v1 gives a max PSI of 0.027 and no retrain, showing the check does not fire on normal traffic.

**Limitations.** Diet flags are keyword rules, not a trained classifier. PSI shows that the mix of rated recipes has changed, not whether model quality has dropped; that check belongs to B's evaluation step after retraining.
