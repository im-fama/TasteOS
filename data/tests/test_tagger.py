import pytest
from tasteos_data.tagger import find_violations, tag_ingredient, tag_recipe


@pytest.mark.parametrize(
    "ingredient, expected",
    [
        ("chicken breasts", {"meat"}),
        ("vegetable broth", set()),
        ("chicken broth", {"meat"}),
        ("eggplant", set()),
        ("eggs", {"egg"}),
        ("coconut milk", set()),
        ("whole milk", {"dairy"}),
        ("peanut butter", {"nuts"}),
        ("unsalted butter", {"dairy"}),
        ("butternut squash", set()),
        ("nutmeg", set()),
        ("water chestnuts", set()),
        ("walnuts", {"nuts"}),
        ("all-purpose flour", {"gluten"}),
        ("almond flour", {"nuts"}),
        ("rice noodles", set()),
        ("soy sauce", {"gluten"}),
        ("tamari", set()),
        ("worcestershire sauce", {"fish"}),
        ("honey", {"honey"}),
        ("honeydew melon", set()),
        ("cream of tartar", set()),
        ("hamburger buns", {"gluten"}),
        ("swiss chard", set()),
        ("butter and coconut milk", {"dairy"}),  # an exception must not hide a real match
    ],
)
def test_tag_ingredient(ingredient, expected):
    assert tag_ingredient(ingredient) == expected


def test_vegan_recipe_flags():
    flags = tag_recipe(["lentils", "carrots", "vegetable broth", "olive oil"])
    assert flags["is_vegan"] and flags["is_vegetarian"] and flags["is_gluten_free"]


def test_honey_breaks_vegan_not_vegetarian():
    flags = tag_recipe(["apples", "honey"])
    assert flags["is_vegetarian"] and not flags["is_vegan"]


def test_find_violations_for_guardrail():
    v = find_violations(["tofu", "soy sauce", "parmesan cheese"], "vegan")
    assert v == [("parmesan cheese", "dairy")]
    assert find_violations(["tofu", "soy sauce"], "gluten_free") == [("soy sauce", "gluten")]


def test_unknown_diet_raises():
    with pytest.raises(ValueError):
        find_violations(["x"], "keto")
