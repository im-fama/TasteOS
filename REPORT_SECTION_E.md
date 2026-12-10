# Role E: Platform and MLOps Engineering

**Anusha Randhawa** | Role E - Platform & MLOps Engineer | TasteOS | 10 Dec 2026

## At a glance

I designed, built and operate the delivery platform that turns TasteOS from separate components into one continuously integrated, continuously deployed and continuously monitored system, aligned with MLOps Level 2 (CI/CD pipeline automation).

| Capability | What was delivered |
|---|---|
| Cloud infrastructure | Single-node AWS EC2 (Sydney, 2 vCPU / 8 GB, Elastic IP), least-privilege IAM instance profile, scoped security group, S3-backed DVC remote |
| Containerisation | 7-service Docker Compose stack (API, web, Postgres, MLflow, Prometheus, Grafana, Pushgateway) with pinned image versions |
| Continuous integration | GitHub Actions: ruff/black lint, unit and data-pipeline tests, Compose validation and image build as required status checks on a protected `main`; auto-fix lint bot |
| Continuous deployment | Merge-to-main triggers SSH deployment and a post-deploy smoke test with retry logic |
| Observability | Prometheus, Pushgateway and Grafana (provisioned 7-panel dashboard), 4 alert rules, CloudWatch heartbeat and status-check alarms with SNS email |
| Continuous training | One-command, drift-triggered orchestrator: `dvc repro` -> drift gate -> train -> evaluate -> logged decision |
| Model lifecycle | One-command registry rollback, verified in both directions |
| Quality gates | Decision-path tests for the retraining loop; integration review and merge of teammates' PRs |
| Demo operations | Seven one-click GitHub Actions operations (inject drift, run loop, rollback, reset) |

**Alignment with the MLOps Level 2 diagram:** stages 2 (CI: build, test, package) and 3 (CD: pipeline deployment) are owned end to end. Stage 6 (performance monitoring and trigger) is owned end to end. Stage 4 (automated pipeline) is orchestrated by my retraining script on top of the data and model owners' stages. Stage 5 (model serving) is configured as a registry-driven contract (`MLFLOW_MODEL_URI`); the live switch is pending the recommender adapter.

## 1. Infrastructure and security

The platform runs on one AWS EC2 instance in Sydney (m7i-flex.large: 2 vCPU, 8 GB RAM, 30 GB gp3, 2 GB swap, Ubuntu 24.04) behind an Elastic IP. It was provisioned entirely through the AWS CLI because the managed shell was blocked, and the command history is archived so the environment can be rebuilt. The instance is sized for the full stack (a 1 GB instance cannot hold API, MLflow, Postgres, Prometheus and Grafana together) and costs about USD 0.10 per hour, with an idle-stop policy to protect credits.

Security controls: SSH is key-only with the key stored outside the repository; deployment credentials live in GitHub Secrets; the instance profile can publish CloudWatch metrics and read a single S3 bucket, so the server runs `dvc pull` with no stored credentials; teammates received per-user IAM keys limited to that one bucket; Prometheus is restricted to allow-listed IPs and the Pushgateway is bound to localhost. Runtime secrets (`.env`) are generated on the host and never committed to the public repository.

## 2. Containerisation

A single `docker-compose.yml` defines the whole stack with pinned image versions and a health-checked API. Every environment (CI runner, EC2 reference host) builds from the same definition, which removes "works on my machine" failures. The model and data batch jobs run in two isolated Python virtual environments, because the data and model code pin incompatible `pyarrow` versions.

## 3. Continuous integration

`ci.yml` runs two required status checks on every pull request: `lint-test` (ruff, black, pytest at the repo root and in `data/`) and `docker` (Compose validation plus API image build). `main` is protected, so it changes only through pull requests with green checks. An auto-fix workflow runs ruff and black on every non-main branch and pushes the corrections, so style failures never block teammates.

Running the data tests in a clean runner exposed missing dependencies (`pandera`, `matplotlib`) that were invisible on developer machines; I added them to the CI environment. This is the clean-environment principle in practice.

## 4. Continuous deployment

`deploy.yml` fires on every push to `main`: it connects over SSH, runs `deploy.sh` (`git pull --ff-only`, then `docker compose up -d --build`), and probes `/health`. A concurrency group prevents overlapping deployments. A race condition surfaced where the smoke test ran before the API finished loading the 49,397-recipe catalogue, producing false failures. I replaced the fixed sleep with a bounded retry policy (20 retries, 5-second spacing, retrying on refused connections). The deploy job itself completes in about 30 seconds.

## 5. Monitoring and alerting

Prometheus scrapes the API `/metrics` endpoint, which follows the frozen `tasteos_*` metrics contract. Batch jobs cannot be scraped, so the drift report is bridged through the Pushgateway (`tasteos_drift_status`, `tasteos_drift_max_psi`) by `push_drift.py`. The Grafana dashboard is provisioned from the repository (dashboards as code) with seven panels: request rate, p95 latency, 5xx rate, feedback events, drift status, maximum PSI and last retrain decision. Four Prometheus alert rules cover `ApiDown`, `HighErrorRate`, `HighLatencyP95` and `DataDriftDetected`.

A second, independent layer uses CloudWatch: a per-minute heartbeat metric published by cron, an alarm on three missed datapoints, and an instance status-check alarm, both notifying through SNS email. Fault injection (stopping the API) produced an alert email within about four minutes.

Drift evidence: after injecting a simulated vegan-heavy cohort, maximum PSI rose from 0.0714 (stable) to about 9.60 against warn 0.10 and fail 0.25 thresholds, and the dashboard switched to DRIFT DETECTED.

## 6. Continuous training orchestration and rollback

`retrain.py` is the single entry point of the feedback loop: `dvc repro` -> drift gate (exit code 10 means drift) -> `train` (returns the MLflow run id) -> `evaluate` (exit 0 candidate beats champion, 1 it does not, 2 error) -> decision record. Every outcome (`skipped`, `would_promote`, `rejected`, `error`) is appended to `decisions.jsonl` and published to Prometheus as a gauge. Environment variables and interpreter paths are injected by the script, so the loop runs unattended.

Promotion is deliberately diagnostic: a human-in-the-loop gate agreed with the model owner, so Production changes only through an explicit command. `rollback.py` moves the registry `champion` alias and Production stage to a chosen version and was verified against the live MLflow registry (v1 -> v2 -> v1). Four automated tests cover the skip, would-promote, reject and error paths with simulated components.

On the server the loop trains in about 25 seconds and evaluates in about 10 minutes on roughly 497,000 training interactions.

## 7. Integration ownership

I acted as the integration gatekeeper: I reviewed and merged the app (#11), GenAI modifier (#12) and model (#14) pull requests after checking each for secrets and infrastructure changes, resolved a merge conflict on the model branch, and pulled data-v2 and the raw datasets onto the server through DVC. I provisioned the Gemini API key directly on the server (never in the repository), wired the modifier backend, and diagnosed a provider-side model retirement (HTTP 404) with a direct API probe, then coordinated the migration to `gemini-3.5-flash-lite`. The live app now returns AI rewrites with token and cost telemetry.

## 8. Demo operations

A `Demo actions` workflow exposes seven one-click operations from the GitHub Actions tab (`inject_drift`, `publish_drift`, `start_loop`, `loop_status`, `simulate_promote_v2`, `rollback_to_v1`, `reset`). They run a single audited script on the server, which reduces human error during the live demonstration. A step-by-step runbook accompanies it.

## 9. Scope boundaries

Promotion stays diagnostic by design. The recommender runs on the mock backend until the adapter for the registered model is integrated. Image vulnerability scanning was cut first, per the agreed scope-cut order. The MLflow port was opened temporarily so the model owner could upload artifacts and is closed after the demo, followed by teardown of the instance, Elastic IP, bucket and IAM users to stop all cost.
