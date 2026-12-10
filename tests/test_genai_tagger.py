import pytest
from tasteos_api.adapters.tagger import DIETS, find_violations

from genai.service import DIET_CATEGORIES, _diet_tags, _guardrail


@pytest.mark.parametrize(
    ("ingredient", "diet"),
    [
        ("gelatine", "vegetarian"),
        ("salad dressing", "vegan"),
        ("Cool Whip", "vegan"),
        ("breadsticks", "gluten_free"),
        ("paratha", "gluten_free"),
    ],
)
def test_updated_tagger_catches_unsafe_ingredients(ingredient, diet):
    assert find_violations([ingredient], diet)


def test_diet_categories_follow_tagger_diets():
    assert DIET_CATEGORIES["vegan"] == DIETS["vegan"]
    assert DIET_CATEGORIES["vegetarian"] == DIETS["vegetarian"]
    assert DIET_CATEGORIES["halal"] == DIETS["halal"] == {"haram"}
    assert "shellfish" in DIET_CATEGORIES["vegan"]
    assert "shellfish" in DIET_CATEGORIES["vegetarian"]


def test_halal_allows_chicken_and_blocks_haram_ingredients():
    assert "halal" in _diet_tags(["chicken"])

    modified = {"ingredients": ["chicken"], "steps": ["Cook"]}
    result = _guardrail({"name": "Chicken"}, modified, {"diets": ["halal"]})
    assert result["passed"]

    modified = {"ingredients": ["pork"], "steps": ["Cook"]}
    result = _guardrail({"name": "Pork"}, modified, {"diets": ["halal"]})
    assert not result["passed"]
    assert "haram" in result["violations"][0]
