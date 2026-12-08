
import argparse
import json
from pathlib import Path

import joblib
import yaml

from models.src.data import (
    load_data,
    prepare_positive_interactions
)
from models.src.split import chronological_split
from models.src.metrics import evaluate_recommender


def evaluate_pipeline(config_path):

    with open(config_path) as f:
        config = yaml.safe_load(f)

    recipes, interactions = load_data(config)

    positive = prepare_positive_interactions(
        interactions,
        config["data"]["positive_rating_threshold"]
    )

    train, validation, test = chronological_split(
        positive,
        config["data"]["minimum_positive_interactions"]
    )

    truth = (
        validation.groupby("user_id")["recipe_id"]
        .apply(set)
        .to_dict()
    )

    artifacts = Path("models/artifacts")

    model_names = [
        "popularity",
        "content",
        "collaborative",
        "hybrid"
    ]

    results = {}

    for name in model_names:

        print(f"Evaluating {name}...", flush=True)

        model = joblib.load(
            artifacts / f"{name}.joblib"
        )

        metrics = evaluate_recommender(
            model.recommend,
            truth,
            catalogue_size=len(recipes),
            k=config["evaluation"]["k"]
        )

        results[name] = metrics

    selected_model = max(
        results,
        key=lambda name: results[name]["ndcg_at_10"]
    )

    output = {
        "status": "evaluation_complete",
        "evaluation_partition": "validation",
        "primary_metric": "ndcg_at_10",
        "selected_model": selected_model,
        "metrics": results
    }

    (artifacts / "evaluation_summary.json").write_text(
        json.dumps(output, indent=2)
    )

    print(json.dumps(output, indent=2))


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--config",
        default="models/configs/model.yaml"
    )

    args = parser.parse_args()

    evaluate_pipeline(args.config)
