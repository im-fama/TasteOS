"""Drift report for TasteOS. Owner: A.

Question it answers: "are users cooking different kinds of recipes now than in
the data the model was trained on?" For every feature it compares a reference
window with a current window using the Population Stability Index (PSI).

PSI, in plain words
-------------------
Split the feature into bins (e.g. 10 ranges of cooking time). For each bin i:
    e_i = share of REFERENCE rows in bin i   (expected)
    a_i = share of CURRENT rows in bin i     (actual)
    PSI = sum over bins of (a_i - e_i) * ln(a_i / e_i)
PSI = 0 means identical. Rule of thumb: < 0.10 stable, 0.10-0.25 moderate,
> 0.25 major shift. See data/README.md for a worked example.

Usage (from data/):
  python -m tasteos_data.drift              # app feedback vs data, or old vs new
  python -m tasteos_data.drift --current f  # any interactions file vs all of the data

Writes reports/drift_report.json and reports/drift_report.md. Exit code is 0 even
when drift is found: drift is a signal for retraining, not a pipeline error.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .config import load_params

NUMERIC = ["minutes", "calories", "n_ingredients", "protein_pdv", "sugar_pdv", "rating"]
CATEGORICAL = ["cuisine", "course", "is_vegan", "is_vegetarian", "is_gluten_free"]
EPS = 1e-4  # stands in for an empty bin so ln(0) never happens


def build_profile(interactions: pd.DataFrame, recipes: pd.DataFrame) -> pd.DataFrame:
    """One row per interaction, with the features of the recipe that was reviewed."""
    feats = recipes[["recipe_id"] + [c for c in NUMERIC + CATEGORICAL if c != "rating"]]
    return interactions[["user_id", "recipe_id", "date", "rating"]].merge(
        feats, on="recipe_id", how="inner"
    )


def _psi(e: np.ndarray, a: np.ndarray) -> float:
    e = np.clip(e, EPS, None)
    a = np.clip(a, EPS, None)
    return float(np.sum((a - e) * np.log(a / e)))


def psi_numeric(ref: pd.Series, cur: pd.Series, n_bins: int) -> tuple[float, list]:
    ref, cur = ref.dropna().astype(float), cur.dropna().astype(float)
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, n_bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    if len(edges) < 3:  # feature almost constant: compare the values directly instead
        return psi_categorical(ref, cur)
    e = np.histogram(ref, edges)[0] / len(ref)
    a = np.histogram(cur, edges)[0] / len(cur)
    bins = [
        {
            "bin": f"{lo:g} to {hi:g}",
            "reference": round(float(x), 4),
            "current": round(float(y), 4),
        }
        for lo, hi, x, y in zip(edges[:-1], edges[1:], e, a)
    ]
    return _psi(e, a), bins


def psi_categorical(ref: pd.Series, cur: pd.Series) -> tuple[float, list]:
    ref, cur = ref.dropna().astype(str), cur.dropna().astype(str)
    cats = sorted(set(ref) | set(cur))
    e = ref.value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy()
    a = cur.value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy()
    bins = [
        {"bin": c, "reference": round(float(x), 4), "current": round(float(y), 4)}
        for c, x, y in zip(cats, e, a)
    ]
    return _psi(e, a), bins


def status_for(psi: float, p: dict) -> str:
    return "major" if psi > p["psi_fail"] else "moderate" if psi > p["psi_warn"] else "stable"


def drift_report(ref: pd.DataFrame, cur: pd.DataFrame, p: dict, label: str = "") -> dict:
    report = {
        "comparison": label,
        "n_reference": len(ref),
        "n_current": len(cur),
        "thresholds": {"warn": p["psi_warn"], "fail": p["psi_fail"]},
        "features": {},
    }
    if min(len(ref), len(cur)) < p["min_rows"]:
        report.update(
            status="insufficient_data",
            drift_detected=False,
            max_psi=None,
            note=f"need at least {p['min_rows']} rows in each window",
        )
        return report
    for col in NUMERIC + CATEGORICAL:
        if col not in ref or col not in cur:
            continue
        psi, bins = (
            psi_numeric(ref[col], cur[col], p["n_bins"])
            if col in NUMERIC
            else psi_categorical(ref[col], cur[col])
        )
        report["features"][col] = {
            "psi": round(psi, 4),
            "status": status_for(psi, p),
            "bins": bins,
        }
    worst = max(report["features"].items(), key=lambda kv: kv[1]["psi"])
    report["max_psi"] = worst[1]["psi"]
    report["worst_feature"] = worst[0]
    report["status"] = status_for(report["max_psi"], p)
    report["drift_detected"] = report["status"] == "major"
    return report


def to_markdown(r: dict) -> str:
    lines = [
        f"# Drift report: {r['comparison']}",
        "",
        f"Reference rows: {r['n_reference']:,} · Current rows: {r['n_current']:,}",
        f"Overall: **{r['status']}**"
        + (
            f" (max PSI {r['max_psi']} on `{r['worst_feature']}`)"
            if r.get("max_psi") is not None
            else ""
        ),
        (
            f"Thresholds: moderate > {r['thresholds']['warn']}, major >"
            f" {r['thresholds']['fail']}"
        ),
        "",
    ]
    if r["features"]:
        lines += ["| Feature | PSI | Status |", "|---|---|---|"]
        for name, f in sorted(r["features"].items(), key=lambda kv: -kv[1]["psi"]):
            lines.append(f"| {name} | {f['psi']} | {f['status']} |")
    else:
        lines.append(r.get("note", ""))
    return "\n".join(lines) + "\n"


def _read(path: Path) -> pd.DataFrame:
    return (
        pd.read_parquet(path)
        if path.suffix == ".parquet"
        else pd.read_csv(path, parse_dates=["date"])
    )


def main(argv: list[str] | None = None) -> dict:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--processed-dir", default="processed")
    ap.add_argument(
        "--current",
        help="interactions file (parquet/csv) to compare against all of data-v1",
    )
    ap.add_argument("--report-dir", default="reports")
    args = ap.parse_args(argv)
    p = load_params()["drift"]
    d = Path(args.processed_dir)
    recipes = pd.read_parquet(d / "recipes.parquet")
    interactions = pd.read_parquet(d / "interactions.parquet")

    feedback_file = d / "feedback_interactions.parquet"
    feedback = pd.read_parquet(feedback_file) if feedback_file.exists() else None

    if args.current:
        ref = build_profile(interactions, recipes)
        cur = build_profile(_read(Path(args.current)), recipes)
        label = f"data-v1 vs {Path(args.current).name}"
    elif feedback is not None and len(feedback) >= p["min_rows"]:
        # Normal mode once the app has enough ratings: new feedback vs all data
        ref = build_profile(interactions, recipes)
        cur = build_profile(feedback, recipes)
        label = "data-v1 vs app feedback"
    else:
        split = pd.Timestamp(p["split_date"])
        ref = build_profile(interactions[interactions["date"] < split], recipes)
        cur = build_profile(interactions[interactions["date"] >= split], recipes)
        label = f"reviews before {p['split_date']} vs from {p['split_date']}"

    report = drift_report(ref, cur, p, label)
    out = Path(args.report_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "drift_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out / "drift_report.md").write_text(to_markdown(report), encoding="utf-8")
    write_drift_metrics(report, out / "drift.prom")
    write_evidently_html(ref, cur, out / "drift_evidently.html", label)
    print(to_markdown(report))
    return report


# ------------------------------------------------------------------ Evidently
def write_evidently_html(
    ref: pd.DataFrame, cur: pd.DataFrame, path: Path, label: str, max_rows: int = 50_000
) -> bool:
    """Visual drift report with Evidently (charts per feature).

    The pass/fail decision stays with PSI above,
    so the decision does not depend on Evidently's version-specific defaults."""
    cols = [c for c in NUMERIC + CATEGORICAL if c in ref and c in cur]
    try:
        from evidently.metric_preset import DataDriftPreset
        from evidently.report import Report
    except ImportError:
        path.write_text(
            f"<html><body><h1>Drift: {label}</h1><p>Evidently is not installed (pip"
            " install evidently==0.4.40). The PSI report in drift_report.md is the"
            " decision.</p></body></html>",
            encoding="utf-8",
        )
        return False
    if min(len(ref), len(cur)) == 0:
        path.write_text(
            f"<html><body><h1>Drift: {label}</h1><p>Not enough data.</p></body></html>",
            encoding="utf-8",
        )
        return False
    r = ref[cols].sample(min(len(ref), max_rows), random_state=0)
    c = cur[cols].sample(min(len(cur), max_rows), random_state=0)
    for col in CATEGORICAL:
        if col in cols:
            r[col], c[col] = r[col].astype(str), c[col].astype(str)
    rep = Report(metrics=[DataDriftPreset()])
    rep.run(reference_data=r, current_data=c)
    rep.save_html(str(path))
    return True


# ------------------------------------------------------------------ Prometheus
# Names follow the schedule's default contract ({service}_...). If E's /metrics
# contract uses other names, change them here only.
METRIC_PREFIX = "data_drift"


def drift_metrics_text(report: dict, timestamp: float | None = None) -> str:
    """Drift result in Prometheus text format (textfile collector or /metrics)."""
    import time

    ts = timestamp if timestamp is not None else time.time()
    status_code = {"stable": 0, "moderate": 1, "major": 2, "insufficient_data": -1}[
        report["status"]
    ]
    lines = [
        (
            f"# HELP {METRIC_PREFIX}_detected 1 if the latest drift report found major"
            " drift, else 0."
        ),
        f"# TYPE {METRIC_PREFIX}_detected gauge",
        f"{METRIC_PREFIX}_detected {int(bool(report['drift_detected']))}",
        (f"# HELP {METRIC_PREFIX}_status 0 stable, 1 moderate, 2 major, -1" " insufficient data."),
        f"# TYPE {METRIC_PREFIX}_status gauge",
        f"{METRIC_PREFIX}_status {status_code}",
        (f"# HELP {METRIC_PREFIX}_max_psi Highest PSI across features in the latest" " report."),
        f"# TYPE {METRIC_PREFIX}_max_psi gauge",
        (
            f"{METRIC_PREFIX}_max_psi"
            f" {report['max_psi'] if report.get('max_psi') is not None else 'NaN'}"
        ),
        f"# HELP {METRIC_PREFIX}_feature_psi PSI per feature in the latest report.",
        f"# TYPE {METRIC_PREFIX}_feature_psi gauge",
        *[
            f'{METRIC_PREFIX}_feature_psi{{feature="{k}"}} {v["psi"]}'
            for k, v in sorted(report["features"].items())
        ],
        (
            f"# HELP {METRIC_PREFIX}_current_rows Rows in the current window of the"
            " latest report."
        ),
        f"# TYPE {METRIC_PREFIX}_current_rows gauge",
        f"{METRIC_PREFIX}_current_rows {report['n_current']}",
        (
            f"# HELP {METRIC_PREFIX}_last_run_timestamp_seconds Unix time of the latest"
            " drift report."
        ),
        f"# TYPE {METRIC_PREFIX}_last_run_timestamp_seconds gauge",
        f"{METRIC_PREFIX}_last_run_timestamp_seconds {ts:.0f}",
    ]
    return "\n".join(lines) + "\n"


def write_drift_metrics(report: dict, path: Path) -> None:
    tmp = path.with_suffix(".prom.tmp")
    tmp.write_text(drift_metrics_text(report), encoding="utf-8")
    tmp.replace(path)  # atomic, so Prometheus never reads a half-written file


if __name__ == "__main__":
    main()
