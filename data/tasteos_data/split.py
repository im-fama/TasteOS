"""Stage: time-based train / validation / test split for B. Owner: A.

Splitting by time (not at random) mirrors real use: the model is trained on the
past and judged on what users did next, so no future rating leaks into training.

  train = the oldest 80% of Food.com reviews (+ every app feedback rating)
  val   = the next 10%
  test  = the newest 10%, fixed for data-v2, so promote/reject decisions always
          compare models on the same reviews

The cut dates are the 80th and 90th percentiles of review dates; they are
written to reports/split_stats.json together with cold-start counts (users and
recipes in val/test that never appear in train).

Usage (from data/):  python -m tasteos_data.split
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from . import schema
from .config import load_params


def time_split(inter: pd.DataFrame, train_frac: float, val_frac: float):
    dates = inter["date"].sort_values()
    t_val = dates.iloc[int(len(dates) * train_frac)]
    t_test = dates.iloc[int(len(dates) * (train_frac + val_frac))]
    train = inter[inter["date"] < t_val]
    val = inter[(inter["date"] >= t_val) & (inter["date"] < t_test)]
    test = inter[inter["date"] >= t_test]
    return train, val, test, t_val, t_test


def cold_start(train: pd.DataFrame, other: pd.DataFrame, min_hist: int) -> dict:
    users_tr = train["user_id"].value_counts()
    u = other["user_id"].unique()
    r = other["recipe_id"].unique()
    known = set(users_tr.index)
    return {
        "users": len(u),
        "users_not_in_train": int(sum(x not in known for x in u)),
        "users_with_fewer_than_min_history": int(sum(users_tr.get(x, 0) < min_hist for x in u)),
        "recipes": len(r),
        "recipes_not_in_train": int(len(set(r) - set(train["recipe_id"]))),
    }


def main(argv: list[str] | None = None) -> dict:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--processed-dir", default="processed")
    ap.add_argument("--report-dir", default="reports")
    a = ap.parse_args(argv)
    p = load_params()["split"]
    d, rep = Path(a.processed_dir), Path(a.report_dir)
    out = d / "splits"
    out.mkdir(parents=True, exist_ok=True)
    rep.mkdir(parents=True, exist_ok=True)

    inter = pd.read_parquet(d / "interactions.parquet")
    train, val, test, t_val, t_test = time_split(inter, p["train_frac"], p["val_frac"])

    fb_file = d / "feedback_interactions.parquet"
    n_fb = 0
    if p["feedback_to_train"] and fb_file.exists():
        fb = pd.read_parquet(fb_file)
        n_fb = len(fb)
        train = pd.concat([train, fb], ignore_index=True)

    for name, df in (("train", train), ("val", val), ("test", test)):
        df = df.sort_values(["date", "user_id", "recipe_id"]).reset_index(drop=True)
        schema.validate(df, "interactions")
        df.to_parquet(out / f"{name}.parquet", index=False)

    stats = {
        "method": "time-based",
        "val_start": str(t_val.date()),
        "test_start": str(t_test.date()),
        "rows": {"train": len(train), "val": len(val), "test": len(test)},
        "feedback_rows_in_train": n_fb,
        "rated_share": {
            k: round(float(v["rating"].notna().mean()), 3)
            for k, v in (("train", train), ("val", val), ("test", test))
        },
        "cold_start_val": cold_start(train, val, p["min_history"]),
        "cold_start_test": cold_start(train, test, p["min_history"]),
        "min_history": p["min_history"],
    }
    (rep / "split_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))
    return stats


if __name__ == "__main__":
    main()
