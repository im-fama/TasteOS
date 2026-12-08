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
        ("soy sauce", {"gluten", "soy"}),
        ("tamari", {"soy"}),
        ("worcestershire sauce", {"fish"}),
        ("honey", {"honey"}),
        ("honeydew melon", set()),
        ("cream of tartar", set()),
        ("hamburger buns", {"gluten"}),
        ("swiss chard", set()),
        (
            "butter and coconut milk",
            {"dairy"},
        ),  # an exception must not hide a real match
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


@pytest.mark.parametrize(
    "ingredient, expected_cats",
    [
        ("shrimp", {"shellfish"}),
        ("oyster sauce", {"shellfish"}),
        ("oyster mushrooms", set()),
        ("firm tofu", {"soy"}),
        ("tahini", {"sesame"}),
        ("dry white wine", {"haram"}),
        ("red wine vinegar", set()),
        ("bacon", {"meat", "haram"}),
        ("turkey bacon", {"meat"}),
        ("chicken sausage", {"meat"}),
        ("gelatin", {"meat", "haram"}),
        ("vanilla extract", set()),
        ("ginger ale", set()),
        ("portobello mushrooms", set()),
    ],
)
def test_new_categories(ingredient, expected_cats):
    assert tag_ingredient(ingredient) == expected_cats


def test_halal_flag():
    assert tag_recipe(["chicken", "rice", "onion"])["is_halal"]
    assert not tag_recipe(["pork chops", "apples"])["is_halal"]
    assert not tag_recipe(["beef", "red wine"])["is_halal"]


def test_allergens_list():
    from tasteos_data.tagger import allergens

    assert allergens(["shrimp", "soy sauce", "sesame oil", "butter"]) == [
        "gluten",
        "dairy",
        "soy",
        "sesame",
        "shellfish",
    ]
    assert allergens(["rice", "carrots"]) == []


def test_shellfish_breaks_vegetarian():
    assert not tag_recipe(["shrimp", "rice"])["is_vegetarian"]


# Regression cases from the hand spot-check (reports/spotcheck): each was tagged as
# fitting a diet it breaks.
@pytest.mark.parametrize(
    "ingredients, flag",
    [
        (["2 Gelatine Leafs", "350g Raspberries"], "is_vegetarian"),
        (["salad dressing", "vinegar", "sugar", "celery seed"], "is_vegan"),
        (["banana", "low-fat graham crackers", "fat-free cool whip"], "is_vegan"),
        (["fat-free vanilla pudding"], "is_vegan"),
        (["breadsticks", "parmesan cheese"], "is_gluten_free"),
        (["4 Tawa Paratha - leftover or fresh", "2 teaspoons Ghee"], "is_gluten_free"),
        (["2 cups whole wheat atta", "water"], "is_gluten_free"),
    ],
)
def test_spotcheck_unsafe_errors_fixed(ingredients, flag):
    assert tag_recipe(ingredients)[flag] is False


@pytest.mark.parametrize(
    "ingredients, flag",
    [
        (["rice flour", "akki roti"], "is_gluten_free"),
        (["rice vermicelli", "carrot"], "is_gluten_free"),
        (["ranch style beans", "onion"], "is_vegan"),
        (["rotisserie seasoning", "potato"], "is_gluten_free"),
    ],
)
def test_new_rules_do_not_overreach(ingredients, flag):
    assert tag_recipe(ingredients)[flag] is True
