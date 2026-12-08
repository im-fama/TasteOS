"""Shifted-cohort simulator. Owner: A.

Writes a fake feedback export (same format as D's real one) into
feedback/inbox/, so the feedback loop can be triggered on purpose in the
dry run and the demo.

  --mode shifted   A new cohort that only eats one diet (default vegan) and
                   prefers quick recipes. Expected result: drift detected.
  --mode baseline  Users who behave like data-v1 (recipes drawn by data-v1
                   popularity, ratings from data-v1's rating mix).
                   Expected result: stable, no retrain.

Usage (from data/):
  python -m tasteos_data.simulate --mode shifted --diet vegan
  python -m tasteos_data.simulate --mode baseline
"""

from __future__ import annotations

import argparse
import uuid
from pathlib import Path

import numpy as np
import pandas as pd

from .feedback import COLUMN_NAMES
from .tagger import DIETS


def simulate(
    recipes: pd.DataFrame,
    interactions: pd.DataFrame,
    mode: str,
    diet: str,
    n_users: int,
    events_per_user: int,
    seed: int,
    now: pd.Timestamp,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = n_users * events_per_user

    if mode == "shifted":
        pool = recipes[recipes[f"is_{diet}"]]
        if pool.empty:
            raise ValueError(f"no recipes are {diet}")
        # prefer quick recipes: weight falls as cooking time grows
        w = 1.0 / (1.0 + pool["minutes"].to_numpy() / 15.0)
        recipe_ids = rng.choice(pool["recipe_id"].to_numpy(), size=n, p=w / w.sum())
        ratings = rng.choice([3, 4, 5], size=n, p=[0.15, 0.35, 0.50])
        user_prefix, user_diet = f"sim_{diet}", diet
    else:
        pop = interactions["recipe_id"].value_counts()
        recipe_ids = rng.choice(pop.index.to_numpy(), size=n, p=(pop / pop.sum()).to_numpy())
        mix = (
            interactions["rating"]
            .dropna()
            .round()
            .astype(int)
            .value_counts(normalize=True)
            .reindex([1, 2, 3, 4, 5], fill_value=0)
        )
        ratings = rng.choice([1, 2, 3, 4, 5], size=n, p=mix.to_numpy() / mix.sum())
        user_prefix, user_diet = "sim_baseline", "none"

    users = np.repeat([f"{user_prefix}_{i}" for i in range(n_users)], events_per_user)
    # ~70% of events are ratings, the rest clicks; spread over the last 3 days
    is_rating = rng.random(n) < 0.7
    seconds = rng.integers(0, 3 * 24 * 3600, size=n)
    ts = (now - pd.to_timedelta(seconds, unit="s")).strftime("%Y-%m-%dT%H:%M:%SZ")
    return pd.DataFrame(
        {
            "event_id": [str(uuid.UUID(int=int(x))) for x in rng.integers(0, 2**63, size=n)],
            "user_id": users,
            "recipe_id": recipe_ids.astype("int64"),
            "event_type": np.where(is_rating, "rating", "click"),
            "rating": pd.Series(ratings, dtype="Int64").where(is_rating),
            "timestamp": ts,
            "diet": user_diet,
            "model_version": "simulator",
        }
    )[COLUMN_NAMES]


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--mode", choices=["shifted", "baseline"], default="shifted")
    ap.add_argument("--diet", choices=list(DIETS), default="vegan")
    ap.add_argument("--n-users", type=int, default=150)
    ap.add_argument("--events-per-user", type=int, default=10)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--processed-dir", default="processed")
    ap.add_argument("--inbox", default="feedback/inbox")
    args = ap.parse_args(argv)

    d = Path(args.processed_dir)
    recipes = pd.read_parquet(d / "recipes.parquet")
    interactions = pd.read_parquet(d / "interactions.parquet", columns=["recipe_id", "rating"])
    now = pd.Timestamp.now(tz="UTC").floor("s")
    df = simulate(
        recipes,
        interactions,
        args.mode,
        args.diet,
        args.n_users,
        args.events_per_user,
        args.seed,
        now,
    )

    inbox = Path(args.inbox)
    inbox.mkdir(parents=True, exist_ok=True)
    tag = args.diet if args.mode == "shifted" else "baseline"
    out = inbox / f"feedback_sim_{tag}_{now.strftime('%Y%m%d_%H%M%S')}.csv"
    df.to_csv(out, index=False)
    print(
        f"wrote {len(df)} events ({(df.event_type == 'rating').sum()} ratings) "
        f"from {args.n_users} users -> {out}"
    )
    return out


if __name__ == "__main__":
    main()
