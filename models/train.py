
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
from models.src.popularity import PopularityRecommender
from models.src.content import ContentRecommender
from models.src.collaborative import CollaborativeRecommender
from models.src.hybrid import HybridRecommender


def train_pipeline(config_path):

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

    pop_model = PopularityRecommender().fit(train)

    content_model = ContentRecommender(
        max_features=config["content"]["max_features"],
        min_df=config["content"]["min_df"]
    ).fit(recipes, train)

    cf_model = CollaborativeRecommender(
        n_factors=config["collaborative"]["n_factors"],
        random_state=config["data"]["random_seed"]
    ).fit(train)

    hybrid_model = HybridRecommender(
        popularity=pop_model,
        content=content_model,
        collaborative=cf_model,
        weights=(0.70, 0.25, 0.05)
    )

    output_dir = Path("models/artifacts")
    output_dir.mkdir(parents=True, exist_ok=True)

    models = {
        "popularity": pop_model,
        "content": content_model,
        "collaborative": cf_model,
        "hybrid": hybrid_model
    }

    for name, model in models.items():
        joblib.dump(
            model,
            output_dir / f"{name}.joblib",
            compress=3
        )

    summary = {
        "status": "training_complete",
        "recipes": len(recipes),
        "training_interactions": len(train),
        "validation_interactions": len(validation),
        "test_interactions": len(test),
        "models": list(models.keys())
    }

    (output_dir / "training_summary.json").write_text(
        json.dumps(summary, indent=2)
    )

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--config",
        default="models/configs/model.yaml"
    )

    args = parser.parse_args()

    train_pipeline(args.config)
