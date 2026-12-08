"""Feedback ingestion for TasteOS. Owner: A. Producer: D's feedback export job.

D's export writes CSV files into data/feedback/inbox/. This stage checks every
row against the feedback contract (contracts/feedback_schema.md), drops bad rows
with a count per rule, and writes:

  processed/feedback_events.parquet        every valid event (ratings, clicks)
  processed/feedback_interactions.parquet  rating events in the SAME schema as
                                           processed/interactions.parquet, so B's
                                           train.py can concat the two files
  reports/feedback_ingest.json             rows read / kept / dropped per rule

If more than `max_bad_share` of rows are bad, the stage fails (exit 1): a broken
export should stop retraining, not quietly feed it half the data.

Usage (from data/):  python -m tasteos_data.feedback
"""

from __future__ import annotations

import argparse
import json
import sys
import zlib
from pathlib import Path

import pandas as pd

from . import schema
from .config import load_params
from .tagger import DIETS

FEEDBACK_VERSION = "feedback-v1"
EVENT_TYPES = ["rating", "click"]
DIET_VALUES = ["none", *DIETS]
APP_USER_OFFSET = 10_000_000_000  # app users get ids above every Food.com id

# name, type, required, description
COLUMNS = [
    (
        "event_id",
        "str",
        True,
        ("Unique id for the event (uuid4 is fine). Used to drop duplicates across" " exports."),
    ),
    (
        "user_id",
        "str",
        True,
        ("App user id or persona name, e.g. 'persona_vegan_1'. Mapped to an int id" " on ingest."),
    ),
    (
        "recipe_id",
        "int",
        True,
        "Food.com recipe id. Must exist in processed/recipes.parquet.",
    ),
    (
        "event_type",
        "str",
        True,
        f"One of {EVENT_TYPES}. 'click' = user opened the recipe.",
    ),
    (
        "rating",
        "int",
        False,
        "1-5 stars. Required when event_type = 'rating', empty for clicks.",
    ),
    ("timestamp", "str", True, "ISO 8601 in UTC, e.g. 2026-12-09T14:03:22Z."),
    (
        "diet",
        "str",
        False,
        f"User's selected diet at the time: one of {DIET_VALUES}. Empty = 'none'.",
    ),
    (
        "model_version",
        "str",
        False,
        "MLflow model version that produced the recommendation, e.g. 'hybrid:3'.",
    ),
]
COLUMN_NAMES = [c[0] for c in COLUMNS]


def app_user_to_int(user_id: str) -> int:
    """Stable int id for an app user, never colliding with Food.com ids."""
    return APP_USER_OFFSET + zlib.crc32(str(user_id).encode())


def clean_feedback(
    raw: pd.DataFrame, recipe_ids: set, now: pd.Timestamp | None = None
) -> tuple[pd.DataFrame, dict]:
    now = now or pd.Timestamp.now(tz="UTC")
    drops: dict[str, int] = {}
    df = raw.copy()

    def drop(mask: pd.Series, rule: str) -> None:
        nonlocal df
        drops[rule] = drops.get(rule, 0) + int(mask.sum())
        df = df[~mask]

    missing = [c for c in COLUMN_NAMES if c not in df.columns]
    if missing:
        raise ValueError(
            f"feedback file is missing columns {missing}; see" " contracts/feedback_schema.md"
        )
    df = df[COLUMN_NAMES]

    for col in ("event_id", "user_id", "event_type", "timestamp"):
        drop(df[col].isna() | (df[col].astype(str).str.strip() == ""), f"missing_{col}")
    df["event_type"] = df["event_type"].astype(str).str.strip().str.lower()
    drop(~df["event_type"].isin(EVENT_TYPES), "unknown_event_type")

    df["recipe_id"] = pd.to_numeric(df["recipe_id"], errors="coerce")
    drop(df["recipe_id"].isna(), "bad_recipe_id")
    drop(~df["recipe_id"].isin(recipe_ids), "recipe_not_in_catalogue")

    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    is_rating = df["event_type"] == "rating"
    drop(
        is_rating & ~df["rating"].isin([1, 2, 3, 4, 5]),
        "rating_missing_or_out_of_range",
    )
    df.loc[df["event_type"] == "click", "rating"] = float("nan")

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True, format="ISO8601")
    drop(df["timestamp"].isna(), "bad_timestamp")
    drop(df["timestamp"] > now + pd.Timedelta(minutes=5), "timestamp_in_future")

    df["diet"] = df["diet"].fillna("none").astype(str).str.strip().str.lower().replace("", "none")
    drop(~df["diet"].isin(DIET_VALUES), "unknown_diet")
    df["model_version"] = df["model_version"].fillna("").astype(str)

    before = len(df)
    df = df.sort_values("timestamp").drop_duplicates("event_id", keep="last")
    drops["duplicate_event_id"] = before - len(df)

    df["recipe_id"] = df["recipe_id"].astype("int64")
    df["user_id"] = df["user_id"].astype(str)
    df["user_int_id"] = df["user_id"].map(app_user_to_int).astype("int64")
    return df.reset_index(drop=True), drops


def to_interactions(events: pd.DataFrame) -> pd.DataFrame:
    """Rating events -> interactions schema (latest rating per user and recipe wins)."""
    r = events[events["event_type"] == "rating"].sort_values("timestamp")
    r = r.drop_duplicates(["user_int_id", "recipe_id"], keep="last")
    out = pd.DataFrame(
        {
            "user_id": r["user_int_id"].astype("int64"),
            "recipe_id": r["recipe_id"].astype("int64"),
            "date": (r["timestamp"].dt.tz_convert(None).dt.normalize().astype("datetime64[ns]")),
            "rating": r["rating"].astype(float),
            "review": "",
        }
    )
    return out.sort_values(["recipe_id", "date", "user_id"]).reset_index(drop=True)


def read_inbox(inbox: Path) -> pd.DataFrame:
    files = sorted(inbox.glob("*.csv"))
    if not files:
        return pd.DataFrame(columns=COLUMN_NAMES)
    frames = []
    for f in files:
        part = pd.read_csv(f, dtype={"user_id": str, "event_id": str})
        part["_source_file"] = f.name
        frames.append(part)
    return pd.concat(frames, ignore_index=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--inbox", default="feedback/inbox")
    ap.add_argument("--processed-dir", default="processed")
    ap.add_argument("--report-dir", default="reports")
    args = ap.parse_args(argv)
    p = load_params()["feedback"]
    proc, reports = Path(args.processed_dir), Path(args.report_dir)
    reports.mkdir(parents=True, exist_ok=True)

    recipes = pd.read_parquet(proc / "recipes.parquet", columns=["recipe_id"])
    raw = read_inbox(Path(args.inbox))
    files = sorted(raw["_source_file"].unique().tolist()) if "_source_file" in raw else []
    events, drops = clean_feedback(
        raw.drop(columns=["_source_file"], errors="ignore"), set(recipes["recipe_id"])
    )
    inter = to_interactions(events)
    schema.validate(inter, "interactions")

    bad = sum(drops.values()) - drops.get("duplicate_event_id", 0)
    bad_share = bad / len(raw) if len(raw) else 0.0
    report = {
        "feedback_version": FEEDBACK_VERSION,
        "files": files,
        "rows_read": len(raw),
        "events_kept": len(events),
        "rating_events": int((events["event_type"] == "rating").sum()),
        "click_events": int((events["event_type"] == "click").sum()),
        "interactions_written": len(inter),
        "users": int(events["user_id"].nunique()),
        "rows_dropped": drops,
        "bad_share": round(bad_share, 4),
        "passed": bad_share <= p["max_bad_share"],
    }
    (reports / "feedback_ingest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if not report["passed"]:
        print(
            f"feedback ingest FAILED: {bad_share:.1%} bad rows (limit" f" {p['max_bad_share']:.0%})"
        )
        return 1

    events.to_parquet(proc / "feedback_events.parquet", index=False)
    inter.to_parquet(proc / "feedback_interactions.parquet", index=False)
    return 0


def to_markdown() -> str:
    lines = [
        f"# TasteOS feedback format ({FEEDBACK_VERSION})",
        "",
        (
            "> **Branch rule:** do not merge into `main` until the last day. Push all"
            " code to `hafsa/data`."
        ),
        "",
        (
            "Owner: A (Data & Pipeline). Producer: D (feedback export job). Consumer:"
            " A's `tasteos_data.feedback` stage."
        ),
        "Generated from `data/tasteos_data/feedback.py`, do not edit by hand.",
        "",
        "## Where files go",
        "",
        "D's export job writes one CSV per export into `data/feedback/inbox/`, named",
        (
            "`feedback_<YYYYmmdd_HHMMSS>.csv`. UTF-8, comma-separated, header row, one"
            " row per event."
        ),
        "Old files stay in the inbox; duplicates are removed by `event_id`.",
        "",
        "## Columns (in this order)",
        "",
        "| Column | Type | Required | Description |",
        "|---|---|---|---|",
    ]
    for name, typ, req, desc in COLUMNS:
        lines.append(f"| `{name}` | {typ} | {'yes' if req else 'no'} | {desc} |")
    lines += [
        "",
        "## Example",
        "",
        "```csv",
        ",".join(COLUMN_NAMES),
        "3f2a...-01,persona_vegan_1,38,rating,5,2026-12-09T14:03:22Z,vegan,hybrid:3",
        "3f2a...-02,persona_vegan_1,4065,click,,2026-12-09T14:04:10Z,vegan,hybrid:3",
        "```",
        "",
        "## What happens on ingest",
        "",
        ("- Bad rows are dropped and counted per rule in" " `reports/feedback_ingest.json`."),
        "- If more than 5% of rows are bad, the stage fails and retraining stops.",
        (
            "- Ratings become rows in `processed/feedback_interactions.parquet` with"
            " the same schema as"
        ),
        (
            "  `processed/interactions.parquet`. App users get int ids above"
            " 10,000,000,000, so they never collide with Food.com users."
        ),
        (
            "- The drift report compares these ratings with data-v1 once there are at"
            " least 500 of them."
        ),
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--markdown":
        print(to_markdown())
    else:
        sys.exit(main())
