import numpy as np
import pandas as pd
import pytest
from tasteos_data import drift

P = dict(n_bins=10, psi_warn=0.10, psi_fail=0.25, min_rows=50)


def _profile(n, vegan_share, minutes_mean, seed):
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "minutes": rng.normal(minutes_mean, 10, n).clip(1),
            "calories": rng.normal(400, 80, n).clip(0),
            "n_ingredients": rng.integers(3, 15, n),
            "protein_pdv": rng.normal(30, 10, n).clip(0),
            "sugar_pdv": rng.normal(20, 10, n).clip(0),
            "rating": rng.choice([3, 4, 5], n, p=[0.1, 0.3, 0.6]).astype(float),
            "cuisine": rng.choice(["italian", "indian", "mexican"], n),
            "course": rng.choice(["main-dish", "desserts"], n),
            "is_vegan": rng.random(n) < vegan_share,
            "is_vegetarian": rng.random(n) < 0.4,
            "is_gluten_free": rng.random(n) < 0.3,
        }
    )


def test_psi_worked_example():
    # e = [0.5, 0.5], a = [0.25, 0.75]  ->  (-0.25)ln(0.5) + (0.25)ln(1.5) = 0.2747
    assert drift._psi(np.array([0.5, 0.5]), np.array([0.25, 0.75])) == pytest.approx(
        0.2747, abs=1e-4
    )


def test_same_distribution_is_stable():
    r = drift.drift_report(_profile(5000, 0.1, 40, 1), _profile(5000, 0.1, 40, 2), P)
    assert r["status"] == "stable" and not r["drift_detected"]


def test_vegan_cohort_shift_is_detected():
    r = drift.drift_report(_profile(5000, 0.1, 40, 1), _profile(2000, 0.8, 40, 2), P)
    assert r["drift_detected"] and r["worst_feature"] == "is_vegan"


def test_numeric_shift_is_detected():
    r = drift.drift_report(_profile(5000, 0.1, 40, 1), _profile(2000, 0.1, 90, 2), P)
    assert r["features"]["minutes"]["status"] == "major"


def test_insufficient_data():
    r = drift.drift_report(_profile(5000, 0.1, 40, 1), _profile(10, 0.1, 40, 2), P)
    assert r["status"] == "insufficient_data" and r["drift_detected"] is False


def test_markdown_renders():
    r = drift.drift_report(_profile(500, 0.1, 40, 1), _profile(500, 0.5, 40, 2), P, "test")
    md = drift.to_markdown(r)
    assert "| is_vegan |" in md and "Drift report: test" in md
