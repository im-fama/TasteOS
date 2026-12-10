"""Extra datasets (Indian Food, TheMealDB), time-based split and the EDA stage."""

import json

import pandas as pd
import pytest
from tasteos_data import clean, eda, external, ingest, schema, split


def _indian_csv(path):
    rows = [
        (
            1,
            "Masala Karela Recipe",
            (
                "1 tablespoon Red Chilli powder,6 Karela (Bitter Gourd),1 Onion -"
                " thinly sliced,Salt - to taste,2 tablespoon Gram flour (besan)"
            ),
            45,
            "Indian",
            "Side Dish",
            "Diabetic Friendly",
        ),
        (
            2,
            "Chicken Karahi",
            (
                "500 grams Chicken,2 Tomatoes - chopped,1 tablespoon Ginger,4 cloves"
                " Garlic,2 Green Chillies"
            ),
            40,
            "Pakistani",
            "Main Course",
            "Non Vegeterian",
        ),
        (
            3,
            "Palak Paneer",
            (
                "200 grams Paneer,2 bunches Palak (Spinach),1 cup Dahi (Curd),1"
                " teaspoon Jeera (Cumin seeds)"
            ),
            35,
            "North Indian Recipes",
            "Lunch",
            "Vegetarian",
        ),
        (
            4,
            "Egg Curry",
            "4 Eggs - boiled,2 Onions,1 teaspoon Haldi",
            30,
            "Indian",
            "Dinner",
            "Eggetarian",
        ),
        (
            5,
            "Prawn Masala",
            "250 grams Prawns,1 Onion,2 Tomatoes",
            30,
            "Kerala Recipes",
            "Main Course",
            "Vegetarian",
        ),  # mislabelled on purpose
        (
            6,
            "Plain Water",
            "Water",
            1,
            "Indian",
            "Drink",
            "Vegan",
        ),  # dropped: 1 ingredient
    ]
    pd.DataFrame(
        rows,
        columns=[
            "Srno",
            "TranslatedRecipeName",
            "TranslatedIngredients",
            "TotalTimeInMins",
            "Cuisine",
            "Course",
            "Diet",
        ],
    ).assign(TranslatedInstructions="Cook it.", URL="https://example.org").to_csv(path, index=False)


def _mealdb_json(path):
    meals = [
        {
            "idMeal": "52772",
            "strMeal": "Teriyaki Chicken Casserole",
            "strCategory": "Chicken",
            "strArea": "Japanese",
            "strInstructions": "Bake.",
            "strIngredient1": "soy sauce",
            "strMeasure1": "3/4 cup",
            "strIngredient2": "water",
            "strMeasure2": "1/2 cup",
            "strIngredient3": "brown sugar",
            "strMeasure3": "1/4 cup",
            "strIngredient4": "chicken breasts",
            "strMeasure4": "2",
            "strIngredient5": "",
            "strMeasure5": "",
        },
        {
            "idMeal": "52807",
            "strMeal": "Baingan Bharta",
            "strCategory": "Vegetarian",
            "strArea": "Indian",
            "strInstructions": "Roast.",
            "strIngredient1": "Aubergine",
            "strMeasure1": "1 large",
            "strIngredient2": "Onion",
            "strMeasure2": "½ cup",
            "strIngredient3": "Tomatoes",
            "strMeasure3": "1 cup",
            "strIngredient4": None,
            "strMeasure4": None,
        },
    ]
    path.write_text(json.dumps({"meals": meals}), encoding="utf-8")


@pytest.fixture
def ext_dir(tmp_path):
    d = tmp_path / "external"
    d.mkdir()
    _indian_csv(d / "IndianFoodDatasetCSV.csv")
    _mealdb_json(d / "themealdb_meals.json")
    return d


@pytest.fixture
def params(monkeypatch):
    p = {
        "external": {"min_rows": {"indian_food": 3, "themealdb": 2}},
        "split": {
            "train_frac": 0.6,
            "val_frac": 0.2,
            "feedback_to_train": True,
            "min_history": 2,
        },
        "eda": {"top_n": 10},
    }
    for mod in (external, split, eda):
        monkeypatch.setattr(mod, "load_params", lambda: p)
    return p


def test_external_catalogue(ext_dir, tmp_path, params):
    assert (
        external.main(
            [
                "--external-dir",
                str(ext_dir),
                "--out-dir",
                str(tmp_path / "p"),
                "--report-dir",
                str(tmp_path / "r"),
            ]
        )
        == 0
    )
    cat = pd.read_parquet(tmp_path / "p" / "catalogue_extra.parquet").set_index("recipe_id")
    schema.validate(
        cat.reset_index().assign(
            **{
                c: lambda df, c=c: df[c].map(list)
                for c in ("ingredients", "ingredients_raw", "allergens")
            }
        ),
        "catalogue_extra",
    )
    assert len(cat) == 5 + 2  # 6 Indian minus 1 dropped, + 2 TheMealDB
    karahi = cat.loc[external.INDIAN_ID_OFFSET + 2]
    assert list(karahi["ingredients"]) == [
        "chicken",
        "tomato",
        "ginger",
        "garlic",
        "green chili",
    ]
    assert (
        karahi["cuisine"] == "pakistani" and karahi["course"] == "main-dish" and karahi["is_halal"]
    )
    assert not karahi["is_vegetarian"]
    palak = cat.loc[external.INDIAN_ID_OFFSET + 3]
    assert (
        "yogurt" in list(palak["ingredients"])
        and "cumin" in list(palak["ingredients"])
        and palak["is_vegetarian"]
    )
    teriyaki = cat.loc[external.MEALDB_ID_OFFSET + 52772]
    assert set(teriyaki["allergens"]) >= {"soy", "gluten"} and teriyaki["cuisine"] == "japanese"
    assert "eggplant" in list(cat.loc[external.MEALDB_ID_OFFSET + 52807]["ingredients"])


def test_tagger_crosscheck_flags_disagreement(ext_dir, tmp_path, params):
    external.main(
        [
            "--external-dir",
            str(ext_dir),
            "--out-dir",
            str(tmp_path / "p"),
            "--report-dir",
            str(tmp_path / "r"),
        ]
    )
    cc = json.loads((tmp_path / "r" / "tagger_crosscheck.json").read_text(encoding="utf-8"))
    # "Diabetic Friendly" is not a diet label, so 4 rows are checked;
    # only the mislabelled prawn dish disagrees
    assert cc["n"] == 4 and cc["accuracy"] == 0.75
    assert cc["confusion"]["veg_called_nonveg (over-cautious)"] == 1


def test_missing_external_files_are_skipped(tmp_path, params):
    (tmp_path / "empty").mkdir()
    assert (
        external.main(
            [
                "--external-dir",
                str(tmp_path / "empty"),
                "--out-dir",
                str(tmp_path / "p"),
                "--report-dir",
                str(tmp_path / "r"),
            ]
        )
        == 0
    )
    assert len(pd.read_parquet(tmp_path / "p" / "catalogue_extra.parquet")) == 0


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
    clean.main(["--in-dir", str(tmp_path / "i"), "--out-dir", str(tmp_path / "proc")])
    return tmp_path / "proc"


def test_time_split_has_no_leakage(processed, tmp_path, params):
    s = split.main(["--processed-dir", str(processed), "--report-dir", str(tmp_path / "r")])
    tr, va, te = (
        pd.read_parquet(processed / "splits" / f"{n}.parquet") for n in ("train", "val", "test")
    )
    assert len(tr) + len(va) + len(te) == len(pd.read_parquet(processed / "interactions.parquet"))
    assert tr["date"].max() < va["date"].min() and va["date"].max() < te["date"].min()
    assert s["cold_start_test"]["users"] == te["user_id"].nunique()


def test_feedback_goes_to_train_only(processed, tmp_path, params):
    fb = pd.DataFrame(
        {
            "user_id": [10_000_000_001],
            "recipe_id": [1],
            "date": [pd.Timestamp("2026-12-01")],
            "rating": [5.0],
            "review": [""],
        }
    )
    fb.to_parquet(processed / "feedback_interactions.parquet", index=False)
    s = split.main(["--processed-dir", str(processed), "--report-dir", str(tmp_path / "r")])
    assert s["feedback_rows_in_train"] == 1
    te = pd.read_parquet(processed / "splits" / "test.parquet")
    assert 10_000_000_001 not in set(te["user_id"])


def test_eda_writes_figures_and_summary(processed, ext_dir, tmp_path, params):
    external.main(
        [
            "--external-dir",
            str(ext_dir),
            "--out-dir",
            str(processed),
            "--report-dir",
            str(tmp_path / "r"),
        ]
    )
    split.main(["--processed-dir", str(processed), "--report-dir", str(tmp_path / "r")])
    S = eda.main(["--processed-dir", str(processed), "--report-dir", str(tmp_path / "r")])
    out = tmp_path / "r" / "eda"
    assert len(S["figures"]) >= 11 and all((out / f).exists() for f in S["figures"])
    md = (out / "EDA.md").read_text(encoding="utf-8")
    assert "Branch rule" not in md and "How sparse are ratings?" in md
    assert S["cuisines"]["recipes_by_source"]["Indian Food"] == 5
    assert S["ingredients"]["unique_after_normalisation"] <= S["ingredients"]["unique_raw_strings"]
