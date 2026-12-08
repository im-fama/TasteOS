import json

import pandas as pd
import pytest
from tasteos_data import clean, ingest, validate

RAW_P = dict(
    min_raw_recipes=5,
    min_raw_interactions=10,
    max_duplicate_ids=0,
    min_parse_rate=0.8,
    max_bad_rate=0.01,
)
PROC_P = dict(
    recipes_rows_range=[1, 10],
    min_processed_interactions=3,
    mean_rating_range=[3.0, 5.0],
    diet_flag_rate_ranges={"is_vegetarian": [0.1, 0.9]},
)


def _raw(raw_dir):
    return pd.read_csv(raw_dir / "RAW_recipes.csv"), pd.read_csv(raw_dir / "RAW_interactions.csv")


def _failed(checks):
    return {c.name for c in checks if not c.passed}


def test_good_raw_passes(raw_dir):
    assert _failed(validate.check_raw(*_raw(raw_dir), RAW_P)) == set()


def test_catches_bad_ratings(raw_dir):
    r, i = _raw(raw_dir)
    i.loc[:3, "rating"] = 9
    assert "rating_in_0_to_5" in _failed(validate.check_raw(r, i, RAW_P))


def test_catches_missing_column(raw_dir):
    r, i = _raw(raw_dir)
    assert _failed(validate.check_raw(r.drop(columns=["nutrition"]), i, RAW_P)) == {
        "recipes_columns_present"
    }


def test_catches_broken_lists_and_dates(raw_dir):
    r, i = _raw(raw_dir)
    r["ingredients"] = "garbage"
    i["date"] = "not a date"
    failed = _failed(validate.check_raw(r, i, RAW_P))
    assert {"ingredients_parseable", "interactions.date_parseable"} <= failed


def test_cli_writes_report_and_exit_code(raw_dir, tmp_path, monkeypatch):
    monkeypatch.setattr(validate, "load_params", lambda: {"validate": RAW_P})
    assert validate.main(["raw", "--raw-dir", str(raw_dir), "--report-dir", str(tmp_path)]) == 0
    i = pd.read_csv(raw_dir / "RAW_interactions.csv")
    i.loc[:5, "rating"] = 7
    i.to_csv(raw_dir / "RAW_interactions.csv", index=False)
    assert validate.main(["raw", "--raw-dir", str(raw_dir), "--report-dir", str(tmp_path)]) == 1
    report = json.loads((tmp_path / "validation_raw.json").read_text(encoding="utf-8"))
    assert report["passed"] is False and report["n_failed"] >= 1


@pytest.fixture
def processed(raw_dir, tmp_path):
    ingest.main(
        [
            "--raw-dir",
            str(raw_dir),
            "--out-dir",
            str(tmp_path / "i"),
            "--n-recipes",
            "7",
        ]
    )
    clean.main(["--in-dir", str(tmp_path / "i"), "--out-dir", str(tmp_path / "p")])
    return pd.read_parquet(tmp_path / "p" / "recipes.parquet"), pd.read_parquet(
        tmp_path / "p" / "interactions.parquet"
    )


def test_good_processed_passes(processed):
    assert _failed(validate.check_processed(*processed, PROC_P)) == set()


def test_catches_orphan_interaction(processed):
    r, i = processed
    i.loc[0, "recipe_id"] = 999999
    assert "no_orphan_interactions" in _failed(validate.check_processed(r, i, PROC_P))


def test_pandera_catches_bad_values(processed):
    from tasteos_data import pandera_schemas

    r, i = processed
    assert pandera_schemas.validate(r, "recipes")[0]
    r.loc[0, "calories"] = -1.0
    ok, msg = pandera_schemas.validate(r, "recipes")
    assert not ok and "calories" in msg
    i2 = pd.concat([i, i.head(1)], ignore_index=True)
    assert not pandera_schemas.validate(i2, "interactions")[0]  # duplicate (user, recipe)
