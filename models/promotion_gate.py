
import argparse
import json
from pathlib import Path

from mlflow.tracking import MlflowClient


def evaluate_candidate(
    summary_path="models/artifacts/evaluation_summary.json",
    model_name="tasteos-recommender",
):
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

    champion_ndcg = champion_run.data.metrics.get(
        "ndcg_at_10"
    )

    decision = {
        "candidate_model": candidate_name,
        "candidate_ndcg": candidate_ndcg,
        "candidate_partition": summary.get(
            "evaluation_partition"
        ),
        "champion_version": champion.version,
        "champion_ndcg": champion_ndcg,
        "champion_partition": "test",
        "decision": "REVIEW_REQUIRED",
        "reason": (
            "Candidate and champion metrics are from "
            "different evaluation partitions. "
            "Automatic promotion is not permitted."
        ),
        "automatic_promotion": False
    }

    output = Path(
        "models/artifacts/promotion_decision.json"
    )

    output.parent.mkdir(
        parents=True,
        exist_ok=True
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

    evaluate_candidate(
        summary_path=args.summary
    )
