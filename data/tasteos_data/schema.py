"""Processed data schema for TasteOS (data-v1). Single source of truth.

`python -m tasteos_data.schema --markdown > ../contracts/data_schema.md` regenerates
the published contract. `validate(df, TABLE)` is called by clean.py before writing,
so a file that breaks the contract is never written.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

import pandas as pd

from .tagger import DIETS

SCHEMA_VERSION = "data-v1"


@dataclass(frozen=True)
class Col:
    name: str
    dtype: str  # pandas dtype family: int, float, str, bool, datetime, list[str], category
    nullable: bool
    description: str
    min: float | None = None
    max: float | None = None


RECIPES: list[Col] = [
    Col("recipe_id", "int", False, "Food.com recipe id. Primary key, unique."),
    Col("name", "str", False, "Recipe name, lower-case, whitespace collapsed."),
    Col("description", "str", True, "Author description. Empty string if missing."),
    Col("minutes", "int", False, "Total time in minutes.", 1, None),
    Col("submitted", "datetime", False, "Date the recipe was posted."),
    Col("contributor_id", "int", False, "Food.com user id of the author."),
    Col("tags", "list[str]", False, "Food.com tags, e.g. ['vegan', '30-minutes-or-less']."),
    Col("ingredients", "list[str]", False, "Normalised ingredient names, lower-case."),
    Col("n_ingredients", "int", False, "len(ingredients).", 1, None),
    Col("steps", "list[str]", False, "Cooking steps in order."),
    Col("n_steps", "int", False, "len(steps).", 1, None),
    Col("calories", "float", False, "Calories per serving.", 0, None),
    Col("total_fat_pdv", "float", False, "Total fat, % daily value.", 0, None),
    Col("sugar_pdv", "float", False, "Sugar, % daily value.", 0, None),
    Col("sodium_pdv", "float", False, "Sodium, % daily value.", 0, None),
    Col("protein_pdv", "float", False, "Protein, % daily value.", 0, None),
    Col("saturated_fat_pdv", "float", False, "Saturated fat, % daily value.", 0, None),
    Col("carbs_pdv", "float", False, "Carbohydrates, % daily value.", 0, None),
    Col("cuisine", "str", False, "First cuisine tag found, else 'other'."),
    Col("course", "str", False, "First course tag found, else 'other'."),
    *[
        Col(
            f"is_{d}",
            "bool",
            False,
            f"True if no ingredient breaks the {d.replace('_', '-')} rule (tagger.py).",
        )
        for d in DIETS
    ],
    Col("n_ratings", "int", False, "Number of 1-5 ratings in the interactions subset.", 0, None),
    Col("avg_rating", "float", True, "Mean 1-5 rating. Null if no ratings.", 1, 5),
]

INTERACTIONS: list[Col] = [
    Col("user_id", "int", False, "Food.com user id."),
    Col("recipe_id", "int", False, "Foreign key to recipes.recipe_id."),
    Col("date", "datetime", False, "Date of the review."),
    Col(
        "rating",
        "float",
        True,
        "1-5 stars. Null when the user left a review with no stars (raw rating 0).",
        1,
        5,
    ),
    Col("review", "str", True, "Review text. Empty string if missing."),
]

TABLES = {"recipes": RECIPES, "interactions": INTERACTIONS}


class SchemaError(ValueError):
    pass


def validate(df: pd.DataFrame, table: str) -> None:
    """Raise SchemaError listing every broken rule. Silent on success."""
    cols = TABLES[table]
    errors: list[str] = []
    expected = [c.name for c in cols]
    if list(df.columns) != expected:
        missing = set(expected) - set(df.columns)
        extra = set(df.columns) - set(expected)
        errors.append(
            f"columns differ (missing={sorted(missing)}, extra={sorted(extra)}, or wrong order)"
        )
    for c in cols:
        if c.name not in df.columns:
            continue
        s = df[c.name]
        if not c.nullable and s.isna().any():
            errors.append(f"{c.name}: {int(s.isna().sum())} nulls but column is not nullable")
        nn = s.dropna()
        if c.dtype == "int" and not pd.api.types.is_integer_dtype(s):
            errors.append(f"{c.name}: expected int, got {s.dtype}")
        elif c.dtype == "float" and not pd.api.types.is_float_dtype(s):
            errors.append(f"{c.name}: expected float, got {s.dtype}")
        elif c.dtype == "bool" and not pd.api.types.is_bool_dtype(s):
            errors.append(f"{c.name}: expected bool, got {s.dtype}")
        elif c.dtype == "datetime" and not pd.api.types.is_datetime64_any_dtype(s):
            errors.append(f"{c.name}: expected datetime, got {s.dtype}")
        elif c.dtype == "list[str]" and len(nn) and not nn.map(lambda v: isinstance(v, list)).all():
            errors.append(f"{c.name}: expected list values")
        if c.min is not None and len(nn) and (nn < c.min).any():
            errors.append(f"{c.name}: {int((nn < c.min).sum())} values below {c.min}")
        if c.max is not None and len(nn) and (nn > c.max).any():
            errors.append(f"{c.name}: {int((nn > c.max).sum())} values above {c.max}")
    if table == "recipes" and "recipe_id" in df and df["recipe_id"].duplicated().any():
        errors.append("recipe_id: duplicates found")
    if table == "interactions" and {"user_id", "recipe_id"} <= set(df.columns):
        if df.duplicated(["user_id", "recipe_id"]).any():
            errors.append("interactions: duplicate (user_id, recipe_id) pairs")
    if errors:
        raise SchemaError(f"{table} failed schema {SCHEMA_VERSION}:\n  - " + "\n  - ".join(errors))


def to_markdown() -> str:
    lines = [
        f"# TasteOS processed data schema ({SCHEMA_VERSION})",
        "",
        "> **Branch rule:** do not merge into `main` until the last day. "
        "Push all code to `hafsa/data`.",
        "",
        "Owner: A (Data & Pipeline). Generated from `data/tasteos_data/schema.py`, "
        "do not edit by hand.",
        "Any change to this file needs a PR reviewed by B and C, "
        "and a new data tag (data-v2, ...).",
        "",
        "## Files",
        "",
        "| File | Contents |",
        "|---|---|",
        "| `data/processed/recipes.parquet` | One row per recipe (about 50k). |",
        "| `data/processed/interactions.parquet` | One row per (user, recipe) review, "
        "only for recipes in recipes.parquet. |",
        "| `data/processed/sample/recipes_sample.parquet` | "
        "1,000 recipes for quick local work and unit tests. |",
        "| `data/processed/sample/interactions_sample.parquet` | "
        "Interactions for those 1,000 recipes. |",
        "| `data/processed/stats.json` | Row counts, rows dropped per rule, diet-flag rates. |",
        "| `data/processed/feedback_interactions.parquet` | App ratings in the interactions schema "
        "below (user ids above 10,000,000,000). Training data = interactions + this file. |",
        "| `data/processed/feedback_events.parquet` | Every valid app event (ratings and clicks). "
        "Format: `contracts/feedback_schema.md`. |",
        "",
        "Load with `pd.read_parquet(path)`. List columns come back as numpy arrays; "
        "use `list(x)` if you need a Python list.",
        "",
        "Diet flags come from `tasteos_data.tagger`. "
        "Import that module rather than re-implementing the rules,",
        "so the recommender filters and the GenAI guardrail agree on what 'vegan' means.",
        "",
    ]
    for table, cols in TABLES.items():
        lines += [
            f"## {table}",
            "",
            "| Column | Type | Nullable | Range | Description |",
            "|---|---|---|---|---|",
        ]
        for c in cols:
            rng = (
                ""
                if c.min is None and c.max is None
                else f"{'' if c.min is None else c.min} to {'' if c.max is None else c.max}"
            )
            nullable = "yes" if c.nullable else "no"
            lines.append(f"| `{c.name}` | {c.dtype} | {nullable} | {rng} | {c.description} |")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--markdown", action="store_true")
    a = p.parse_args()
    print(to_markdown())
