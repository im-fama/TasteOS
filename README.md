# TasteOS

Recipe recommendations for taste, diet and pantry, plus recipe rewriting (vegan, allergen swaps).
MLOps course project, Level 2: CI/CD pipeline automation.

## Run everything locally
```bash
cp .env.example .env        # edit passwords; never commit .env (repo is PUBLIC)
docker compose up -d --build
```
| Service | URL |
|---|---|
| API (stub) | http://localhost:8000/docs |
| MLflow | http://localhost:5000 |
| Prometheus | http://localhost:9090 |
| Grafana (user admin) | http://localhost:3000 |

## Folders and owners
| Folder | Owner |
|---|---|
| data/ | A - Data & Pipeline |
| models/ | B - Recommendation models |
| genai/ | C - Recipe modification |
| app/ | D - Application |
| infra/, .github/ | E - Platform & MLOps |
| contracts/ | frozen interfaces, change by PR only |

## Team rules
1. Pull requests only, one reviewer from the consuming role. CI must be green.
2. If it does not run in CI or in `docker compose`, the repo is broken, not the person. Fix repo/docs first, then discuss.
3. Stubs first: every contract ships a working fake so nobody waits.
4. No secrets in git. Use `.env` locally and GitHub Secrets in CI.

## Dev setup
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pre-commit install
pytest -q
```

## Deploy (E)
See `infra/ec2/setup.sh` (one-time server setup) and `.github/workflows/deploy.yml` (push to main).
