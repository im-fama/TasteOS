# Report section — A: Problem, Data and Pipeline (draft)

Final draft, Thu Dec 10: data numbers are from the data-v2 run (`data/reports/eda/EDA.md`, `data/processed/stats.json`,
`data/reports/*.json`); model numbers are B's verified data-v1 test results (`models/artifacts/final_test_results.json`).
Figures referenced as (Fig. x) are the PNGs in `data/reports/eda/`.

---

## 1. Problem and data

**Problem.** People with dietary needs (vegan, gluten-free, halal, nut or shellfish allergies) have to filter generic recipe sites by hand, and those sites rank by overall popularity, not by what an individual likes or has at home. TasteOS recommends recipes that fit a user's taste, diet and pantry, and adapts a recipe when it doesn't fit.

**Target users.** (1) Home cooks with a dietary restriction or allergy, for whom a wrong suggestion is unsafe, not just unhelpful; (2) cooks who want to use what is already in the pantry; (3) users in our launch markets, Pakistan, Saudi Arabia and the USA, which is why South Asian recipes and a halal filter matter.

**Success metrics (agreed with B).**

| Level | Metric | Target | Result |
|---|---|---|---|
| Offline ranking | NDCG@10 and Precision@10 on a held-out test set | beat the popularity baseline | met: collaborative NDCG@10 0.008655 vs 0.000597, Precision@10 0.001796 vs 0.000117 |
| Safety | Share of recommendations that break the user's diet or allergens | 0 (hard filter + tests) | enforced by the diet filter and guardrail tests |
| Coverage | Share of the catalogue that is ever recommended | well above the popularity baseline | met: collaborative 6.42% vs popularity 0.03% |
| Online (demo) | Rating rate and click-through on recommendations | tracked in Grafana | first app export: 31 ratings, 45 clicks |

Model results are B's verified test results on **data-v1** (the Food.com 50k subset), using a **per-user chronological split** (`models/src/split.py`): for every user with at least 5 positive ratings (4 stars or more), the latest positive interaction is the test item, the second latest the validation item and all earlier ones are training. Every test user therefore has history in training, so these results do not measure user cold start, and because the split is per user rather than one global cut-off, other users' later ratings can appear in training. This differs from the global time-based split in §3 (data-v2), which B's reported results do not use, so the two are not directly comparable. Absolute values are low because each user has a single test item among ~49k recipes.

**Data.** We use three sources (details, licences and deferred sources: `data/DATASETS.md`):

| Source | Role | Size after cleaning |
|---|---|---|
| Food.com Recipes and User Interactions (Li, Majumder et al., EMNLP 2019) | Recipes **and** user ratings: the only source for collaborative filtering and evaluation | 49,397 recipes, 786,115 reviews, 181,994 users |
| Indian Food (Archana's Kitchen), CC BY 4.0 | South Asian coverage; independent diet labels to check our tagger | 6,295 recipes |
| TheMealDB public API | 25+ cuisines; demonstrates API ingestion | 790 recipes |

The full Food.com set has 231,637 recipes and 1,132,367 reviews from 2000–2018. To fit one EC2 instance we keep the **50,000 most-reviewed recipes** (ties broken by id, so the subset is reproducible). This favours popular recipes; we accept it because collaborative filtering needs several ratings per item, and note that popularity baselines will look stronger than on the full catalogue. The Indian and TheMealDB recipes have no ratings and serve as content-only (cold-start) items.

## 2. Exploratory data analysis

The EDA runs as a pipeline stage (`dvc repro eda`), so every number below is regenerated with the data (`notebooks/eda.ipynb` shows it interactively).

- **Ratings are skewed and sparse.** 74.5% of ratings are 5 stars (mean 4.695; Fig. 1). Only 8.7 in 100,000 user × recipe pairs are rated (99.991% empty); 73.6% of users left exactly one review and the top 1% of users wrote 44.2% of reviews (Fig. 2–3). Implication: plain rating prediction would learn "everything is 5 stars", so B ranks with implicit feedback and evaluates with ranking metrics.
- **Cold start is large on the user side.** 89.7% of users have fewer than 5 reviews, and 94.5% of test users never appear in train (Fig. 4). Recipes are the opposite: because we kept the most-reviewed recipes, almost none (0.0%) has fewer than 5 reviews and only 3.4% of test recipes are unseen in train; the 7,085 content-only recipes (12.5% of the catalogue) have no reviews at all. Implication: the hybrid model needs content features (ingredients, tags) and a popularity fallback for new users, not collaborative filtering alone.
- **Coverage.** 114 distinct cuisines, though 55.3% of recipes carry no cuisine tag. Food.com has only 538 recipes tagged Indian; the Indian dataset adds 6,295 South Asian recipes (Fig. 5). Diet fit differs by source (Fig. 6): 57.9% of Food.com recipes are vegetarian vs 89.5% of Indian Food, and 79.6% vs 98.5% are halal. Allergen prevalence: Fig. 7 (e.g. dairy in 61.6% of Food.com recipes, nuts in 18.1% of Indian Food).
- **Ingredient vocabulary.** 34,241 raw ingredient strings shrink to 13,736 canonical names after normalisation (59.9% fewer); the top 100 ingredients cover 61.0% of all mentions (Fig. 8–9). Implication: a compact vocabulary for content features and pantry matching.
- **Time.** Reviews peak in 2008 (115,344) and thin out after (Fig. 11), which sets the time-based split dates.

## 3. Data pipeline

A DVC graph of nine stages (figure: `dvc dag`), run with one command, `dvc repro`, versioned in an S3 remote and tagged **data-v1** and **data-v2**. Raw files are fetched by script (`tasteos_data.fetch`: Kaggle API and TheMealDB API), never downloaded by hand.

| Stage | Role |
|---|---|
| validate_raw | Gate: 15 checks on the raw files |
| ingest | 50k subset |
| clean | Parse, normalise ingredients ("2 cups chopped onion" → onion; dhania → coriander), remove outliers, add 8 diet flags, allergens, cuisine and course |
| validate_processed | Gate: our checks + a Pandera schema |
| ingest_external | Gate: Indian Food + TheMealDB into the same format |
| ingest_feedback | Gate: app feedback against a published contract |
| split | Time-based 80/10/10 train/val/test for B; app feedback to train only |
| drift_report | Signal: PSI per feature + Evidently report + Prometheus metrics |
| eda | Charts and summary tables |

Cleaning removed 8,072 rows (603 recipes, 7,469 interactions), mostly reviews of recipes dropped during cleaning (7,469) and recipes with an implausible cooking time (355); every dropped row is counted per rule (Fig. 12). The **time-based split** trains on the oldest 80% of reviews (628,791) and tests on the newest 10% (78,636, test from 2014-07-30; validation from 2012-01-23), so no future rating leaks into training anywhere in the dataset. It is published for B as `processed/splits/`; B's reported model results (§1) use a per-user chronological split on data-v1 instead.

**Contracts.** The processed schema and the feedback format (`contracts/`) are generated from the same code that enforces them. Diet rules live in one module (`tagger.py`) that the recommender filters and the GenAI guardrail both import.

**Diet tagger accuracy.** Rules are deliberately conservative (an unclear ingredient counts as not fitting). Checked two ways: (1) against the Indian dataset's own labels, our vegetarian flag agrees on 98.5% of 5,998 recipes (precision 99.4%), with 33 unsafe errors, i.e. non-vegetarian by the dataset's label but tagged vegetarian (`reports/tagger_crosscheck.json`). Some of these are label noise in the source (e.g. a recipe for boiling root vegetables), others are real misses such as eggs, which the dataset counts as non-vegetarian; (2) a hand spot-check of 100 recipes across all three sources (50 Food.com, 30 Indian Food, 20 TheMealDB): vegetarian 99% (1 unsafe error), vegan 98% (2), gluten-free 98% (2), halal 99% (0 unsafe, 1 over-cautious) (`reports/spotcheck/tagger_spotcheck_results.md`). The 5 unsafe errors came from spellings and processed ingredients the rules did not expand: "gelatine leafs" (caught for halal but not vegetarian), "salad dressing" and "Cool Whip" (hidden egg and dairy), and "breadsticks" and "tawa paratha" (wheat). We added rules for these (the "gelatine" spelling; mayonnaise-based dressings as egg; whipped toppings, caseinates and pudding as dairy; graham crackers as honey; breadsticks and South Asian wheat breads and flours such as paratha, roti, atta and sooji as gluten, with rice and millet rotis excepted), plus regression tests. Re-scored on the same 100 labels, unsafe errors fall from 5 to 0 and vegetarian, vegan and gluten-free reach 100%, halal stays at 99% (`reports/spotcheck/tagger_spotcheck_rescored_results.md`); because the fixes came from this sample, this is not an independent estimate. The fix lowers the vegan share of Food.com recipes from 15.4% to 15.0% and gluten-free Indian Food from 66.5% to 65.0%. Halal means "no pork, lard, gelatin or alcohol"; rules cannot check slaughter.

**Validation in action.** A corrupted copy of the raw data (5% invalid ratings, 3% unreadable ingredient lists, 2% bad dates) fails 3 of 15 checks and stops the pipeline with exit code 1 (figure: `screenshots/bad_file_demo.png`).

**Tests.** 120 tests (tagger, normalisation, cleaning, schema, Pandera, both gates, external sources, split, EDA, drift, feedback) run in CI on every push (`data-ci` workflow), which also checks that the contracts match the code.

## 8. Monitoring (data side)

Drift is measured with the Population Stability Index. For each feature, values are split into bins; with e = share of reference rows in a bin and a = share of current rows, PSI = Σ (a − e) · ln(a / e). Below 0.10 is stable, 0.10–0.25 moderate, above 0.25 major. We track 11 features of the recipes users rate (cooking time, calories, ingredient count, protein, sugar, rating, cuisine, course, three diet flags). Results are exported as Prometheus gauges (`data_drift_detected`, `data_drift_max_psi`, PSI per feature), alert rules fire on major drift and on a report older than 24 hours, and an Evidently HTML report gives per-feature charts.

On Food.com alone, reviews before 2016 vs from 2016 are **stable** (max PSI 0.071 on `course`; all 11 features below 0.10).

## 9. Feedback loop (data side)

The app exports feedback in a published format; `ingest_feedback` validates it and turns ratings into training rows. The first real export from the app (76 events from 5 users: 31 ratings, 45 clicks, across vegan, gluten-free, halal, vegetarian and pescatarian users) passed with 0 bad rows, checked against the full catalogue. Once 500 app ratings exist, drift compares app feedback with data-v2, and `check_drift` gives E's retrain script one decision (exit code 10 = drift, 0 = none). For the demo, a simulated cohort of 150 vegan users who prefer quick recipes (1,090 ratings) gives major drift led by the vegan flag (PSI 9.53, with 8 of 11 features above 0.25), which triggers retraining; a control cohort that behaves like Food.com users stays stable (max PSI 0.027, on cuisine) and does not trigger a retrain.

**Limitations.** Keyword diet rules, not a trained classifier; PSI shows that the mix of rated recipes changed, not that model quality dropped (B's evaluation checks that); no ratings for the Indian and TheMealDB recipes; nutrition comes from Food.com, not USDA.
