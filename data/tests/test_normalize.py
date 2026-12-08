import pytest
from tasteos_data.normalize import (
    normalize_ingredient,
    normalize_list,
    parse_ingredient,
)


@pytest.mark.parametrize(
    "text, qty, unit, name",
    [
        ("2 cups chopped onion", 2.0, "cup", "onion"),
        ("2 1/2 cups finely chopped onions", 2.5, "cup", "onion"),
        ("1/2 tsp haldi", 0.5, "tsp", "turmeric"),
        ("½ cup dahi", 0.5, "cup", "yogurt"),
        ("200 g paneer, cubed", 200.0, "g", "paneer"),
        ("1-2 green chillies", 1.5, None, "green chili"),
        ("3 large tomatoes", 3.0, None, "tomato"),
        ("a pinch of salt", 1.0, "pinch", "salt"),
        ("Salt to taste", None, None, "salt"),
        ("1 tbsp oil", 1.0, "tbsp", "vegetable oil"),
        ("4 cloves of garlic, minced", 4.0, "clove", "garlic"),
        ("1 cup fresh coriander leaves (dhania)", 1.0, "cup", "coriander"),
        ("2 potatoes (aloo), boiled", 2.0, None, "potato"),
        ("1 can (400g) chickpeas, drained", 1.0, "can", "chickpea"),
        ("Kasuri Methi", None, None, "dried fenugreek leaves"),
    ],
)
def test_parse(text, qty, unit, name):
    p = parse_ingredient(text)
    assert (p.quantity, p.unit, p.name) == (qty, unit, name)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("berries", "berry"),
        ("peaches", "peach"),
        ("oats", "oats"),
        ("lentils", "lentils"),
        ("bay leaves", "bay leaf"),
        ("asparagus", "asparagus"),
        ("eggs", "egg"),
        ("cilantro", "coriander"),
        ("brinjal", "eggplant"),
        ("scallions", "green onion"),
    ],
)
def test_food_com_names(text, expected):
    assert normalize_ingredient(text) == expected


def test_normalize_list_dedupes():
    assert normalize_list(["1 onion", "2 onions, sliced", "pyaz", ""]) == ["onion"]


def test_clove_unit_vs_spice():
    assert parse_ingredient("4 cloves Garlic").name == "garlic"
    assert parse_ingredient("6 cloves").name == "clove"
