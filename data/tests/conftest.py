"""Builds a tiny raw dataset in the Food.com RAW_* format, with known edge cases."""

import pandas as pd
import pytest


def _recipe(rid, name, ingredients, minutes=30, nutrition=None, steps=None, tags=None):
    nutrition = nutrition or [250.0, 10.0, 5.0, 8.0, 12.0, 6.0, 3.0]
    steps = steps or ["mix everything", "cook  until done"]
    tags = tags or ["30-minutes-or-less", "main-dish", "italian"]
    return {
        "name": name,
        "id": rid,
        "minutes": minutes,
        "contributor_id": 1000 + rid,
        "submitted": "2005-06-01",
        "tags": str(tags),
        "nutrition": str(nutrition),
        "n_steps": len(steps),
        "steps": str(steps),
        "description": "a  tasty dish",
        "ingredients": str(ingredients),
        "n_ingredients": len(ingredients),
    }


@pytest.fixture
def raw_dir(tmp_path):
    recipes = [
        _recipe(
            1,
            "Vegan  Lentil Soup",
            ["lentils", "carrots", "vegetable broth", "olive oil"],
            tags=["soups-stews", "indian"],
        ),
        _recipe(
            2,
            "chicken alfredo",
            ["chicken breast", "fettuccine", "heavy cream", "parmesan cheese"],
        ),
        _recipe(3, "typo time", ["flour", "sugar"], minutes=1051200),  # dropped: minutes
        _recipe(
            4,
            "calorie bomb",
            ["butter", "sugar"],
            nutrition=[434360.0, 1, 1, 1, 1, 1, 1],
        ),  # dropped: calories
        _recipe(5, "one thing", ["water"]),  # dropped: 1 ingredient
        _recipe(6, "fruit salad", ["apples", "bananas", "honey"], tags=["salads"]),
        _recipe(7, "unpopular", ["rice", "beans"]),  # 0 interactions -> cut by top-N
    ]
    recipes.append(
        {**_recipe(8, "broken", ["a", "b"]), "ingredients": "not a list ["}
    )  # dropped: unparseable
    interactions = [
        # recipe 1: 4 interactions incl. a duplicate pair and a stars-less review (0)
        (10, 1, "2010-01-01", 5, "great"),
        (11, 1, "2010-01-02", 4, "good"),
        (12, 1, "2010-01-03", 0, "no stars given"),
        (10, 1, "2011-01-01", 3, "changed my mind"),
        (10, 2, "2010-02-01", 5, None),
        (11, 2, "2010-02-02", 4, "ok"),
        (13, 2, "2010-02-03", 2, "meh"),
        (10, 3, "2010-03-01", 5, "x"),
        (11, 3, "2010-03-01", 5, "x"),
        (10, 4, "2010-03-01", 5, "x"),
        (11, 4, "2010-03-01", 5, "x"),
        (10, 5, "2010-03-01", 5, "x"),
        (11, 5, "2010-03-01", 5, "x"),
        (10, 6, "2010-04-01", 4, "fresh"),
        (14, 6, "2010-04-02", 5, "yum"),
        (10, 8, "2010-03-01", 5, "x"),
    ]
    d = tmp_path / "raw"
    d.mkdir()
    pd.DataFrame(recipes).to_csv(d / "RAW_recipes.csv", index=False)
    pd.DataFrame(interactions, columns=["user_id", "recipe_id", "date", "rating", "review"]).to_csv(
        d / "RAW_interactions.csv", index=False
    )
    return d
