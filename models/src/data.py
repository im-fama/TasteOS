
import pandas as pd


REQUIRED_RECIPE_COLUMNS = {
    "recipe_id",
    "name",
    "ingredients",
    "tags",
}

REQUIRED_INTERACTION_COLUMNS = {
    "user_id",
    "recipe_id",
    "date",
    "rating",
}


def load_data(config):

    recipes_path = config["data"]["recipes_path"]
    interactions_path = config["data"]["interactions_path"]

    recipes = pd.read_parquet(recipes_path)
    interactions = pd.read_parquet(interactions_path)

    missing_recipes = (
        REQUIRED_RECIPE_COLUMNS - set(recipes.columns)
    )

    missing_interactions = (
        REQUIRED_INTERACTION_COLUMNS - set(interactions.columns)
    )

    if missing_recipes or missing_interactions:
        raise ValueError(
            f"Missing recipe columns: {missing_recipes}; "
            f"Missing interaction columns: {missing_interactions}"
        )

    if recipes["recipe_id"].duplicated().any():
        raise ValueError("Duplicate recipe IDs detected.")

    if not interactions["recipe_id"].isin(
        recipes["recipe_id"]
    ).all():
        raise ValueError(
            "Interactions contain unknown recipe IDs."
        )

    interactions["date"] = pd.to_datetime(
        interactions["date"],
        errors="raise"
    )

    interactions["rating"] = pd.to_numeric(
        interactions["rating"],
        errors="coerce"
    )

    return recipes, interactions


def prepare_positive_interactions(
    interactions,
    minimum_rating=4.0
):

    rated = interactions.dropna(
        subset=["rating"]
    ).copy()

    positive = rated[
        rated["rating"] >= minimum_rating
    ].copy()

    return positive
