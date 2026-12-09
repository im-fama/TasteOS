"""Stage: extra recipe sources -> processed/catalogue_extra.parquet. Owner: A.

Sources (both optional; a missing file is skipped with a warning):
  raw/external/IndianFoodDatasetCSV.csv  Archana's Kitchen, ~6,800 recipes, CC BY 4.0
  raw/external/themealdb_meals.json      TheMealDB API, ~300 meals, 25+ cuisines

These recipes have no user ratings, so they are content-only (cold-start)
items: B can use them for content-based recommendations, C for modification.
Each ingredient string ("2 cups chopped onion") goes through normalize.py, then
the same diet and allergen rules as Food.com.

Also writes reports/tagger_crosscheck.json: the Indian dataset carries its own
diet label (Vegetarian / Non Vegeterian / Vegan / Eggetarian ...), so we can
measure how often our vegetarian flag agrees with an independent label.

Usage (from data/):  python -m tasteos_data.external
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import schema
from .config import load_params
from .normalize import normalize_list
from .tagger import FLAG_COLUMNS, allergens, tag_recipe

INDIAN_ID_OFFSET = 900_000_000
MEALDB_ID_OFFSET = 910_000_000

COURSE_MAP = [  # (substring in source label, Food.com course)
    ("dessert", "desserts"),
    ("sweet", "desserts"),
    ("side", "side-dishes"),
    ("snack", "snacks"),
    ("appetizer", "appetizers"),
    ("starter", "appetizers"),
    ("breakfast", "breakfast"),
    ("brunch", "breakfast"),
    ("lunch", "main-dish"),
    ("dinner", "main-dish"),
    ("main", "main-dish"),
    ("soup", "soups-stews"),
    ("salad", "salads"),
    ("drink", "beverages"),
    ("beverage", "beverages"),
    ("bread", "breads"),
]


def map_course(label) -> str:
    text = str(label or "").lower()
    for key, course in COURSE_MAP:
        if key in text:
            return course
    return "other"


def slug(label) -> str:
    s = re.sub(r"\b(recipes?|cuisine)\b", "", str(label or "").lower())
    s = re.sub(r"[^a-z]+", "-", s).strip("-")
    return s or "other"


def _finish(df: pd.DataFrame) -> pd.DataFrame:
    df["ingredients"] = df["ingredients_raw"].map(normalize_list)
    df["n_ingredients"] = df["ingredients"].map(len).astype("int64")
    df = df[df["n_ingredients"] >= 2]
    flags = pd.DataFrame(df["ingredients"].map(tag_recipe).tolist(), index=df.index)
    df = df.join(flags[FLAG_COLUMNS])
    df["allergens"] = df["ingredients"].map(allergens)
    return df


def load_indian(path: Path) -> pd.DataFrame:
    raw = pd.read_csv(path)

    def col(*names):
        return next((raw[n] for n in names if n in raw.columns), pd.Series([None] * len(raw)))

    df = pd.DataFrame(
        {
            "recipe_id": (
                INDIAN_ID_OFFSET
                + pd.to_numeric(col("Srno", "srno", "id"), errors="coerce")
                .fillna(pd.Series(np.arange(len(raw))))
                .astype("int64")
            ),
            "source": "indian_food",
            "name": (
                col("TranslatedRecipeName", "RecipeName", "name")
                .astype(str)
                .str.strip()
                .str.lower()
            ),
            "cuisine": col("Cuisine", "cuisine").map(slug),
            "course": col("Course", "course").map(map_course),
            "minutes": (
                pd.to_numeric(col("TotalTimeInMins", "total_time"), errors="coerce").astype(float)
            ),
            "ingredients_raw": (
                col("TranslatedIngredients", "Ingredients", "ingredients")
                .fillna("")
                .astype(str)
                .map(lambda s: [x.strip() for x in s.split(",") if x.strip()])
            ),
            "instructions": (
                col("TranslatedInstructions", "Instructions", "instructions").fillna("").astype(str)
            ),
            "source_diet_label": col("Diet", "diet").fillna("").astype(str),
            "url": col("URL", "url").fillna("").astype(str),
        }
    )
    df = df.drop_duplicates("recipe_id")
    return _finish(df)


def load_mealdb(path: Path) -> pd.DataFrame:
    meals = json.loads(path.read_text(encoding="utf-8"))["meals"]
    rows = []
    for m in meals:
        ings = []
        for i in range(1, 21):
            ing, measure = (m.get(f"strIngredient{i}") or "").strip(), (
                m.get(f"strMeasure{i}") or ""
            ).strip()
            if ing:
                ings.append(f"{measure} {ing}".strip())
        cat = m.get("strCategory") or ""
        rows.append(
            {
                "recipe_id": MEALDB_ID_OFFSET + int(m["idMeal"]),
                "source": "themealdb",
                "name": str(m.get("strMeal", "")).strip().lower(),
                "cuisine": slug(m.get("strArea")),
                "course": (map_course(cat) if map_course(cat) != "other" else "main-dish"),
                "minutes": float("nan"),
                "ingredients_raw": ings,
                "instructions": str(m.get("strInstructions") or ""),
                "source_diet_label": cat if cat in ("Vegan", "Vegetarian") else "",
                "url": str(m.get("strSource") or ""),
            }
        )
    return _finish(pd.DataFrame(rows))


def crosscheck(df: pd.DataFrame) -> dict:
    """Our is_vegetarian flag vs the Indian dataset's own diet label."""
    ind = df[(df["source"] == "indian_food") & (df["source_diet_label"] != "")].copy()
    lab = ind["source_diet_label"].str.lower()
    non_veg = lab.str.contains("non veg")
    veg = ~non_veg & lab.str.contains("vegetarian|vegan|eggetarian|sattvic|jain")
    ind = ind[non_veg | veg]
    truth = veg[ind.index]
    pred = ind["is_vegetarian"]
    n = len(ind)
    if n == 0:
        return {"n": 0, "note": "no Indian recipes with a usable diet label"}
    tp = int((pred & truth).sum())
    tn = int((~pred & ~truth).sum())
    fp = int((pred & ~truth).sum())
    fn = int((~pred & truth).sum())
    return {
        "flag": "is_vegetarian",
        "reference": "Indian Food dataset 'Diet' column",
        "n": n,
        "accuracy": round((tp + tn) / n, 4),
        "precision_vegetarian": round(tp / (tp + fp), 4) if tp + fp else None,
        "recall_vegetarian": round(tp / (tp + fn), 4) if tp + fn else None,
        "confusion": {
            "veg_called_veg": tp,
            "nonveg_called_nonveg": tn,
            "nonveg_called_veg (unsafe)": fp,
            "veg_called_nonveg (over-cautious)": fn,
        },
        "unsafe_examples": ind[pred & ~truth]["name"].head(10).tolist(),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--external-dir", default="raw/external")
    ap.add_argument("--out-dir", default="processed")
    ap.add_argument("--report-dir", default="reports")
    a = ap.parse_args(argv)
    p = load_params()["external"]
    ext, out, rep = Path(a.external_dir), Path(a.out_dir), Path(a.report_dir)
    out.mkdir(parents=True, exist_ok=True)
    rep.mkdir(parents=True, exist_ok=True)

    parts, sources = [], {}
    for name, fname, loader in (
        ("indian_food", "IndianFoodDatasetCSV.csv", load_indian),
        ("themealdb", "themealdb_meals.json", load_mealdb),
    ):
        f = ext / fname
        if not f.exists():
            print(
                f"WARNING: {f} not found, skipping {name}. Run: python -m"
                f" tasteos_data.fetch {name.split('_')[0]}"
            )
            sources[name] = {"status": "missing", "rows": 0}
            continue
        df = loader(f)
        ok = len(df) >= p["min_rows"][name]
        sources[name] = {
            "status": "ok" if ok else "too_few_rows",
            "rows": len(df),
            "min_rows": p["min_rows"][name],
        }
        parts.append(df)

    cols = [c.name for c in schema.CATALOGUE_EXTRA]
    cat = (
        pd.concat(parts, ignore_index=True)[cols]
        if parts
        else pd.DataFrame({c: pd.Series(dtype=object) for c in cols})
    )
    if len(cat):
        cat["minutes"] = cat["minutes"].astype(float)
        cat["recipe_id"] = cat["recipe_id"].astype("int64")
        cat["n_ingredients"] = cat["n_ingredients"].astype("int64")
        for f in schema.TABLES["catalogue_extra"]:
            if f.dtype == "bool":
                cat[f.name] = cat[f.name].astype(bool)
        schema.validate(cat, "catalogue_extra")
    cat.to_parquet(out / "catalogue_extra.parquet", index=False)

    report = {
        "sources": sources,
        "rows": len(cat),
        "cuisines": (cat["cuisine"].value_counts().head(15).to_dict() if len(cat) else {}),
        "passed": all(s["status"] in ("ok", "missing") for s in sources.values()),
    }
    (rep / "external_ingest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (rep / "tagger_crosscheck.json").write_text(
        json.dumps(crosscheck(cat) if len(cat) else {"n": 0}, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
