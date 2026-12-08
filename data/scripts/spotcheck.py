"""Hand spot-check of the diet tagger.

Task: "spot-check 100 by hand and report the accuracy".

Step 1, make the sheet (100 random recipes, stratified across sources):
    python scripts/spotcheck.py make
    -> reports/spotcheck/tagger_spotcheck.csv

Step 2, open it in Excel or Google Sheets. For every row, read the ingredients and
fill the four human_* columns with 1 (fits the diet) or 0 (does not). Leave notes
if unsure. Save as CSV.

Step 3, score it:
    python scripts/spotcheck.py score
    -> reports/spotcheck/tagger_spotcheck_results.json and .md (accuracy per flag, plus
       "unsafe" errors: the tagger said a recipe fits a diet, the human said no)
"""

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

FLAGS = ["is_vegetarian", "is_vegan", "is_gluten_free", "is_halal"]
OUT = Path("reports/spotcheck")
SHEET = OUT / "tagger_spotcheck.csv"


def make(n: int, seed: int) -> None:
    rec = pd.read_parquet(
        "processed/recipes.parquet",
        columns=["recipe_id", "name", "ingredients", *FLAGS, "allergens"],
    )
    rec["source"] = "foodcom"
    parts = [rec]
    extra_f = Path("processed/catalogue_extra.parquet")
    if extra_f.exists():
        ex = pd.read_parquet(
            extra_f,
            columns=[
                "recipe_id",
                "source",
                "name",
                "ingredients_raw",
                *FLAGS,
                "allergens",
            ],
        )
        parts.append(ex.rename(columns={"ingredients_raw": "ingredients"}))
    pool = pd.concat(parts, ignore_index=True)
    quota = {"foodcom": 0.5, "indian_food": 0.3, "themealdb": 0.2}
    present = {s: q for s, q in quota.items() if s in set(pool["source"])}
    total_q = sum(present.values())
    picks = []
    for s, q in present.items():
        sub = pool[pool["source"] == s]
        picks.append(sub.sample(min(len(sub), round(n * q / total_q)), random_state=seed))
    sheet = pd.concat(picks, ignore_index=True)
    out = pd.DataFrame(
        {
            "recipe_id": sheet["recipe_id"],
            "source": sheet["source"],
            "name": sheet["name"],
            "ingredients": sheet["ingredients"].map(lambda xs: "; ".join(map(str, xs))),
            **{f"pred_{f}": sheet[f].astype(int) for f in FLAGS},
            "pred_allergens": sheet["allergens"].map(lambda xs: ", ".join(xs)),
            **{f"human_{f}": "" for f in FLAGS},
            "notes": "",
        }
    )
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(SHEET, index=False)
    print(
        f"wrote {len(out)} rows to {SHEET}. Fill the human_* columns with 1 or 0, then"
        " run: python scripts/spotcheck.py score"
    )


def score() -> None:
    df = pd.read_csv(SHEET)
    res = {"rows": len(df), "flags": {}}
    for f in FLAGS:
        h = pd.to_numeric(df[f"human_{f}"], errors="coerce")
        done = h.notna()
        if not done.any():
            continue
        p, h = df.loc[done, f"pred_{f}"].astype(int), h[done].astype(int)
        res["flags"][f] = {
            "labelled": int(done.sum()),
            "accuracy": round(float((p == h).mean()), 4),
            "unsafe_errors": int(((p == 1) & (h == 0)).sum()),  # said it fits, it does not
            "over_cautious_errors": int(
                ((p == 0) & (h == 1)).sum()
            ),  # said it does not fit, it does
        }
    if not res["flags"]:
        sys.exit(
            "No human_* labels found yet. Fill them in first (1 = fits the diet, 0 =" " does not)."
        )
    (OUT / "tagger_spotcheck_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    lines = [
        "# Diet tagger spot-check",
        "",
        (
            "> **Branch rule:** do not merge into `main` until the last day. Push all"
            " code to `hafsa/data`."
        ),
        "",
        (
            f"{res['rows']} recipes checked by hand (stratified: about 50% Food.com,"
            " 30% Indian Food, 20% TheMealDB)."
        ),
        "",
        "| Flag | Labelled | Accuracy | Unsafe errors | Over-cautious errors |",
        "|---|---|---|---|---|",
    ]
    for f, r in res["flags"].items():
        lines.append(
            f"| {f} | {r['labelled']} | {r['accuracy']:.0%} | {r['unsafe_errors']} |"
            f" {r['over_cautious_errors']} |"
        )
    lines += [
        "",
        (
            "Unsafe = the tagger said the recipe fits the diet but it does not. This is"
            " the error that matters for users."
        ),
    ]
    (OUT / "tagger_spotcheck_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("action", choices=["make", "score"])
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    make(a.n, a.seed) if a.action == "make" else score()
