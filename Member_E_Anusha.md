# Role E: Platform and MLOps Engineering

**Anusha Randhawa** | Role E - Platform & MLOps Engineer | TasteOS | updated 11 Dec 2026


## At a glance

I designed, built and operate the delivery platform that makes TasteOS one continuously integrated, continuously deployed and continuously monitored system, following the MLOps Level 2 pattern (CI/CD pipeline automation).

| Capability | What was delivered |
|---|---|
| Cloud infrastructure | Single AWS EC2 node (Sydney, 2 vCPU / 8 GB, Elastic IP), IAM instance profile, scoped security group, S3-backed DVC remote |
| Containerisation | 7-service Docker Compose stack (API, web, Postgres, MLflow, Prometheus, Grafana, Pushgateway), pinned image versions |
| Continuous integration | GitHub Actions: lint (ruff, black), unit and data-pipeline tests, Compose validation and image build as required checks; auto-fix lint bot |
| Continuous deployment | Merge to `main` triggers SSH deploy plus a smoke test with retries; generated pipeline files are stashed before each pull |
| Observability | Prometheus + Pushgateway + Grafana (9 provisioned panels), 4 alert rules, CloudWatch heartbeat and status-check alarms with SNS email |
| Continuous training | `retrain.py`: one command runs `dvc repro` -> drift gate -> train -> evaluate -> logged decision |
| Model serving | App serves the registered model `tasteos-recommender` from the MLflow registry (verified v1, v2, back to v1) |
| Model lifecycle | One-command rollback; `restart_api` makes the app reload the registry model |
| Quality gates | 4 decision-path tests for the retrain loop; I reviewed and merged teammates' PRs after secret and infrastructure checks |
| Demo operations | 8 one-click GitHub Actions operations for the live demo |

## MLOps Level 2: where each stage stands

| Stage (Google diagram) | Status | Owner |
|---|---|---|
| 1. Orchestrated experiment | MLflow tracks `train.py` runs | B |
| 2. CI: build, test, package | Done: required checks on every PR | E |
| 3. CD: pipeline deployment | Done: merge-to-main auto deploy | E |
| 4. Automated pipeline | Built and run end to end: data rebuild, drift gate, train, evaluate | A, B, E |
| 5. CD: model serving | Done: app loads the registry model; alias switch plus restart verified | B, D, E |
| 6. Monitoring and trigger | Monitoring done; drift triggers the loop, but we start it by button, not on a schedule | E |


## 1. Infrastructure and security

One EC2 instance in Sydney (m7i-flex.large: 2 vCPU, 8 GB, 30 GB disk, 2 GB swap, Ubuntu 24.04) behind an Elastic IP, at about USD 0.10 per hour. One larger node was chosen because API, MLflow, Postgres, Prometheus and Grafana together need several GB. It was provisioned with AWS CLI commands (the cloud shell was blocked) and the command history is archived. Application and platform configuration is code, cloud provisioning is scripted by CLI.

<img width="1355" height="615" alt="image" src="https://github.com/user-attachments/assets/c92b0086-6749-4409-ab0d-88e5c7333eb0" />

*AWS EC2 instance tasteos (m7i-flex.large, Sydney), running*


Controls: key-only SSH with the key outside the repo; secrets in GitHub Secrets and a server-only `.env`; an IAM instance profile for CloudWatch and S3 so the server stores no AWS keys; per-user IAM keys limited to one S3 bucket; Pushgateway bound to localhost; Prometheus restricted to listed IPs. 

<img width="1354" height="637" alt="image" src="https://github.com/user-attachments/assets/d8963106-1119-4aa4-b455-c71c7a2a45e6" />

*Deployment credentials stored as GitHub Secrets; values are never visible or in the repo.*


## 2. Containerisation

`docker-compose.yml` defines the whole stack with pinned images (MLflow v2.16.0, Postgres 16.3, Prometheus v2.53.0, Grafana 11.1.0, Pushgateway v1.9.0) and a health-checked API. CI and the server build from the same definition. Batch jobs run in two Python virtual environments on the server because data code and model code pin incompatible `pyarrow` versions: `dvcenv` (data and DVC) and `modelenv` (model training).

<img width="1333" height="152" alt="image" src="https://github.com/user-attachments/assets/2112f382-bb3f-43c1-a182-d95e087c9c67" />

*All 7 services running from one Compose stack, with pinned image versions.*


## 3. Continuous integration

`ci.yml` has two required checks on every PR: `lint-test` (ruff, black, pytest at the root and in `data/`) and `docker` (Compose validation and API image build). An auto-fix workflow runs ruff and black on every non-main branch and pushes corrections. A clean runner exposed missing dependencies (`pandera`, `matplotlib`) that laptops hid; I added them.

<img width="1361" height="641" alt="image" src="https://github.com/user-attachments/assets/e489bfa6-9679-4083-a588-990ecf896d76" />

*A merged pull request with all checks passing (lint, tests, Docker build and app contract tests).*


## 4. Continuous deployment

`deploy.yml` runs on every push to `main`: SSH to EC2, stash generated pipeline files, `git pull --ff-only`, `docker compose up -d --build`, then a smoke test on `/health`.
- **Smoke test race:** the first version checked after a fixed 10 s, before the API had loaded the 49,397-recipe catalogue, and failed falsely. It now retries up to 20 times, 5 s apart, including on refused connections.
- **Deploy blocked by local changes:** `dvc repro` on the server rewrites tracked files (`data/dvc.lock`, reports). A later merge touching the same files made `git pull` refuse, and the deploy failed. Fix: the workflow stashes those generated paths before pulling, so nothing is lost and nothing blocks.

<img width="1366" height="639" alt="image" src="https://github.com/user-attachments/assets/bcfb1b6a-23be-4d46-a7ba-748bd3372d75" />

*Deployment steps: SSH deploy, then the health smoke test.*


## 5. Monitoring and alerting

Prometheus scrapes the API `/metrics` (frozen `tasteos_*` contract). The batch drift result reaches Prometheus through the Pushgateway (`tasteos_drift_status`, `tasteos_drift_max_psi`) via `push_drift.py`. Grafana is provisioned from the repo with 9 panels: request rate, p95 latency, 5xx rate, feedback events, drift status, max PSI, last retrain decision, Gemini tokens, Gemini cost. The 5xx panel says "No data" when there are no server errors, which is good. 

<img width="1366" height="731" alt="drift detected 1" src="https://github.com/user-attachments/assets/50d80297-6c96-4c86-8bea-7d120c082a5a" />

*Grafana TasteOS Overview, live request rate and latency*


Four alert rules: `ApiDown`, `HighErrorRate`, `HighLatencyP95`, `DataDriftDetected`.

<img width="1366" height="425" alt="prometheus - OK no drift pic 2" src="https://github.com/user-attachments/assets/6fed26c3-318a-4c3c-ac57-5a84713192ac" />

*Prometheus alert rules, none firing in normal operation*


Drift evidence: PSI is 0.0714 on normal data (warn 0.10, fail 0.25). After injecting a simulated vegan-heavy cohort it rose to about 9.6 (first run) and 5.2 (second cohort), and the dashboard showed DRIFT DETECTED. The drift box stays red until the next drift publish; the `reset` action restores green.

<img width="1366" height="682" alt="OK - no drift" src="https://github.com/user-attachments/assets/597adc9e-4f62-41e7-a10e-7dec06a8ec9a" />

*Before: drift OK, PSI 0.0714*


<img width="1366" height="648" alt="drift detected 2" src="https://github.com/user-attachments/assets/a363cd2a-9c74-4376-a8c0-c9425218fec0" />

*After injecting the vegan cohort: DRIFT DETECTED, PSI 9.60*


<img width="1366" height="619" alt="drift detected prometheus screen" src="https://github.com/user-attachments/assets/c2511b03-ba55-4d29-bc3c-ce124b3c81a9" />

*DataDriftDetected alert firing*


A second, independent layer is CloudWatch: a per-minute heartbeat metric, an alarm on 3 missed datapoints, and an instance status-check alarm, both emailing through SNS. Stopping the API produced an email in about 4 minutes.




## 6. Continuous training loop

`retrain.py`: `dvc repro` (rebuilds data and runs the drift report) -> drift gate (exit 10 means drift) -> `train` (prints the MLflow run id) -> `evaluate` (exit 0 candidate beats champion, 1 it does not, 2 error) -> decision appended to `decisions.jsonl` and published to Prometheus. The script injects the environment variables and interpreter paths itself. Feedback hops: Fatima's export writes events to `data/feedback/inbox/`, Hafsa's `ingest_feedback` validates them, Ali's training reads them, my script orchestrates.

**Time:** training about 25 s; evaluation 30+ minutes on the current script. It cannot run inside a demo slot, so it is run before the demo and its decision is shown.

| Run (UTC) | Outcome | Meaning |
|---|---|---|
| 9 Dec 10:34 | skipped | no drift |
| 9 Dec 10:44 | would_promote | candidate beat the stored champion score (first gate version) |
| 9-10 Dec | several errors | bring-up bugs: raw files missing in S3, `python` not found, missing env var, `evaluate` needing `--run-id`, MLflow wrapper attribute; each fixed |
| 10 Dec 18:41 | rejected | candidate NDCG equalled the champion to every digit |
| 11 Dec 05:19 and 05:53 | rejected | candidate NDCG@10 0.009257 vs champion 0.009301 |


<img width="1366" height="693" alt="drift detected and model gets rejected" src="https://github.com/user-attachments/assets/937d5406-97fa-4c94-8eae-e288ce958ab4" />

*Drift detected (PSI 5.20) and last retrain decision REJECTED*


**Gap found and fixed:** the 10 Dec result showed identical scores, which revealed that training read only `interactions.parquet` and ignored the feedback file. After fix the candidate's score differs, so new events now reach training. Repeat runs give the same score, so training is deterministic. Say "rejected: no improvement over the champion", not "the model was bad".

Promotion is **human-approved by design**: the loop logs `would_promote` or `rejected` and never changes Production. `train.py` does not register model versions; v1, v2 and v3 were registered by hand.

## 7. Model registry, serving and rollback

Registry state: `tasteos-recommender` v1 is Production and `champion`; v2 is the earlier candidate (archived); v3 is an old weak model that lacks the files the new evaluator needs, so it is not usable for the reject demo. The app loads `models:/tasteos-recommender/Production` **at startup**, so after any alias change the API must restart. `rollback.py` moves the `champion` alias and Production stage to a chosen version. Verified live: `simulate_promote_v2` then `restart_api` served v2; `rollback_to_v1` then `restart_api` served v1 again. Moving the alias works like a blue/green switch for models.

MLflow versions: the server image is 2.16.0, so the server environment uses `mlflow-skinny` 2.16.0. A newer client was deliberately not installed there.

## 8. Gemini (GenAI) integration

I put the API key on the server by typing it into a hidden prompt, and set `MODIFIER_BACKEND=python:genai.service:modify`. Google retired `gemini-2.5-flash` for new keys (HTTP 404); a direct API call diagnosed it, so we moved the default to `gemini-3.5-flash-lite`. Measured: about 1,900 tokens, USD 0.0004 and about 2 s per rewrite. Free-tier limits: 15 requests per minute and 250,000 input tokens per minute; the daily cap is unconfirmed. If the limit or an error hits, the service falls back to the rules-only rewrite with a notice.


<img width="1366" height="768" alt="ai rewriter proof pic 2 original version" src="https://github.com/user-attachments/assets/cce92038-955b-447b-9b94-269b050c0b2c" />

*Original recipe*


<img width="1366" height="733" alt="ai rewriter proof pic 3 your version" src="https://github.com/user-attachments/assets/7762b7b1-8f77-41db-be59-82f98479fa4e" />

*AI-rewritten vegan version*


<img width="1366" height="733" alt="ai rewriter proof pic 4 tokens" src="https://github.com/user-attachments/assets/ffef00c1-3d95-4068-bd24-50e2b67b1f12" />

*Safety check passed, the swap, and tokens, cost and latency*


<img width="1366" height="674" alt="grafana panel - gemini tokens and cost" src="https://github.com/user-attachments/assets/2cdabd71-6220-4dd8-84f9-0345a93ff13f" />

*Gemini tokens and cost panels*


## 9. Demo operations

`Demo actions` (GitHub Actions, Run workflow, pick one; run them one at a time):

| Action | What it does |
|---|---|
| `inject_drift` | adds the simulated vegan cohort to the feedback inbox |
| `publish_drift` | rebuilds data and publishes the drift result (about 75-90 s; Grafana turns red) |
| `start_loop` | starts the full retrain loop in the background |
| `loop_status` | prints the last log lines and latest decision |
| `simulate_promote_v2` | manually moves `champion` to v2 |
| `rollback_to_v1` | moves `champion` back to v1 |
| `restart_api` | restarts the API so it reloads the registry model |
| `reset` | removes the simulated cohort and republishes "no drift" (Grafana green) |

## 10. Problems found and fixed

| Problem | Cause | Fix |
|---|---|---|
| Deploy shown red though app was fine | smoke test ran before the API was ready | retry policy |
| CI red on data tests | missing `pandera`, `matplotlib` | added to CI deps |
| Deploy blocked | pipeline rewrote tracked files | stash before pull |
| Loop crashed at train | env var `MLFLOW_TRACKING_URI` missing | script sets it |
| `dvc repro` failed | stage commands call `python`, not `python3` | script puts `dvcenv` first on PATH |
| `dvc repro` failed | raw files never pushed to S3 | Hafsa pushed them |
| Evaluate crashed | MLflow wrapper attribute differs by version | Ali's `getattr` fix |
| Retrain ignored new data | training read only the old interactions | Ali's feedback fix |
| Rewrites fell back to rules | Gemini model retired | model changed |
| Rollback invisible in app | model loaded only at startup | `restart_api` action |

## 11. DevSecOps: what we have and what we do not

Have: secrets outside the repo, key-only SSH, least-privilege IAM and S3 access, pinned images, required PR checks, lint on every PR, no key or `.env` found in any PR I reviewed. Missing, stated openly: image and dependency scanning (cut first by the agreed scope-cut order), HTTPS (everything is plain HTTP), authentication on MLflow, GitHub secret scanning (needs the repo owner).

## 12. Architecture and deployment type (for the viva)

Containerised multi-service 3-tier system: web (nginx), a single FastAPI backend (a modular monolith, not microservices), and data and platform services. Deployment is a recreate (in-place) release with about 25 s of API downtime, not canary, rolling or blue/green; one server cannot run two versions behind a load balancer. At scale we would move to ECS or Kubernetes with rolling or canary releases.

## 13. Numbers to remember

7 containers | 2 required checks | 9 Grafana panels | 4 alert rules | 8 demo actions | deploy about 30 s | smoke test 20 retries | PSI 0.0714 stable, thresholds 0.10 and 0.25 | train 25 s, evaluate 30+ min | candidate 0.009257 vs champion 0.009301 | Gemini about 1,900 tokens and USD 0.0004 per rewrite | EC2 about USD 0.10 per hour.

## 14. Likely viva questions

- **How is human dependency minimised?** A merge triggers CI/CD, drift triggers retraining, a metric comparison decides promote or reject, and a bot fixes lint. The one human gate is promotion, deliberately.
- **Why GitHub Actions and MLflow, not Jenkins and SageMaker?** Same roles, no server to run, near-zero cost, right size for 5 days. SageMaker's strength is managed endpoints and monitoring at scale.
- **Is it infrastructure as code?** Partly: stack, pipelines, dashboards and alerts are committed files; AWS resources were created by CLI. Terraform is the next step.
- **Data drift or concept drift?** PSI detects data drift. Concept drift needs labels, which come from the feedback loop.
- **Why was the candidate rejected?** It scored slightly lower than the champion on the same split, so the champion stays.
- **What went wrong?** Section 10. Best stories: the smoke test race and the identical scores that exposed the feedback gap.
- **What would you do next?** Terraform, scheduled trigger, automatic promotion with safety checks, image scanning, HTTPS and auth, a container registry.

Do not claim: automatic promotion, that the loop registers models, full Level 2, microservices, or canary deployment.

## 15. After the demo (stop all cost)

Close the MLflow port rule, terminate the instance, **release the Elastic IP**, then delete the S3 bucket and the two IAM users.
