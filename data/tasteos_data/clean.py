"""Stage 2: clean the subset and write the processed, schema-checked data-v1 files.

Input  : interim/recipes_subset.csv, interim/interactions_subset.csv
Output : processed/recipes.parquet, processed/interactions.parquet,
         processed/sample/*.parquet, processed/stats.json

Run from the data/ folder:  python -m tasteos_data.clean
"""

from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import schema
from .config import load_params
from .normalize import normalize_list
from .tagger import FLAG_COLUMNS, allergens, tag_recipe

NUTRITION_COLS = [
    "calories",
    "total_fat_pdv",
    "sugar_pdv",
    "sodium_pdv",
    "protein_pdv",
    "saturated_fat_pdv",
    "carbs_pdv",
]

CUISINES = [
    "italian",
    "mexican",
    "indian",
    "pakistani",
    "chinese",
    "japanese",
    "thai",
    "korean",
    "vietnamese",
    "middle-eastern",
    "greek",
    "french",
    "spanish",
    "german",
    "moroccan",
    "caribbean",
    "southern-united-states",
    "tex-mex",
    "american",
    "asian",
    "european",
    "african",
    "south-american",
]
COURSES = [
    "main-dish",
    "side-dishes",
    "appetizers",
    "desserts",
    "breakfast",
    "lunch",
    "soups-stews",
    "salads",
    "beverages",
    "breads",
    "snacks",
    "sauces",
]


def parse_list(value) -> list | None:
    """Parse a Food.com list literal like "['a', 'b']"; None if unparseable."""
    if isinstance(value, list):
        return value
    if not isinstance(value, str):
        return None
    try:
        out = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return None
    return list(out) if isinstance(out, (list, tuple)) else None


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def first_match(tags: list[str], vocab: list[str]) -> str:
    tagset = set(tags)
    for v in vocab:
        if v in tagset:
            return v
    return "other"


def clean_recipes(df: pd.DataFrame, p: dict, drops: dict) -> pd.DataFrame:
    def drop(mask: pd.Series, rule: str) -> pd.DataFrame:
        drops[f"recipes:{rule}"] = int(mask.sum())
        return df[~mask]

    df = df.rename(columns={"id": "recipe_id"}).copy()
    df = drop(df["recipe_id"].duplicated(), "duplicate_id")
    df = drop(df["name"].isna() | (df["name"].astype(str).str.strip() == ""), "missing_name")

    for col in ["tags", "steps", "ingredients", "nutrition"]:
        df[col] = df[col].map(parse_list)
    df = drop(
        df[["tags", "steps", "ingredients", "nutrition"]].isna().any(axis=1),
        "unparseable_list",
    )
    df = drop(df["nutrition"].map(len) != 7, "bad_nutrition_length")

    df["name"] = df["name"].map(norm_text)
    df["description"] = (
        df["description"].fillna("").map(lambda s: re.sub(r"\s+", " ", str(s)).strip())
    )
    df["ingredients"] = df["ingredients"].map(
        lambda xs: [norm_text(x) for x in xs if str(x).strip()]
    )
    df["steps"] = df["steps"].map(
        lambda xs: [re.sub(r"\s+", " ", str(x)).strip() for x in xs if str(x).strip()]
    )
    df["tags"] = df["tags"].map(lambda xs: [norm_text(x) for x in xs if str(x).strip()])
    df["n_ingredients"] = df["ingredients"].map(len)
    df["n_steps"] = df["steps"].map(len)

    df = drop(
        (df["n_ingredients"] < p["min_ingredients"]) | (df["n_ingredients"] > p["max_ingredients"]),
        "ingredient_count_out_of_range",
    )
    df = drop(df["n_steps"] < p["min_steps"], "too_few_steps")
    df = drop(
        df["minutes"].isna() | (df["minutes"] < 1) | (df["minutes"] > p["max_minutes"]),
        "minutes_out_of_range",
    )

    nut = pd.DataFrame(df["nutrition"].tolist(), columns=NUTRITION_COLS, index=df.index).astype(
        float
    )
    df = df.join(nut)
    df = drop(
        (df["calories"] > p["max_calories"])
        | (df[NUTRITION_COLS[1:]] > p["max_pdv"]).any(axis=1)
        | (df[NUTRITION_COLS] < 0).any(axis=1)
        | df[NUTRITION_COLS].isna().any(axis=1),
        "nutrition_outlier",
    )

    df["submitted"] = pd.to_datetime(df["submitted"], errors="coerce")
    df = drop(df["submitted"].isna(), "bad_submitted_date")

    df["cuisine"] = df["tags"].map(lambda t: first_match(t, CUISINES))
    df["course"] = df["tags"].map(lambda t: first_match(t, COURSES))
    flags = pd.DataFrame(df["ingredients"].map(tag_recipe).tolist(), index=df.index)
    df = df.join(flags[FLAG_COLUMNS])
    df["ingredients_norm"] = df["ingredients"].map(normalize_list)
    df["allergens"] = df["ingredients"].map(allergens)

    df["recipe_id"] = df["recipe_id"].astype("int64")
    df["contributor_id"] = df["contributor_id"].astype("int64")
    df["minutes"] = df["minutes"].astype("int64")
    df["n_ingredients"] = df["n_ingredients"].astype("int64")
    df["n_steps"] = df["n_steps"].astype("int64")
    return df.reset_index(drop=True)


def clean_interactions(df: pd.DataFrame, recipe_ids: set, drops: dict) -> pd.DataFrame:
    def drop(mask: pd.Series, rule: str) -> pd.DataFrame:
        drops[f"interactions:{rule}"] = int(mask.sum())
        return df[~mask]

    df = df.copy()
    df = drop(df["user_id"].isna() | df["recipe_id"].isna(), "missing_ids")
    df = drop(~df["recipe_id"].isin(recipe_ids), "recipe_not_in_clean_set")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = drop(df["date"].isna(), "bad_date")
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    df = drop(df["rating"].isna() | ~df["rating"].between(0, 5), "bad_rating")
    # Raw rating 0 means "reviewed without stars", not a 0-star rating.
    df["rating"] = df["rating"].replace(0, np.nan).astype(float)
    # Keep the latest interaction per (user, recipe).
    before = len(df)
    df = df.sort_values("date").drop_duplicates(["user_id", "recipe_id"], keep="last")
    drops["interactions:duplicate_user_recipe"] = before - len(df)
    df["review"] = df["review"].fillna("").astype(str)
    df["user_id"] = df["user_id"].astype("int64")
    df["recipe_id"] = df["recipe_id"].astype("int64")
    cols = [c.name for c in schema.INTERACTIONS]
    return df.sort_values(["recipe_id", "date", "user_id"])[cols].reset_index(drop=True)


def add_rating_summary(recipes: pd.DataFrame, interactions: pd.DataFrame) -> pd.DataFrame:
    g = interactions.dropna(subset=["rating"]).groupby("recipe_id")["rating"]
    summary = pd.DataFrame({"n_ratings": g.size(), "avg_rating": g.mean()})
    recipes = recipes.merge(summary, left_on="recipe_id", right_index=True, how="left")
    recipes["n_ratings"] = recipes["n_ratings"].fillna(0).astype("int64")
    recipes["avg_rating"] = recipes["avg_rating"].astype(float)
    return recipes


def main(argv: list[str] | None = None) -> dict:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--in-dir", default="interim")
    ap.add_argument("--out-dir", default="processed")
    args = ap.parse_args(argv)
    p = load_params()["clean"]
    src, out = Path(args.in_dir), Path(args.out_dir)
    (out / "sample").mkdir(parents=True, exist_ok=True)

    drops: dict[str, int] = {}
    raw_r = pd.read_csv(src / "recipes_subset.csv")
    raw_i = pd.read_csv(src / "interactions_subset.csv")
    recipes = clean_recipes(raw_r, p, drops)
    interactions = clean_interactions(raw_i, set(recipes["recipe_id"]), drops)
    recipes = add_rating_summary(recipes, interactions)
    recipes = recipes[[c.name for c in schema.RECIPES]]

    schema.validate(recipes, "recipes")
    schema.validate(interactions, "interactions")

    recipes.to_parquet(out / "recipes.parquet", index=False)
    interactions.to_parquet(out / "interactions.parquet", index=False)

    n = min(p["sample_size"], len(recipes))
    sample_r = (
        recipes.sample(n=n, random_state=p["seed"]).sort_values("recipe_id").reset_index(drop=True)
    )
    sample_i = interactions[interactions["recipe_id"].isin(set(sample_r["recipe_id"]))].reset_index(
        drop=True
    )
    sample_r.to_parquet(out / "sample" / "recipes_sample.parquet", index=False)
    sample_i.to_parquet(out / "sample" / "interactions_sample.parquet", index=False)

    stats = {
        "schema_version": schema.SCHEMA_VERSION,
        "recipes": len(recipes),
        "interactions": len(interactions),
        "users": int(interactions["user_id"].nunique()),
        "rated_interactions": int(interactions["rating"].notna().sum()),
        "mean_rating": (
            round(float(interactions["rating"].mean()), 3) if len(interactions) else None
        ),
        "rows_dropped": drops,
        "diet_flag_rate": {c: round(float(recipes[c].mean()), 3) for c in FLAG_COLUMNS},
        "top_cuisines": recipes["cuisine"].value_counts().head(10).to_dict(),
    }
    (out / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))
    return stats


if __name__ == "__main__":
    main()
