"""Unit tests for the catalogue loader, mock tagger and mock modifier."""

from __future__ import annotations

import csv

from tasteos_api.adapters.kb import categories_of, find_swap, forbidden_categories, tag_ingredients
from tasteos_api.adapters.modifier import MockModifier
from tasteos_api.catalog import Catalog
from tasteos_api.config import DEFAULT_CATALOG


def test_tricky_ingredient_names():
    assert categories_of("coconut milk") == frozenset()
    assert categories_of("eggplant") == frozenset()
    assert categories_of("butternut squash") == frozenset()
    assert "dairy" in categories_of("heavy cream")
    assert "egg" in categories_of("eggs")
    assert "gluten" in categories_of("spaghetti")
    assert "gluten" not in categories_of("gluten-free pasta")
    assert categories_of("rice noodles") == frozenset()
    assert {"soy", "gluten"} <= categories_of("soy sauce")


def test_tag_ingredients():
    diets, allergens = tag_ingredients(["chickpeas", "coconut milk", "rice"])
    assert "vegan" in diets and "gluten-free" in diets and not allergens
    diets, allergens = tag_ingredients(["bacon", "spaghetti", "egg"])
    assert "halal" not in diets and "vegetarian" not in diets
    assert set(allergens) == {"gluten", "egg"}


def test_find_swap_respects_all_constraints():
    forbidden = forbidden_categories(["vegan", "gluten-free"], [])
    assert find_swap("fish sauce", forbidden) == "tamari"
    forbidden = forbidden_categories(["vegan"], ["soy"])
    assert find_swap("chicken breast", forbidden) == "chickpeas"
    assert find_swap("onion", frozenset(), avoid=["shallot"]) == "leek"


def test_sample_catalog_loads_and_is_tagged():
    cat = Catalog.load(DEFAULT_CATALOG)
    assert len(cat) >= 40
    r = cat.get(100003)
    assert "vegan" not in r["diet_tags"] and "dairy" in r["allergens"]
    assert r["ingredients_raw"][0].startswith("600 g")


def test_catalog_reads_foodcom_csv(tmp_path):
    path = tmp_path / "RAW_recipes.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["name", "id", "minutes", "tags", "steps", "description", "ingredients"])
        w.writeheader()
        w.writerow({"name": "test soup", "id": 42, "minutes": 10, "tags": "['italian', 'easy']",
                    "steps": "['boil', 'serve']", "description": "d", "ingredients": "['tomato', 'water']"})
    cat = Catalog.load(path)
    r = cat.get(42)
    assert r["cuisine"] == "italian" and r["steps"] == ["boil", "serve"] and "vegan" in r["diet_tags"]


def test_every_sample_recipe_can_be_made_vegan():
    cat = Catalog.load(DEFAULT_CATALOG)
    m = MockModifier()
    failures = []
    for r in cat.all():
        out = m.modify(r["recipe_id"], {"diets": ["vegan"]}, r)
        if not out["guardrail"]["passed"]:
            failures.append((r["name"], out["guardrail"]["violations"]))
    assert not failures, failures


def test_modifier_rewrites_steps():
    cat = Catalog.load(DEFAULT_CATALOG)
    out = MockModifier().modify(100003, {"diets": ["vegan"]}, cat.get(100003))
    joined = " ".join(out["modified"]["steps"]).lower()
    assert "chicken" not in joined and "heavy cream" not in joined


def test_password_hashing():
    from tasteos_api.security import hash_password, verify_password

    h = hash_password("correct horse")
    assert h.startswith("pbkdf2_sha256$") and "correct horse" not in h
    assert verify_password("correct horse", h)
    assert not verify_password("wrong horse", h)
    assert not verify_password("x", None)
    assert hash_password("same") != hash_password("same")  # salted


def test_tokens_sign_and_expire():
    from tasteos_api.security import make_token, read_token

    t = make_token(7, "k1", ttl_seconds=60)
    assert read_token(t, "k1") == 7
    assert read_token(t, "other-key") is None
    assert read_token(make_token(7, "k1", ttl_seconds=-1), "k1") is None
    assert read_token("garbage", "k1") is None
