
import argparse
import json
import os
import sys
from pathlib import Path

import joblib
import mlflow
import yaml
from mlflow.artifacts import download_artifacts
from mlflow.tracking import MlflowClient

from models.src.data import load_data, prepare_positive_interactions
from models.src.metrics import evaluate_recommender
from models.src.split import chronological_split


def evaluate_pipeline(config_path, run_id):

    with open(config_path) as f:
        config = yaml.safe_load(f)

    tracking_env = config["registry"]["tracking_uri_env"]
    tracking_uri = os.environ.get(tracking_env)

    if not tracking_uri:
        raise RuntimeError(
            f"Missing environment variable: {tracking_env}"
        )

    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient()

    # Verify candidate run
    run = client.get_run(run_id)

    if run.info.status != "FINISHED":
        raise RuntimeError(
            f"Candidate run is not FINISHED: {run.info.status}"
        )

    # Download candidate artifacts using direct artifact URI
    artifact_uri = (
        run.info.artifact_uri.rstrip("/")
        + "/candidate_artifacts"
    )

    candidate_dir = Path(
        download_artifacts(artifact_uri=artifact_uri)
    )

    # Load candidate models
    model_names = [
        "popularity",
        "content",
        "collaborative",
        "hybrid"
    ]

    models = {}

    for name in model_names:
        model_path = candidate_dir / f"{name}.joblib"

        if not model_path.exists():
            raise RuntimeError(
                f"Missing candidate artifact: {model_path.name}"
            )

        models[name] = joblib.load(model_path)

    # Load evaluation data
    recipes, interactions = load_data(config)

    positive = prepare_positive_interactions(
        interactions,
        config["data"]["positive_rating_threshold"]
    )

    _, validation, _ = chronological_split(
        positive,
        config["data"]["minimum_positive_interactions"]
    )

    truth = (
        validation.groupby("user_id")["recipe_id"]
        .apply(set)
        .to_dict()
    )

    # Evaluate candidate models
    results = {}

    for name, model in models.items():

        print(f"Evaluating {name}...", flush=True)

        results[name] = evaluate_recommender(
            model.recommend,
            truth,
            catalogue_size=len(recipes),
            k=config["evaluation"]["k"]
        )

    selected_model = max(
        results,
        key=lambda name: results[name]["ndcg_at_10"]
    )

    # Retrieve current champion
    champion = client.get_model_version_by_alias(
        config["registry"]["model_name"],
        config["registry"]["champion_alias"]
    )

    # Current champion lacks verified evaluation-window
    # and training-exclusion evidence.
    # Therefore automatic approval is blocked.
    decision = {
        "candidate_run_id": run_id,
        "candidate_model": selected_model,
        "candidate_metrics": results[selected_model],
        "all_candidate_metrics": results,
        "champion_version": champion.version,
        "decision": "REVIEW_REQUIRED",
        "exit_code": 2,
        "automatic_promotion": False,
        "reason": (
            "Champion training cutoff and evaluation-window "
            "comparability have not been verified."
        )
    }

    output_dir = (
        Path("models/artifacts/candidates") / run_id
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "evaluation_summary.json"

    output_path.write_text(
        json.dumps(decision, indent=2)
    )

    # Log candidate metrics to its MLflow run
    for metric, value in results[selected_model].items():
        client.log_metric(
            run_id,
            f"candidate_{metric}",
            float(value)
        )

    client.log_artifact(
        run_id,
        str(output_path),
        artifact_path="evaluation"
    )

    print(json.dumps(decision, indent=2))

    return decision["exit_code"]


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--config",
        default="models/configs/model.yaml"
    )

    parser.add_argument(
        "--run-id",
        required=True
    )

    args = parser.parse_args()

    try:
        return evaluate_pipeline(
            args.config,
            args.run_id
        )

    except Exception as exc:
        print(
            json.dumps({
                "decision": "ERROR",
                "exit_code": 2,
                "error": str(exc)
            }),
            file=sys.stderr
        )

        return 2


if __name__ == "__main__":
    sys.exit(main())
