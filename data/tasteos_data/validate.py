"""Validation suite for TasteOS data. Owner: A.

Two gates in the DVC pipeline:
  validate_raw        before ingest  -> reports/validation_raw.json
  validate_processed  after clean    -> reports/validation_processed.json

Each check is a named rule with pass/fail and a short detail. The command exits
with code 1 if any check fails, which stops `dvc repro` and fails CI, so a bad
file never reaches the models.

Usage (from data/):
  python -m tasteos_data.validate raw
  python -m tasteos_data.validate processed
  python -m tasteos_data.validate raw --raw-dir /tmp/bad_raw   # demo: catch a bad file
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from . import pandera_schemas, schema
from .config import load_params
from .ingest import RAW_INTERACTION_COLS, RAW_RECIPE_COLS


@dataclass
class Check:
    name: str
    passed: bool
    detail: str


def _parse_rate(series: pd.Series) -> float:
    def ok(v):
        if not isinstance(v, str):
            return False
        try:
            return isinstance(ast.literal_eval(v), (list, tuple))
        except (ValueError, SyntaxError):
            return False

    if len(series) == 0:
        return 0.0
    return float(series.map(ok).mean())


# --------------------------------------------------------------------------- raw
def check_raw(recipes: pd.DataFrame, interactions: pd.DataFrame, p: dict) -> list[Check]:
    out: list[Check] = []

    miss_r = [c for c in RAW_RECIPE_COLS if c not in recipes.columns]
    miss_i = [c for c in RAW_INTERACTION_COLS if c not in interactions.columns]
    out.append(
        Check(
            "recipes_columns_present",
            not miss_r,
            f"missing: {miss_r}" if miss_r else "all 12 present",
        )
    )
    out.append(
        Check(
            "interactions_columns_present",
            not miss_i,
            f"missing: {miss_i}" if miss_i else "all 5 present",
        )
    )
    if miss_r or miss_i:
        return out  # later checks would crash on missing columns

    out.append(
        Check(
            "recipes_min_rows",
            len(recipes) >= p["min_raw_recipes"],
            f"{len(recipes):,} rows (need >= {p['min_raw_recipes']:,})",
        )
    )
    out.append(
        Check(
            "interactions_min_rows",
            len(interactions) >= p["min_raw_interactions"],
            f"{len(interactions):,} rows (need >= {p['min_raw_interactions']:,})",
        )
    )

    dup = int(recipes["id"].duplicated().sum())
    out.append(Check("recipe_id_unique", dup <= p["max_duplicate_ids"], f"{dup} duplicate ids"))

    for col in ["ingredients", "steps", "tags", "nutrition"]:
        rate = _parse_rate(recipes[col])
        out.append(
            Check(
                f"{col}_parseable",
                rate >= p["min_parse_rate"],
                f"{rate:.2%} parse as lists (need >= {p['min_parse_rate']:.0%})",
            )
        )

    ratings = pd.to_numeric(interactions["rating"], errors="coerce")
    bad = int((~ratings.between(0, 5) | ratings.isna()).sum())
    out.append(
        Check(
            "rating_in_0_to_5",
            bad / max(len(interactions), 1) <= p["max_bad_rate"],
            f"{bad} ratings outside 0-5 or not numeric",
        )
    )

    for name, s in [
        ("recipes.submitted", recipes["submitted"]),
        ("interactions.date", interactions["date"]),
    ]:
        rate = (
            float(pd.to_datetime(s, errors="coerce", format="ISO8601").notna().mean())
            if len(s)
            else 0.0
        )
        out.append(
            Check(
                f"{name}_parseable",
                rate >= p["min_parse_rate"],
                f"{rate:.2%} valid dates",
            )
        )

    for name, s in [
        ("recipes.name", recipes["name"]),
        ("interactions.user_id", interactions["user_id"]),
    ]:
        rate = float(s.isna().mean())
        out.append(Check(f"{name}_null_rate", rate <= p["max_bad_rate"], f"{rate:.2%} null"))

    orphan = (
        float((~interactions["recipe_id"].isin(set(recipes["id"]))).mean())
        if len(interactions)
        else 0.0
    )
    out.append(
        Check(
            "interactions_reference_recipes",
            orphan <= p["max_bad_rate"],
            f"{orphan:.2%} interactions point to unknown recipes",
        )
    )
    return out


# --------------------------------------------------------------------- processed
def check_processed(recipes: pd.DataFrame, interactions: pd.DataFrame, p: dict) -> list[Check]:
    out: list[Check] = []
    r = recipes.copy()
    for c in ("tags", "ingredients", "ingredients_norm", "steps", "allergens"):
        r[c] = r[c].map(list)
    for table, df in (("recipes", r), ("interactions", interactions)):
        try:
            schema.validate(df, table)
            out.append(Check(f"{table}_schema_{schema.SCHEMA_VERSION}", True, "matches contract"))
        except schema.SchemaError as e:
            out.append(
                Check(
                    f"{table}_schema_{schema.SCHEMA_VERSION}",
                    False,
                    str(e).replace("\n", " "),
                )
            )

    for table, df in (("recipes", recipes), ("interactions", interactions)):
        ok, msg = pandera_schemas.validate(df, table)
        out.append(Check(f"pandera_{table}", ok, msg))

    lo, hi = p["recipes_rows_range"]
    out.append(
        Check(
            "recipes_row_count",
            lo <= len(recipes) <= hi,
            f"{len(recipes):,} (expected {lo:,}-{hi:,})",
        )
    )
    out.append(
        Check(
            "interactions_min_rows",
            len(interactions) >= p["min_processed_interactions"],
            f"{len(interactions):,} (need >= {p['min_processed_interactions']:,})",
        )
    )

    orphans = int((~interactions["recipe_id"].isin(set(recipes["recipe_id"]))).sum())
    out.append(
        Check(
            "no_orphan_interactions",
            orphans == 0,
            f"{orphans} interactions without a recipe",
        )
    )

    mean_rating = float(interactions["rating"].mean())
    lo, hi = p["mean_rating_range"]
    out.append(
        Check(
            "mean_rating_plausible",
            lo <= mean_rating <= hi,
            f"{mean_rating:.2f} (expected {lo}-{hi})",
        )
    )

    for flag, (lo, hi) in p["diet_flag_rate_ranges"].items():
        rate = float(recipes[flag].mean())
        out.append(
            Check(
                f"{flag}_rate_plausible",
                lo <= rate <= hi,
                f"{rate:.1%} of recipes (expected {lo:.0%}-{hi:.0%})",
            )
        )

    future = int((interactions["date"] > pd.Timestamp.now()).sum())
    out.append(Check("no_future_dates", future == 0, f"{future} interactions dated in the future"))
    return out


# --------------------------------------------------------------------- runner
def write_report(checks: list[Check], stage: str, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "stage": stage,
        "passed": all(c.passed for c in checks),
        "n_checks": len(checks),
        "n_failed": sum(not c.passed for c in checks),
        "checks": [asdict(c) for c in checks],
    }
    (out_dir / f"validation_{stage}.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    return report


def print_report(report: dict) -> None:
    for c in report["checks"]:
        print(f"  [{'PASS' if c['passed'] else 'FAIL'}] {c['name']}: {c['detail']}")
    verdict = (
        "PASSED"
        if report["passed"]
        else f"FAILED ({report['n_failed']} of {report['n_checks']} checks)"
    )
    print(f"validation {report['stage']}: {verdict}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("stage", choices=["raw", "processed"])
    ap.add_argument("--raw-dir", default="raw")
    ap.add_argument("--processed-dir", default="processed")
    ap.add_argument("--report-dir", default="reports")
    args = ap.parse_args(argv)
    p = load_params()["validate"]

    if args.stage == "raw":
        d = Path(args.raw_dir)
        checks = check_raw(
            pd.read_csv(d / "RAW_recipes.csv"),
            pd.read_csv(d / "RAW_interactions.csv"),
            p,
        )
    else:
        d = Path(args.processed_dir)
        checks = check_processed(
            pd.read_parquet(d / "recipes.parquet"),
            pd.read_parquet(d / "interactions.parquet"),
            p,
        )

    report = write_report(checks, args.stage, Path(args.report_dir))
    print_report(report)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
