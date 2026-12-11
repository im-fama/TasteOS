# TasteOS: Member B Contribution Report

**Team member:** Muhammad Ali  
**ERP:** 31497  
**Role:** Recommendation Model Engineer (Person B)  
**Project:** TasteOS End-to-End MLOps  
**Development:** Google Colab; GitHub branches `ali/models`, `ali/mlops-automation`, `ali/feedback-training-fix`  
**Primary evaluation dataset:** Food.com `data-v1`

## 1\. Contribution at a glance

I developed and evaluated four recipe recommendation approaches, selected Collaborative Filtering based on held-out ranking performance, implemented dietary filtering and cold-start fallback, and packaged the inference code as reusable Python modules and an MLflow PyFunc model. I then added MLflow-backed training and evaluation scripts, candidate artifacts, and feedback-aware retraining. My changes were integrated through GitHub pull requests with CI checks. The deployed retraining loop, model promotion, API restart, and rollback are infrastructure/application integration activities coordinated with other team members.

|Area|Work completed / evidence|
|-|-|
|Data integration|Retrieved versioned processed Food.com data from S3 with DVC; validated schema and counts|
|Modelling|Popularity, TF-IDF content-based, Truncated SVD collaborative, weighted hybrid|
|Evaluation|Per-user chronological train/validation/test split; Precision@10, Recall@10, NDCG@10, catalogue coverage|
|Selection|Collaborative Filtering had the highest held-out NDCG@10|
|Inference|Reusable modules, serialized models, dietary filtering, popularity fallback|
|MLflow|`tasteos-recommender` v1 Production/champion; v2 candidate; v3 intentionally weak demo-only version|
|Automation|`train.py` emits a run ID; `evaluate.py --run-id` downloads candidate artifacts and writes machine-readable decisions|
|Feedback|Updated training to append validated positive app feedback **after** splitting historical data, to training only|
|Integration|Initial modelling PR #14, automation PR #19, feedback fix PR #31 reported merged; CI green before merge|

## 2\. Development approach and data

Development was performed in Google Colab because development tools could not be installed on the office laptop. I worked from the shared repository and used DVC to retrieve processed data from AWS S3. The original `TasteOS\_Model\_Development.ipynb` was retained as an experimental and diagnostic record, while reusable code was placed under `models/src/` so production execution does not require running notebook cells.

The verified `data-v1` processed dataset contained:

|Measure|Count|
|-|-:|
|Recipes|49,397|
|Interactions|786,115|
|Unique users|181,994|
|Positive interactions (rating >= 4)|700,812|

I used ratings of 4 or 5 as positive feedback for Top-K recommendation modelling. Unrated reviews were not treated as zero-star ratings. I integrated Person A's shared dietary tagger and checked 100 recipe dietary flags against the tagger with zero mismatches in that sample.

## 3\. Models implemented and why

1. **Popularity baseline:** Bayesian weighted-rating scores account for average rating and number of ratings. This provides a simple non-personalized benchmark and a fallback for new users.
2. **Content-based:** TF-IDF representations use recipe name, description, ingredients, tags, cuisine and course. User preferences are constructed from positively interacted recipes, allowing similarity-based recommendations without a full recipe-by-recipe similarity matrix.
3. **Collaborative Filtering:** A sparse user–recipe interaction matrix is factorized using Truncated SVD with 100 latent factors. The learned factors capture interaction patterns and produce personalized ranking scores.
4. **Hybrid:** Normalized collaborative, content and popularity scores are combined with validation-selected weights. The tested configuration used 70% collaborative, 25% content and 5% popularity. It improved catalogue coverage compared with collaborative alone, but not the primary test ranking metric.

## 4\. Evaluation methodology

The reported final metrics are from **`data-v1`, using a per-user chronological split implemented in `models/src/split.py`**, not the later fixed global time-based `data-v2` split.

Only users with at least five positive interactions were eligible. For each eligible user, the most recent positive interaction was assigned to test, the second-most recent to validation, and earlier interactions to training.

|Partition|Positive interactions|
|-|-:|
|Training|497,093|
|Validation|17,039|
|Test|17,039|

Chronological ordering checks found zero temporal-order violations in the original split. Models were evaluated using Precision@10, Recall@10, NDCG@10 and catalogue coverage. NDCG@10 was the primary model-selection metric. Hybrid weights were selected on validation before the final held-out test comparison.

### Verified held-out test results (`data-v1`)

|Model|Precision@10|Recall@10|NDCG@10|Catalogue coverage|
|-|-:|-:|-:|-:|
|**Collaborative Filtering**|**0.001796**|**0.017959**|**0.008655**|6.42%|
|Hybrid|0.001538|0.015376|0.007764|16.90%|
|Content-based|0.000252|0.002524|0.001329|40.92%|
|Popularity|0.000117|0.001174|0.000597|0.03%|

**Selection:** Collaborative Filtering achieved the highest test NDCG@10, Precision@10 and Recall@10, so it was selected as the primary ranking model. The hybrid offered greater coverage, but lower NDCG@10. These are offline results on the specified eligible-user cohort, not evidence of production uplift or results on `data-v2` fixed splits.

## 5\. Packaging, serving and safety

I refactored the modelling logic into modules including `data.py`, `split.py`, `metrics.py`, `popularity.py`, `content.py`, `collaborative.py`, `hybrid.py` and `recommender.py`. Models were serialized using Joblib and reloaded for consistency checks.

The Python recommendation interface is `recommend(user\_profile, pantry, k)`. It uses learned collaborative scores for known users and a popularity fallback for cold-start users. Dietary filtering uses the shared tagger. Existing-user and cold-start vegan inference checks returned 10 recommendations without detected vegan violations in the tested cases. **The `pantry` argument is accepted but is not yet used for ranking.**

For MLflow, I packaged a loadable PyFunc model with collaborative and popularity artifacts, recipe metadata, inference code and dietary tagger dependencies. Its `predict()` method accepts a Pandas DataFrame with `user\_id`, `diet` and `k`, and returns recipe IDs and ranking scores. The application adapter must map the app's `recommend()` request to this DataFrame contract and map the results back. This is not a native direct `recommend()` method on the MLflow PyFunc object.

## 6\. MLflow registry and candidate demonstrations

I connected to the team's MLflow server and used the `TasteOS-Recommender-v2` experiment. The model is registered under `tasteos-recommender` with persistent artifact storage.

|Version|Purpose|Verified registry state|
|-|-|-|
|**v1**|Selected initial collaborative model|Production stage and `champion` alias|
|**v2**|Collaborative model from the later automated training run|Registered with `candidate` alias; not Production|
|**v3**|Intentionally weakened model for a rejection-path demonstration|Registered as demo-only; not Production|

All three registered versions successfully loaded through MLflow PyFunc and returned 10 recommendations for the tested existing and cold-start users. v3 was constructed by zeroing collaborative user factors; it is **synthetic demo material**, not a genuine newly trained weak model. Successful loading does not itself establish that v3 was rejected by the automated evaluation gate.

The original v1 remained Production/champion during v2/v3 registration. A separate manual weak-score decision check returned REJECT while leaving champion v1 unchanged; that was a simulation, not an end-to-end automatic rejection test.

## 7\. MLOps training and evaluation automation

### Training (`models/train.py`)

The automated training script loads configured processed data, prepares positive interactions, splits the historical data, trains four approaches, saves artifacts under a run-specific candidate directory and logs artifacts and parameters to MLflow. It prints the MLflow Run ID on the final output line for the orchestration workflow.

```bash
python -m models.train --config models/configs/model.yaml
```

A real training run completed with exit code 0 and produced candidate MLflow Run ID `6e21c85db1b0436d93c9a1942d9647d7`. Candidate artifacts were uploaded and subsequently retrieved by the evaluation script.

### Evaluation (`models/evaluate.py`)

```bash
python -u -m models.evaluate --config models/configs/model.yaml --run-id <RUN\_ID>
```

The evaluation script accepts a specific candidate Run ID, downloads its artifacts, calculates Top-K metrics and produces a JSON decision. The intended exit-code contract is 0 for APPROVE, 1 for REJECT and 2 for REVIEW\_REQUIRED/error. The actual automated run above completed evaluation with `REVIEW\_REQUIRED`, exit code 2, because comparable unseen evaluation evidence was not established. The candidate's validation NDCG@10 was 0.0093007463. That must **not** be directly compared with the champion's logged held-out test NDCG@10 of 0.008655 as if the two partitions were identical.

Later candidate/champion comparison logic was added to evaluate both on held-out users and check recipe overlap, with a compatibility correction requested for MLflow 2.16 versus 3.x wrapper access. **A zero recipe-overlap check alone is not a complete temporal leakage guarantee.** Do not claim automatic approval/rejection has been validated end-to-end without a recorded comparable-window test.

### Promotion and deployment ownership

The team later agreed to **human-approved promotion by design**. Person B supplies model evaluation and registry candidates; Person E handles retraining orchestration, approval workflow, promotion, deployment, restart and rollback. This is different from claiming unattended automatic promotion is complete.

## 8\. Feedback-aware retraining fix

Anusha identified a gap: drift and feedback ingestion used `data/processed/feedback\_interactions.parquet`, while the original training script read only historical `interactions.parquet`. This meant retraining could be triggered without incorporating new app ratings.

After Hafsa confirmed matching columns and types (`user\_id`, `recipe\_id`, `date`, `rating`, `review`), non-overlapping app user IDs and valid catalogue recipe IDs, I updated `train.py` to:

1. Perform the existing chronological split on historical positive interactions first.
2. Load `feedback\_interactions.parquet` if available.
3. Select feedback ratings >= 4 and append them **only to the training partition**.
4. Leave the historical validation and test partitions unchanged by the append.
5. Log `feedback\_training\_interactions` in the training summary and MLflow parameters.
6. Warn if the feedback file is missing, rather than silently implying feedback was used.

The initial real app export contained 31 ratings, including 20 positive ratings. A later vegan demo cohort was reported to add approximately 1,090 ratings. Those counts describe available feedback, **not a verified count consumed by a specific retraining run**. The feedback-training change was merged via PR #31; the first post-merge EC2 deployment was blocked by locally modified generated DVC/report files. Anusha subsequently reported that deployment was fixed and the loop ran end-to-end. A specific MLflow training log showing `feedback\_training\_interactions > 0` was not supplied in this record, so that exact verification remains an evidence item.

## 9\. GitHub collaboration, CI and integration

* **PR #14:** Initial modelling implementation merged into `main`.
* **PR #19:** MLflow-backed training and safe evaluation automation merged into `main`.
* **PR #31:** Feedback-aware training fix merged into `main` after Ruff/Black formatting corrections and green pre-merge CI.
* Resolved conflicts in `.gitignore`, model scripts and other merged changes without force-pushing over teammates' work.
* Ran Python compilation, Ruff, Black and three static automation contract tests. These tests passed, while static tests alone do not establish full deployment behaviour.
* A real MLflow training-to-evaluation run was exercised, including candidate artifact download and machine-readable review decision.

Fatima implemented the application adapter translating app requests to MLflow `predict(DataFrame)`. Anusha reported the EC2 retraining loop, deployment sync, API restart, live promotion/rollback and network access checks as handled. These are **team integration reports**, not tasks I independently implemented.

## 10\. Results, limitations and handoff

### Completed and evidenced

* Four recommendation methods implemented and compared on the `data-v1` per-user chronological held-out test.
* Collaborative Filtering selected on ranking quality.
* Reusable model modules, serialization, cold-start fallback and tested dietary filtering.
* MLflow v1 Production/champion, v2 candidate and v3 demo-only registry versions, with successful PyFunc loading.
* MLflow-backed automated training and evaluation interfaces tested on a real candidate run.
* Feedback-aware training change merged and handed off for server retraining.
* CI-green integration of the primary modelling and automation pull requests.

### Explicit limitations / evidence still needed

* Do not present the `data-v1` metrics as measurements from the fixed `data-v2` global time-based test set.
* Offline NDCG values are low in absolute terms; they establish relative ranking within this evaluation, not guaranteed app-level satisfaction.
* App pantry input is not yet used for model ranking.
* v3 is a synthetic weak-model demonstration; a recorded rejection-path result is distinct from merely registering it.
* The final candidate/champion decision must be based on genuinely comparable unseen data, with appropriate safety evidence.
* The exact positive-feedback count consumed in a completed EC2 retraining run should be confirmed from its MLflow summary/logs.
* Production deployment and rollback are owned by the infrastructure/application integration workflow, with human-approved promotion as agreed by the team.

## 11\. Reproducibility references

|Resource|Location / identifier|
|-|-|
|Repository|`im-fama/TasteOS`|
|Development notebook|`models/notebooks/TasteOS\_Model\_Development.ipynb`|
|Model source|`models/src/`|
|Training|`models/train.py`|
|Evaluation|`models/evaluate.py`|
|Diagnostic promotion gate|`models/promotion\_gate.py`|
|Configuration|`models/configs/model.yaml`|
|Initial held-out metrics|`models/artifacts/final\_test\_results.json`|
|Registered model|`tasteos-recommender`|
|MLflow experiment|`TasteOS-Recommender-v2`|
|Real automation candidate run|`6e21c85db1b0436d93c9a1942d9647d7`|

**Summary:** My contribution established a tested recipe-recommendation component and its training/evaluation interfaces for TasteOS MLOps. The strongest verified offline ranking model was Collaborative Filtering. I packaged it for MLflow, registered demonstration versions, enabled feedback-aware training, and handed the model and automation contracts to the team's retraining and application integration workflows. The report distinguishes verified model results from later integration claims and remaining evidence gaps.

