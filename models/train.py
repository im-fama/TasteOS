import argparse
import json
import os
from pathlib import Path

import joblib
import mlflow
import pandas as pd
import yaml

from models.src.collaborative import CollaborativeRecommender
from models.src.content import ContentRecommender
from models.src.data import load_data, prepare_positive_interactions
from models.src.hybrid import HybridRecommender
from models.src.popularity import PopularityRecommender
from models.src.split import chronological_split


def train_pipeline(config_path):

    with open(config_path) as f:
        config = yaml.safe_load(f)

    tracking_env = config["registry"]["tracking_uri_env"]
    tracking_uri = os.environ.get(tracking_env)

    if not tracking_uri:
        raise RuntimeError(f"Missing environment variable: {tracking_env}")

    mlflow.set_tracking_uri(tracking_uri)

    mlflow.set_experiment(config["registry"]["experiment_name"])

    recipes, interactions = load_data(config)

    positive = prepare_positive_interactions(
        interactions, config["data"]["positive_rating_threshold"]
    )

    train, validation, test = chronological_split(
        positive, config["data"]["minimum_positive_interactions"]
    )

    feedback_path = Path(
        "data/processed/feedback_interactions.parquet"
    )
    
    feedback_rows_added = 0
    
    if feedback_path.exists():
    
        feedback = pd.read_parquet(feedback_path)
    
        feedback_positives = feedback[
            feedback["rating"]
            >= config["data"]["positive_rating_threshold"]
        ].copy()
    
        feedback_rows_added = len(feedback_positives)
    
        train = pd.concat(
            [train, feedback_positives],
            ignore_index=True
        )
    else:
        print(
            "WARNING: Feedback file not found. "
            "Training on historical interactions only."
        )
    print(
        f"Positive feedback added to training: "
        f"{feedback_rows_added}"
    )

    with mlflow.start_run(run_name="tasteos-automated-training") as run:

        run_id = run.info.run_id

        # Unique candidate directory
        output_dir = Path("models/artifacts/candidates") / run_id

        output_dir.mkdir(parents=True, exist_ok=True)

        # Train models
        pop_model = PopularityRecommender().fit(train)

        content_model = ContentRecommender(
            max_features=config["content"]["max_features"], min_df=config["content"]["min_df"]
        ).fit(recipes, train)

        cf_model = CollaborativeRecommender(
            n_factors=config["collaborative"]["n_factors"],
            random_state=config["data"]["random_seed"],
        ).fit(train)

        weights_config = config["hybrid"]["candidate_weights"][0]

        weights = (weights_config["cf"], weights_config["content"], weights_config["popularity"])

        hybrid_model = HybridRecommender(
            popularity=pop_model, content=content_model, collaborative=cf_model, weights=weights
        )

        models = {
            "popularity": pop_model,
            "content": content_model,
            "collaborative": cf_model,
            "hybrid": hybrid_model,
        }

        # Save candidate artifacts
        for name, model in models.items():

            joblib.dump(model, output_dir / f"{name}.joblib", compress=3)

        summary = {
            "status": "training_complete",
            "mlflow_run_id": run_id,
            "candidate_directory": str(output_dir),
            "recipes": len(recipes),
            "training_interactions": len(train),
            "feedback_training_interactions": feedback_rows_added,
            "validation_interactions": len(validation),
            "test_interactions": len(test),
            "models": list(models.keys()),
        }

        summary_path = output_dir / "training_summary.json"

        summary_path.write_text(json.dumps(summary, indent=2))

        # Log parameters
        mlflow.log_params(
            {
                "algorithm": "TruncatedSVD",
                "latent_factors": config["collaborative"]["n_factors"],
                "positive_threshold": config["data"]["positive_rating_threshold"],
                "minimum_interactions": config["data"]["minimum_positive_interactions"],
                "training_interactions": len(train),
                "feedback_training_interactions": feedback_rows_added,
            }
        )

        # Upload candidate artifacts
        mlflow.log_artifacts(str(output_dir), artifact_path="candidate_artifacts")

    # Save run reference for later evaluation
    latest_path = Path("models/artifacts/latest_candidate.json")

    latest_path.parent.mkdir(parents=True, exist_ok=True)

    latest_path.write_text(json.dumps(summary, indent=2))

    print(json.dumps(summary, indent=2))

    # Last stdout line for E's automation
    print(run_id, flush=True)

    return run_id


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--config", default="models/configs/model.yaml")

    args = parser.parse_args()

    train_pipeline(args.config)
