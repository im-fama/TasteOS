# TasteOS

Recipe recommendations for a user's taste, diet and pantry, plus recipe rewriting (vegan, gluten-free, allergen swaps, "cook with what I have").
Built as an **MLOps Level 2 (CI/CD pipeline automation)** course project: every change is tested and deployed automatically, the system is monitored, and new user feedback can trigger retraining with a logged decision.

## Architecture

```mermaid
flowchart LR
  U["User"] --> W["Web app (nginx, :8080)"]
  W --> A["FastAPI backend (:8000)"]
  A --> R["Recommender: model from MLflow registry"]
  A --> M["Modifier: rules + Gemini + diet/allergen guardrail"]
  A --> P[("Postgres")]
  A -->|"feedback export (CSV)"| F["data/feedback/inbox"]
  F --> D["DVC pipeline: validate, ingest, split, drift report"]
  D --> T["retrain.py: train, evaluate, decide"]
  T --> G["MLflow registry (champion alias)"]
  G --> R
  A -->|"/metrics"| PR["Prometheus"]
  D -->|"drift result"| PG["Pushgateway"] --> PR
  PR --> GR["Grafana + alert rules"]
```

A three-tier containerised system: web, one FastAPI backend (a modular monolith, not microservices) and data/platform services. Everything runs through one `docker-compose.yml` with pinned image versions.

## The MLOps loop

| Stage | What happens | Where |
|---|---|---|
| Data | ingest, clean, validate (Pandera), version with DVC and S3 (tags `data-v1`, `data-v2`) | `data/`, `data/dvc.yaml` |
| Models | popularity, content-based, collaborative and hybrid models compared on a time-based split, tracked in MLflow | `models/` |
| Registry | model `tasteos-recommender`; the `champion` alias marks what serves | MLflow |
| Serving | the API loads the registry model at startup (`RECOMMENDER_BACKEND=mlflow`) | `app/backend/` |
| Feedback | app events are exported to a CSV, validated and ingested | `data/feedback/`, `data/tasteos_data/feedback.py` |
| Drift gate | PSI per feature; warn 0.10, fail 0.25 | `data/tasteos_data/check_drift.py` |
| Retrain | `dvc repro`, drift gate, train, evaluate, log decision | `infra/retrain/retrain.py` |
| Decision | `evaluate.py` exits 0 (candidate beats champion), 1 (does not) or 2 (error); outcome is `would_promote`, `rejected`, `skipped` or `error` | `models/evaluate.py` |
| Promotion | **human-approved by design**; the loop never changes Production | registry |
| Rollback | one command moves `champion` back, then restart the API | `infra/retrain/rollback.py` |

Run the loop on the server: `python3 infra/retrain/retrain.py` (options `--force`, `--skip-dvc`). Decisions are appended to `infra/retrain/decisions.jsonl` and published to Prometheus. Training takes about 25 seconds and evaluation 30+ minutes, so it runs in the background.

## DevOps

| Area | Implementation |
|---|---|
| CI (`ci.yml`) | `lint-test` (ruff, black, pytest) and `docker` (Compose check and image build) are required on every PR; `data-ci.yml` runs the data tests; `autofix-lint.yml` fixes style on branches |
| CD (`deploy.yml`) | merge to `main` -> SSH to EC2 -> stash generated pipeline files -> `git pull --ff-only` -> `docker compose up -d --build` -> `/health` smoke test with retries |
| Infrastructure | one AWS EC2 node (Sydney), Elastic IP, IAM instance profile, S3 as the DVC remote; created with AWS CLI commands (Terraform is future work) |
| Monitoring | Prometheus scrapes `/metrics`; Pushgateway carries the batch drift result; Grafana dashboard is provisioned from the repo (9 panels); 4 alert rules; CloudWatch heartbeat and status-check alarms email through SNS |
| Demo operations (`demo-actions.yml`) | one-click actions: `inject_drift`, `publish_drift`, `start_loop`, `loop_status`, `simulate_promote_v2`, `rollback_to_v1`, `restart_api`, `reset` |

Deployment type: in-place recreate (about 25 s of API downtime). Moving the registry alias switches models like a blue/green switch.

## Tech stack

Python, pandas, scikit-learn | DVC, Pandera, Evidently | MLflow | FastAPI, Postgres, React (Vite) + nginx | Gemini API with a rules-only fallback | Docker Compose | GitHub Actions | Prometheus, Pushgateway, Grafana | AWS EC2, S3, IAM, CloudWatch, SNS

## Run locally

```bash
cp .env.example .env        # edit passwords; never commit .env (repo is PUBLIC)
docker compose up -d --build
```

| Service | URL |
|---|---|
| Web app | http://localhost:8080 |
| API docs | http://localhost:8000/docs |
| MLflow | http://localhost:5000 |
| Prometheus | http://localhost:9090 |
| Grafana (user admin) | http://localhost:3000 |

On the deployed server, replace `localhost` with the EC2 address. Main `.env` switches: `RECOMMENDER_BACKEND` (`mock` or `mlflow`), `MLFLOW_MODEL_URI`, `MODIFIER_BACKEND`, `GEMINI_API_KEY`, `SECRET_KEY`.

## Folders and owners

| Folder | Owner |
|---|---|
| `data/` | A - Data & Pipeline |
| `models/` | B - Recommendation models |
| `genai/` | C - Recipe modification (GenAI) |
| `app/` | D - Application |
| `infra/`, `.github/` | E - Platform & MLOps |
| `contracts/` | frozen interfaces, change by PR only |

Reports: `REPORT_SECTION_A.md` (data), `REPORT_SECTION_D.md` (app), `REPORT_SECTION_E.md` (platform and MLOps), `genai/REPORT.md` and `genai/MODEL_CARD.md` (GenAI).

## Dev setup

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pre-commit install
pytest -q
```

## Team rules

1. Pull requests only; CI must be green.
2. If it does not run in CI or in `docker compose`, the repo is broken, not the person. Fix repo or docs first, then discuss.
3. Stubs first: every contract ships a working fake so nobody waits.
4. No secrets in git. Use `.env` locally and GitHub Secrets in CI.

## Known limits

Promotion is manual; the loop is started by a button, not a schedule; there is no HTTPS, image scanning or MLflow login; AWS resources are created by CLI, not Terraform. After the demo the server, Elastic IP, bucket and IAM users are deleted to stop cost.