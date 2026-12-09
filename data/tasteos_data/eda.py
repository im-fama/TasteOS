"""Stage: exploratory data analysis of data-v2. Owner: A.

Answers the questions in the task breakdown: how sparse are the ratings, how
big is the cold-start problem, which cuisines and diets are covered, how large
is the ingredient vocabulary, plus what cleaning removed and how activity
changes over time.

Outputs (reports/eda/):
  01..12_*.png     one chart per question (light theme, same palette throughout)
  EDA.md           every number behind the charts, in tables, plus figure list
  eda_summary.json the same numbers, machine-readable (for the report and tests)

Usage (from data/):  python -m tasteos_data.eda
Notebook view:       notebooks/eda.ipynb (calls this module and shows the charts)
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from .config import load_params  # noqa: E402
from .tagger import ALLERGENS, FLAG_COLUMNS  # noqa: E402

# Palette: categorical slots in fixed order (blue, orange, aqua), recessive chrome.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e7e7e7"
SOURCE_COLORS = {"Food.com": BLUE, "Indian Food": ORANGE, "TheMealDB": AQUA}
SOURCE_NAMES = {
    "foodcom": "Food.com",
    "indian_food": "Indian Food",
    "themealdb": "TheMealDB",
}

plt.rcParams.update(
    {
        "figure.dpi": 150,
        "savefig.dpi": 150,
        "font.size": 10,
        "axes.edgecolor": GRID,
        "axes.labelcolor": INK2,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.titlecolor": INK,
        "axes.titlelocation": "left",
        "axes.titlepad": 22,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.axisbelow": True,
        "legend.frameon": False,
        "legend.labelcolor": INK2,
    }
)


def _save(fig, out: Path, name: str, figures: list) -> None:
    fig.tight_layout()
    fig.savefig(out / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    figures.append(name)


def _subtitle(ax, text: str) -> None:
    ax.text(0, 1.015, text, transform=ax.transAxes, color=INK2, fontsize=9, va="bottom")


def _hbar(ax, labels, values, color=BLUE, fmt="{:.1%}"):
    y = np.arange(len(labels))
    ax.barh(y, values, color=color, height=0.6)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    vmax = max(values) if len(values) else 1
    for yi, v in zip(y, values):
        ax.text(v + vmax * 0.01, yi, fmt.format(v), va="center", color=INK, fontsize=8)
    ax.set_xlim(0, vmax * 1.15)


def _grouped_hbar(ax, labels, series: dict, fmt="{:.0%}"):
    n = len(series)
    h = 0.8 / n
    y = np.arange(len(labels))
    for k, (name, vals) in enumerate(series.items()):
        ax.barh(
            y + (k - (n - 1) / 2) * h,
            vals,
            height=h * 0.9,
            color=SOURCE_COLORS.get(name, BLUE),
            label=name,
        )
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.legend(loc="lower right")


def ccdf(counts: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """Share of items with at least k reviews, for each k."""
    v = np.sort(counts.to_numpy())
    ks = np.unique(v)
    share = 1.0 - np.searchsorted(v, ks, side="left") / len(v)
    return ks, share


def run(recipes, interactions, extra, stats, split_stats, out: Path, top_n: int = 20) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    figs: list[str] = []
    S: dict = {}

    # ---------- 1. ratings
    r = interactions["rating"]
    dist = r.value_counts(dropna=False)

    def star(k):
        return f"{int(k)} star" + ("" if int(k) == 1 else "s")

    rating_share = {
        star(k) if pd.notna(k) else "no stars": float(v / len(r)) for k, v in dist.items()
    }
    order = ["1 star", "2 stars", "3 stars", "4 stars", "5 stars", "no stars"]
    S["ratings"] = {
        "interactions": len(r),
        "mean_rating": round(float(r.mean()), 3),
        "share": {k: round(rating_share.get(k, 0.0), 4) for k in order},
    }
    fig, ax = plt.subplots(figsize=(7, 3.6))
    vals = [rating_share.get(k, 0.0) for k in order]
    ax.bar(order, vals, color=[BLUE] * 5 + [INK2], width=0.6)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="x", visible=False)
    for i, v in enumerate(vals):
        ax.text(i, v, f"{v:.1%}", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_title("Ratings are heavily skewed to 5 stars")
    _subtitle(ax, f"Share of {len(r):,} interactions · mean rating {r.mean():.2f}")
    _save(fig, out, "01_rating_distribution.png", figs)

    # ---------- 2. sparsity + long tail
    n_users, n_recipes = (
        interactions["user_id"].nunique(),
        interactions["recipe_id"].nunique(),
    )
    per_user = interactions.groupby("user_id").size()
    per_recipe = interactions.groupby("recipe_id").size()
    S["sparsity"] = {
        "users": int(n_users),
        "recipes_with_reviews": int(n_recipes),
        "density": float(len(interactions) / (n_users * n_recipes)),
        "sparsity_pct": round(100 * (1 - len(interactions) / (n_users * n_recipes)), 4),
        "median_reviews_per_user": float(per_user.median()),
        "median_reviews_per_recipe": float(per_recipe.median()),
        "users_with_1_review_pct": round(100 * float((per_user == 1).mean()), 2),
        "top1pct_users_share_of_reviews_pct": round(
            100
            * float(
                per_user.sort_values(ascending=False).head(max(1, len(per_user) // 100)).sum()
                / len(interactions)
            ),
            2,
        ),
    }
    for name, counts, title in (
        ("02_reviews_per_user.png", per_user, "Most users review only a few recipes"),
        ("03_reviews_per_recipe.png", per_recipe, "A few recipes collect most reviews"),
    ):
        ks, share = ccdf(counts)
        fig, ax = plt.subplots(figsize=(7, 3.6))
        ax.plot(ks, share, color=BLUE, linewidth=2)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("k = number of reviews")
        ax.set_ylabel("share with at least k")
        ax.set_title(title)
        _subtitle(ax, f"Median {counts.median():.0f} · max {counts.max():,} · log-log scale")
        _save(fig, out, name, figs)

    # ---------- 3. cold start
    mh = split_stats.get("min_history", 5) if split_stats else 5
    cs = {
        f"users with < {mh} reviews": float((per_user < mh).mean()),
        f"recipes with < {mh} reviews": float((per_recipe < mh).mean()),
    }
    if split_stats:
        t = split_stats["cold_start_test"]
        cs["test users unseen in train"] = t["users_not_in_train"] / max(t["users"], 1)
        cs["test recipes unseen in train"] = t["recipes_not_in_train"] / max(t["recipes"], 1)
    if len(extra):
        cs["catalogue recipes with no reviews"] = len(extra) / (len(extra) + len(recipes))
    S["cold_start"] = {k: round(v, 4) for k, v in cs.items()}
    fig, ax = plt.subplots(figsize=(7, 3.2))
    _hbar(ax, list(cs), list(cs.values()))
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title("Cold start is the norm, not the exception")
    _subtitle(
        ax,
        "Why the hybrid model needs content features, not only collaborative filtering",
    )
    _save(fig, out, "04_cold_start.png", figs)

    # ---------- 4. cuisines across sources
    cat = pd.concat(
        [
            recipes.assign(source="foodcom")[
                [
                    "source",
                    "cuisine",
                    "course",
                    "ingredients_norm",
                    "allergens",
                    *FLAG_COLUMNS,
                ]
            ].rename(columns={"ingredients_norm": "ingredients"}),
            (
                extra[
                    [
                        "source",
                        "cuisine",
                        "course",
                        "ingredients",
                        "allergens",
                        *FLAG_COLUMNS,
                    ]
                ]
                if len(extra)
                else None
            ),
        ],
        ignore_index=True,
    )
    cat["source"] = cat["source"].map(SOURCE_NAMES)
    sources = [s for s in SOURCE_NAMES.values() if s in set(cat["source"])]
    known = cat[cat["cuisine"] != "other"]
    top = known["cuisine"].value_counts().head(top_n).index.tolist()
    S["cuisines"] = {
        "recipes_by_source": cat["source"].value_counts().to_dict(),
        "distinct_cuisines": int(known["cuisine"].nunique()),
        "no_cuisine_tag_pct": round(100 * float((cat["cuisine"] == "other").mean()), 2),
        "top": known["cuisine"].value_counts().head(top_n).to_dict(),
    }
    fig, ax = plt.subplots(figsize=(7.5, 6))
    left = np.zeros(len(top))
    for s in sources:
        v = (
            known[known["source"] == s]["cuisine"]
            .value_counts()
            .reindex(top, fill_value=0)
            .to_numpy()
        )
        ax.barh(
            top,
            v,
            left=left,
            color=SOURCE_COLORS[s],
            label=s,
            height=0.6,
            edgecolor="white",
            linewidth=1,
        )
        left += v
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right")
    ax.set_xlabel("recipes")
    ax.set_title(f"Top {len(top)} cuisines across the catalogue")
    _subtitle(
        ax,
        f"{S['cuisines']['no_cuisine_tag_pct']:.0f}% of recipes carry no cuisine tag"
        " (not shown)",
    )
    _save(fig, out, "05_cuisines.png", figs)

    # ---------- 5. diet coverage, 6. allergens
    diet_labels = [c.replace("is_", "").replace("_", "-") for c in FLAG_COLUMNS]
    diet = {s: [float(cat[cat["source"] == s][c].mean()) for c in FLAG_COLUMNS] for s in sources}
    S["diet_coverage"] = {
        s: dict(zip(diet_labels, map(lambda x: round(x, 4), v))) for s, v in diet.items()
    }
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    _grouped_hbar(ax, diet_labels, diet)
    ax.set_title("Share of recipes that fit each diet")
    _subtitle(
        ax,
        "From ingredient rules in tagger.py (conservative: unclear ingredients count as"
        " not fitting)",
    )
    _save(fig, out, "06_diet_coverage.png", figs)

    allerg = {
        s: [
            float(cat[cat["source"] == s]["allergens"].map(lambda a: al in list(a)).mean())
            for al in ALLERGENS
        ]
        for s in sources
    }
    S["allergens"] = {
        s: dict(zip(ALLERGENS, map(lambda x: round(x, 4), v))) for s, v in allerg.items()
    }
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    _grouped_hbar(ax, ALLERGENS, allerg)
    ax.set_title("Share of recipes containing each allergen")
    _save(fig, out, "07_allergens.png", figs)

    # ---------- 7. ingredient vocabulary
    raw_vocab = Counter(i for lst in recipes["ingredients"] for i in lst)
    norm_vocab = Counter(i for lst in cat["ingredients"] for i in lst)
    if len(extra):
        raw_vocab.update(i.lower() for lst in extra["ingredients_raw"] for i in lst)
    total = sum(norm_vocab.values())
    ranked = np.array(sorted(norm_vocab.values(), reverse=True))
    cum = np.cumsum(ranked) / total
    cover = {
        f"top_{n}": round(float(cum[min(n, len(cum)) - 1]), 4)
        for n in (50, 100, 500, 1000)
        if len(cum)
    }
    S["ingredients"] = {
        "unique_raw_strings": len(raw_vocab),
        "unique_after_normalisation": len(norm_vocab),
        "reduction_pct": round(100 * (1 - len(norm_vocab) / max(len(raw_vocab), 1)), 2),
        "mentions": int(total),
        "singletons": int(sum(1 for v in norm_vocab.values() if v == 1)),
        "coverage_of_mentions": cover,
        "top": dict(norm_vocab.most_common(top_n)),
    }
    names, counts = zip(*norm_vocab.most_common(top_n)) if norm_vocab else ((), ())
    fig, ax = plt.subplots(figsize=(7, 6))
    _hbar(ax, list(names), [c / len(cat) for c in counts])
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_title(f"Top {len(names)} ingredients")
    _subtitle(ax, "Share of all recipes that use the ingredient (after normalisation)")
    _save(fig, out, "08_top_ingredients.png", figs)

    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(np.arange(1, len(cum) + 1), cum, color=BLUE, linewidth=2)
    ax.set_xscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel("number of most common ingredients")
    ax.set_ylabel("share of all mentions")
    if "top_100" in cover and len(cum) >= 100:
        ax.plot(
            [100],
            [cover["top_100"]],
            "o",
            color=BLUE,
            markersize=8,
            markeredgecolor="white",
            markeredgewidth=2,
        )
        ax.annotate(
            f"top 100 = {cover['top_100']:.0%}",
            (100, cover["top_100"]),
            xytext=(8, -14),
            textcoords="offset points",
            color=INK,
            fontsize=9,
        )
    ax.set_title("A small vocabulary covers most ingredient mentions")
    _subtitle(
        ax,
        f"{len(norm_vocab):,} distinct ingredients after normalisation "
        f"(from {len(raw_vocab):,} raw strings)",
    )
    _save(fig, out, "09_ingredient_coverage.png", figs)

    # ---------- 8. time and calories (Food.com)
    S["recipes"] = {
        "minutes_median": float(recipes["minutes"].median()),
        "minutes_p90": float(recipes["minutes"].quantile(0.9)),
        "calories_median": float(recipes["calories"].median()),
        "n_ingredients_median": float(recipes["n_ingredients"].median()),
    }
    fig, ax = plt.subplots(figsize=(7, 3.6))
    bins = np.logspace(0, np.log10(max(recipes["minutes"].max(), 10)), 40)
    ax.hist(recipes["minutes"], bins=bins, color=BLUE, edgecolor="white", linewidth=1)
    ax.set_xscale("log")
    ax.set_xlabel("total minutes (log scale)")
    ax.set_ylabel("recipes")
    ax.axvline(recipes["minutes"].median(), color=INK2, linewidth=1, linestyle="--")
    ax.set_title("Cooking time")
    _subtitle(
        ax,
        f"Median {recipes['minutes'].median():.0f} min · 90% under"
        f" {recipes['minutes'].quantile(0.9):.0f} min (dashed = median)",
    )
    _save(fig, out, "10_cooking_time.png", figs)

    # ---------- 9. activity over time
    per_year = interactions.groupby(interactions["date"].dt.year).size()
    S["timeline"] = {
        "first_year": int(per_year.index.min()),
        "last_year": int(per_year.index.max()),
        "peak_year": int(per_year.idxmax()),
        "per_year": {int(k): int(v) for k, v in per_year.items()},
    }
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(
        per_year.index,
        per_year.values,
        color=BLUE,
        linewidth=2,
        marker="o",
        markersize=5,
        markeredgecolor="white",
        markeredgewidth=1.5,
    )
    ax.set_ylabel("reviews")
    ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.set_ylim(bottom=0)
    if split_stats:
        for key, lbl in (("val_start", "val"), ("test_start", "test")):
            yr = (
                pd.Timestamp(split_stats[key]).year + pd.Timestamp(split_stats[key]).dayofyear / 365
            )
            ax.axvline(yr, color=INK2, linewidth=1, linestyle="--")
            ax.text(
                yr,
                0.97,
                f" {lbl} starts",
                color=INK2,
                fontsize=8,
                va="top",
                transform=ax.get_xaxis_transform(),
            )
    ax.set_title("Reviews per year")
    _subtitle(ax, f"Peak in {per_year.idxmax()} · dashed lines = time-based split")
    _save(fig, out, "11_reviews_per_year.png", figs)

    # ---------- 10. cleaning funnel
    drops = {
        k.replace("recipes:", "recipes · ")
        .replace("interactions:", "interactions · ")
        .replace("_", " "): v
        for k, v in (stats or {}).get("rows_dropped", {}).items()
        if v > 0 and k != "interactions:recipe_not_in_clean_set"
    }
    S["cleaning"] = {"rows_dropped": (stats or {}).get("rows_dropped", {})}
    if drops:
        items = sorted(drops.items(), key=lambda kv: -kv[1])
        fig, ax = plt.subplots(figsize=(7, 0.45 * len(items) + 1.2))
        _hbar(ax, [k for k, _ in items], [v for _, v in items], color=BLUE, fmt="{:,.0f}")
        ax.set_xlabel("rows removed")
        ax.set_title("What cleaning removed, by rule")
        _save(fig, out, "12_cleaning_dropped_rows.png", figs)

    S["figures"] = figs
    (out / "eda_summary.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")
    (out / "EDA.md").write_text(to_markdown(S, split_stats), encoding="utf-8")
    return S


def _table(d: dict, k="Item", v="Value", fmt=lambda x: x) -> list[str]:
    return [
        f"| {k} | {v} |",
        "|---|---|",
        *[f"| {a} | {fmt(b)} |" for a, b in d.items()],
        "",
    ]


def to_markdown(S: dict, split_stats: dict | None) -> str:
    sp, ing, cs = S["sparsity"], S["ingredients"], S["cold_start"]

    def pct(x):
        return f"{x:.1%}"

    L = [
        "# TasteOS EDA (data-v2)",
        "",
        (
            "> **Branch rule:** do not merge into `main` until the last day. Push all"
            " code to `hafsa/data`."
        ),
        "",
        (
            "Generated by `python -m tasteos_data.eda` (DVC stage `eda`). Do not edit"
            " by hand: rerun the stage."
        ),
        "",
        "## Headline numbers",
        "",
        "| Question | Answer |",
        "|---|---|",
        (
            f"| How sparse are ratings? | {sp['sparsity_pct']}% of user × recipe cells"
            f" are empty (density {sp['density']:.2e}) |"
        ),
        (
            "| How many reviews does a typical user leave? | median"
            f" {sp['median_reviews_per_user']:.0f}; {sp['users_with_1_review_pct']}% of"
            " users left exactly one |"
        ),
        (
            "| How concentrated is activity? | the top 1% of users wrote"
            f" {sp['top1pct_users_share_of_reviews_pct']}% of reviews |"
        ),
        ("| How big is cold start? |" f" {', '.join(f'{k}: {pct(v)}' for k, v in cs.items())} |"),
        (
            f"| How many cuisines? | {S['cuisines']['distinct_cuisines']} distinct;"
            f" {S['cuisines']['no_cuisine_tag_pct']}% of recipes have no cuisine tag |"
        ),
        (
            f"| Ingredient vocabulary? | {ing['unique_raw_strings']:,} raw strings →"
            f" {ing['unique_after_normalisation']:,} after normalisation"
            f" ({ing['reduction_pct']}% fewer) |"
        ),
        (
            "| Does a small vocabulary cover most use? | top 100 ingredients cover"
            f" {pct(ing['coverage_of_mentions'].get('top_100', 0))} of mentions |"
        ),
        (
            f"| Rating skew | mean {S['ratings']['mean_rating']}; 5 stars ="
            f" {pct(S['ratings']['share']['5 stars'])}; no stars ="
            f" {pct(S['ratings']['share']['no stars'])} |"
        ),
        "",
        "## Figures",
        "",
        *[f"- `{f}`" for f in S["figures"]],
        "",
        "## Recipes by source",
        "",
        *_table(S["cuisines"]["recipes_by_source"], "Source", "Recipes", lambda x: f"{x:,}"),
        "## Diet coverage (share of recipes)",
        "",
        "| Diet | " + " | ".join(S["diet_coverage"]) + " |",
        "|---|" + "---|" * len(S["diet_coverage"]),
        *[
            f"| {d} | "
            + " | ".join(pct(S["diet_coverage"][s][d]) for s in S["diet_coverage"])
            + " |"
            for d in next(iter(S["diet_coverage"].values()))
        ],
        "",
        "## Allergens (share of recipes)",
        "",
        "| Allergen | " + " | ".join(S["allergens"]) + " |",
        "|---|" + "---|" * len(S["allergens"]),
        *[
            f"| {a} | " + " | ".join(pct(S["allergens"][s][a]) for s in S["allergens"]) + " |"
            for a in next(iter(S["allergens"].values()))
        ],
        "",
        "## Top ingredients",
        "",
        *_table(ing["top"], "Ingredient", "Recipes", lambda x: f"{x:,}"),
        "## Top cuisines",
        "",
        *_table(S["cuisines"]["top"], "Cuisine", "Recipes", lambda x: f"{x:,}"),
        "## Recipes",
        "",
        *_table(S["recipes"]),
        "## Reviews per year",
        "",
        *_table(S["timeline"]["per_year"], "Year", "Reviews", lambda x: f"{x:,}"),
    ]
    if split_stats:
        L += [
            "## Train / validation / test split",
            "",
            (
                f"Time-based: validation from {split_stats['val_start']}, test from"
                f" {split_stats['test_start']}."
            ),
            "",
            *_table(split_stats["rows"], "Split", "Rows", lambda x: f"{x:,}"),
        ]
    L += [
        "## Rows removed by cleaning",
        "",
        *_table(S["cleaning"]["rows_dropped"], "Rule", "Rows"),
    ]
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> dict:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--processed-dir", default="processed")
    ap.add_argument("--report-dir", default="reports")
    a = ap.parse_args(argv)
    p = load_params()["eda"]
    d, rep = Path(a.processed_dir), Path(a.report_dir)
    recipes = pd.read_parquet(d / "recipes.parquet")
    interactions = pd.read_parquet(d / "interactions.parquet")
    extra_f = d / "catalogue_extra.parquet"
    extra = pd.read_parquet(extra_f) if extra_f.exists() else pd.DataFrame()
    stats = (
        json.loads((d / "stats.json").read_text(encoding="utf-8"))
        if (d / "stats.json").exists()
        else {}
    )
    split_f = rep / "split_stats.json"
    split_stats = json.loads(split_f.read_text(encoding="utf-8")) if split_f.exists() else None
    S = run(recipes, interactions, extra, stats, split_stats, rep / "eda", p["top_n"])
    print(f"EDA written to {rep / 'eda'}: {len(S['figures'])} figures, EDA.md," " eda_summary.json")
    return S


if __name__ == "__main__":
    main()
