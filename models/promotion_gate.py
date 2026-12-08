
import json
import argparse
from pathlib import Path

import mlflow
from mlflow.tracking import MlflowClient


def evaluate_candidate(
    summary_path="models/artifacts/evaluation_summary.json",
    model_name="tasteos-recommender",
    minimum_ndcg=0.0
):
    mlflow.set_tracking_uri(
        "http://13.238.45.11:5000"
    )

    client = MlflowClient()

    summary = json.loads(
        Path(summary_path).read_text()
    )

    candidate_name = summary["selected_model"]

    candidate_ndcg = summary["metrics"][
        candidate_name
    ]["ndcg_at_10"]

    champion = client.get_model_version_by_alias(
        model_name,
        "champion"
    )

    champion_run = client.get_run(
        champion.run_id
    )

    champion_ndcg = champion_run.data.metrics[
        "ndcg_at_10"
    ]

    passed = (
        candidate_ndcg >= minimum_ndcg
        and candidate_ndcg >= champion_ndcg
    )

    decision = {
        "candidate_model": candidate_name,
        "candidate_ndcg": candidate_ndcg,
        "champion_version": champion.version,
        "champion_ndcg": champion_ndcg,
        "decision": "PROMOTE" if passed else "REJECT",
        "note": "Ranking gate only. Safety and deployment checks remain mandatory."
    }

    output = Path(
        "models/artifacts/promotion_decision.json"
    )

    output.write_text(
        json.dumps(decision, indent=2)
    )

    print(json.dumps(decision, indent=2))

    return decision


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--summary",
        default="models/artifacts/evaluation_summary.json"
    )
    args = parser.parse_args()

    evaluate_candidate(summary_path=args.summary)
