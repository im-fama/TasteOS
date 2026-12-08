"""Stage 1: select the TasteOS subset from the raw Food.com dump.

Input  : raw/RAW_recipes.csv, raw/RAW_interactions.csv
         (Kaggle: shuyangli94/food-com-recipes-and-user-interactions)
Output : interim/recipes_subset.csv, interim/interactions_subset.csv

Subset rule: the `n_recipes` recipes with the most interactions (ties broken by
lower recipe id). Keeping the most-reviewed recipes gives B's collaborative
filtering enough signal, and the rule is deterministic, so every run gives the
same data-v1.

Run from the data/ folder:  python -m tasteos_data.ingest
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .config import load_params

RAW_RECIPE_COLS = [
    "name",
    "id",
    "minutes",
    "contributor_id",
    "submitted",
    "tags",
    "nutrition",
    "n_steps",
    "steps",
    "description",
    "ingredients",
    "n_ingredients",
]
RAW_INTERACTION_COLS = ["user_id", "recipe_id", "date", "rating", "review"]


def check_raw_columns(df: pd.DataFrame, expected: list[str], name: str) -> None:
    missing = [c for c in expected if c not in df.columns]
    if missing:
        raise ValueError(f"{name} is missing columns {missing}. Is this the Food.com RAW file?")


def select_subset(
    recipes: pd.DataFrame, interactions: pd.DataFrame, n_recipes: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    counts = interactions.groupby("recipe_id").size().rename("n_interactions")
    ranked = (
        recipes[["id"]]
        .merge(counts, left_on="id", right_index=True, how="left")
        .fillna({"n_interactions": 0})
        .sort_values(["n_interactions", "id"], ascending=[False, True])
    )
    keep = set(ranked["id"].head(n_recipes))
    rec_sub = recipes[recipes["id"].isin(keep)].sort_values("id").reset_index(drop=True)
    int_sub = interactions[interactions["recipe_id"].isin(keep)].reset_index(drop=True)
    return rec_sub, int_sub


def main(argv: list[str] | None = None) -> dict:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--raw-dir", default="raw")
    p.add_argument("--out-dir", default="interim")
    p.add_argument(
        "--n-recipes",
        type=int,
        default=None,
        help="override params.yaml ingest.n_recipes",
    )
    args = p.parse_args(argv)
    params = load_params()["ingest"]
    n = args.n_recipes or params["n_recipes"]

    raw, out = Path(args.raw_dir), Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    recipes = pd.read_csv(raw / "RAW_recipes.csv")
    interactions = pd.read_csv(raw / "RAW_interactions.csv")
    check_raw_columns(recipes, RAW_RECIPE_COLS, "RAW_recipes.csv")
    check_raw_columns(interactions, RAW_INTERACTION_COLS, "RAW_interactions.csv")

    rec_sub, int_sub = select_subset(recipes, interactions, n)
    rec_sub.to_csv(out / "recipes_subset.csv", index=False)
    int_sub.to_csv(out / "interactions_subset.csv", index=False)

    stats = {
        "raw_recipes": len(recipes),
        "raw_interactions": len(interactions),
        "subset_recipes": len(rec_sub),
        "subset_interactions": len(int_sub),
        "n_recipes_param": n,
    }
    (out / "ingest_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))
    return stats


if __name__ == "__main__":
    main()
