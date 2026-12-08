import json

import pandas as pd
import pytest
from tasteos_data import clean, ingest, schema


@pytest.fixture
def processed(raw_dir, tmp_path):
    interim, out = tmp_path / "interim", tmp_path / "processed"
    ingest.main(["--raw-dir", str(raw_dir), "--out-dir", str(interim), "--n-recipes", "7"])
    clean.main(["--in-dir", str(interim), "--out-dir", str(out)])
    return out


def test_subset_keeps_most_interacted(raw_dir, tmp_path):
    ingest.main(
        [
            "--raw-dir",
            str(raw_dir),
            "--out-dir",
            str(tmp_path / "i"),
            "--n-recipes",
            "2",
        ]
    )
    ids = pd.read_csv(tmp_path / "i" / "recipes_subset.csv")["id"].tolist()
    assert ids == [1, 2]  # 4 and 3 interactions


def test_subset_is_deterministic(raw_dir, tmp_path):
    for name in ("a", "b"):
        ingest.main(
            [
                "--raw-dir",
                str(raw_dir),
                "--out-dir",
                str(tmp_path / name),
                "--n-recipes",
                "5",
            ]
        )
    a = (tmp_path / "a" / "recipes_subset.csv").read_text(encoding="utf-8")
    assert a == (tmp_path / "b" / "recipes_subset.csv").read_text(encoding="utf-8")


def test_outputs_match_schema(processed):
    r = pd.read_parquet(processed / "recipes.parquet")
    i = pd.read_parquet(processed / "interactions.parquet")
    # parquet returns numpy arrays for list columns; convert back before validating
    for c in ("tags", "ingredients", "steps"):
        r[c] = r[c].map(list)
    schema.validate(r, "recipes")
    schema.validate(i, "interactions")


def test_bad_rows_dropped(processed):
    ids = set(pd.read_parquet(processed / "recipes.parquet")["recipe_id"])
    assert ids == {1, 2, 6}
    stats = json.loads((processed / "stats.json").read_text(encoding="utf-8"))
    d = stats["rows_dropped"]
    assert d["recipes:minutes_out_of_range"] == 1
    assert d["recipes:nutrition_outlier"] == 1
    assert d["recipes:ingredient_count_out_of_range"] == 1
    assert d["recipes:unparseable_list"] == 1


def test_interactions_cleaned(processed):
    i = pd.read_parquet(processed / "interactions.parquet")
    assert not i.duplicated(["user_id", "recipe_id"]).any()
    latest = i[(i.user_id == 10) & (i.recipe_id == 1)].iloc[0]
    assert latest["rating"] == 3  # latest of the duplicate pair kept
    no_stars = i[(i.user_id == 12) & (i.recipe_id == 1)].iloc[0]
    assert pd.isna(no_stars["rating"])  # raw 0 -> null
    assert set(i["recipe_id"]) <= {1, 2, 6}


def test_text_normalised_and_flags(processed):
    r = pd.read_parquet(processed / "recipes.parquet").set_index("recipe_id")
    assert r.loc[1, "name"] == "vegan lentil soup"
    assert r.loc[1, "is_vegan"] and not r.loc[2, "is_vegetarian"]
    assert r.loc[1, "cuisine"] == "indian" and r.loc[1, "course"] == "soups-stews"
    assert r.loc[1, "n_ratings"] == 2 and r.loc[1, "avg_rating"] == pytest.approx(3.5)


def test_validate_catches_broken_file(processed):
    r = pd.read_parquet(processed / "recipes.parquet")
    r.loc[0, "calories"] = -5
    with pytest.raises(schema.SchemaError, match="calories"):
        schema.validate(r, "recipes")
