"""Unit tests for the catalogue loader, mock tagger and mock modifier."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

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
        w = csv.DictWriter(
            fh, fieldnames=["name", "id", "minutes", "tags", "steps", "description", "ingredients"]
        )
        w.writeheader()
        w.writerow(
            {
                "name": "test soup",
                "id": 42,
                "minutes": 10,
                "tags": "['italian', 'easy']",
                "steps": "['boil', 'serve']",
                "description": "d",
                "ingredients": "['tomato', 'water']",
            }
        )
    cat = Catalog.load(path)
    r = cat.get(42)
    assert (
        r["cuisine"] == "italian" and r["steps"] == ["Boil", "Serve"] and "vegan" in r["diet_tags"]
    )
    assert r["name"] == "Test Soup"


def test_catalog_reads_data_v1_flags():
    """A's data-v1 rows: is_* flags, lower-case text, Food.com cuisine aliases."""
    base = {
        "recipe_id": 7,
        "minutes": 20,
        "tags": [],
        "steps": ["mix , then bake ."],
        "description": "",
        "n_ratings": 3,
        "avg_rating": 4.5,
        "course": "main-dish",
        "is_vegetarian": True,
        "is_pescatarian": True,
        "is_egg_free": True,
        "is_nut_free": True,
    }
    cat = Catalog(
        [
            {
                **base,
                "recipe_id": 1,
                "name": "mom s lentil soup ii",
                "cuisine": "southern-united-states",
                "ingredients": ["lentils", "onion"],
                "is_vegan": True,
                "is_gluten_free": True,
                "is_dairy_free": True,
            },
            # A says vegan, but the app's tagger sees butter: safety wins, no vegan tag
            {
                **base,
                "recipe_id": 2,
                "name": "toast",
                "cuisine": "other",
                "ingredients": ["bread", "butter"],
                "is_vegan": True,
                "is_gluten_free": False,
                "is_dairy_free": True,
            },
            {
                **base,
                "recipe_id": 3,
                "name": "nut bar",
                "cuisine": "other",
                "ingredients": ["oats", "dates"],
                "is_vegan": True,
                "is_gluten_free": True,
                "is_dairy_free": True,
                "is_nut_free": False,
            },
        ]
    )
    soup, toast, bar = cat.get(1), cat.get(2), cat.get(3)
    assert soup["name"] == "Mom's Lentil Soup II" and soup["cuisine"] == "american"
    assert {"vegan", "gluten-free", "halal"} <= set(soup["diet_tags"]) and soup[
        "course"
    ] == "main-dish"
    assert soup["steps"] == ["Mix, then bake."]
    assert "vegan" not in toast["diet_tags"] and {"gluten", "dairy"} <= set(toast["allergens"])
    assert toast["cuisine"] is None
    assert "tree-nut" in bar["allergens"]


def test_catalog_load_first_falls_back(tmp_path):
    cat = Catalog.load_first(f"{tmp_path / 'missing.parquet'}, {tmp_path / 'also-missing.csv'}")
    assert len(cat) >= 40  # bundled sample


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


@pytest.mark.parametrize(
    "ingredients,name,not_diet",
    [
        (["elk roast", "onion"], "elk roast", "vegetarian"),  # mislabelled vegan in data-v1
        (["chuck roast", "onion soup mix"], "country chuck roast", "vegetarian"),
        (["cornish hens", "butter"], "baked cornish game hens", "vegetarian"),
        (["flounder fillets"], "baked flounder", "vegetarian"),
        (["lemon juice", "olive oil"], "piri piri sauce for chicken", "vegan"),  # from the name
        (["marshmallows", "coconut"], "rocky road", "halal"),  # gelatin
        (["vanilla wafers", "prepared vanilla pudding"], "easy tiramisu", "vegan"),
    ],
)
def test_tagger_catches_animal_products(ingredients, name, not_diet):
    diets, _ = tag_ingredients(ingredients, name)
    assert not_diet not in diets


@pytest.mark.parametrize(
    "ingredient", ["celery ribs", "goat cheese", "butternut squash", "eggplant"]
)
def test_tagger_no_false_meat(ingredient):
    diets, _ = tag_ingredients([ingredient])
    assert "vegetarian" in diets


@pytest.mark.parametrize(
    "name,course,diets,rule_word",
    [
        ("Blueberry Cobblers for Two", "desserts", ["vegetarian"], "cobbler"),
        ("Greek Style Roasted Chicken Legs Potatoes", "main-dish", [], "chicken"),
        ("Chocolate Chip Cheesecake", "desserts", ["vegetarian"], "cheesecake"),
        ("Iced Tea Cake", "desserts", ["vegetarian"], "cake"),  # a cake, not a drink
        ("Lemon Blueberry Muffins", "breads", ["vegetarian"], "muffin"),
        ("Grandpa's Favorite Corn Fritters", "breakfast", ["vegetarian"], "fritter"),
        ("Maple Glazed Carrots", None, ["vegan"], "carrot"),
        ("Grilled Chicken Breasts in Raspberry Vinegar Marinade", None, [], "chicken"),
    ],
)
def test_representative_photo_matches_dish_type(name, course, diets, rule_word):
    from tasteos_api.photos import RULES, representative_photo

    rule = next(r for r in RULES if r.pattern.fullmatch(rule_word))
    assert representative_photo(name, course, diets, key=7) in rule.urls


def test_representative_photo_never_shows_meat_for_vegetarians():
    from tasteos_api.photos import RULES, representative_photo

    meat_urls = {u for r in RULES if r.meat for u in r.urls}
    for name in ["Vegetarian Lasagna", "Veggie Tacos", "Tofu Stir Fry", "Bean Burgers", "Gumbo"]:
        assert representative_photo(name, "main-dish", ["vegetarian"]) not in meat_urls


def test_representative_photo_shows_sauces_as_sauces():
    from tasteos_api.photos import CONDIMENT_RULES, RULES, representative_photo

    chili = next(r for r in RULES if r.pattern.fullmatch("chili"))
    photo = representative_photo("Hot Dog Chili Sauce", "sauces", [])
    assert photo not in chili.urls  # a chili *sauce* is not a bowl of chili
    assert photo in {u for r in CONDIMENT_RULES for u in r.urls}
    jam = next(r for r in CONDIMENT_RULES if r.pattern.fullmatch("jam"))
    assert representative_photo("Blueberry Cherry Jam", None, ["vegan"]) in jam.urls


def test_representative_photo_falls_back_to_a_meat_free_course_photo():
    from tasteos_api.photos import COURSE_FALLBACK, RULES, representative_photo

    photo = representative_photo("Your Choice Dessert", "desserts", ["vegan"])
    assert photo in COURSE_FALLBACK["desserts"]
    assert representative_photo("Glut", None, []) is not None  # no course, no match: still a photo
    meat_urls = {u for r in RULES if r.meat for u in r.urls}
    assert not meat_urls & {u for urls in COURSE_FALLBACK.values() for u in urls}


def test_every_sample_recipe_gets_a_photo():
    recipes = Catalog.load(DEFAULT_CATALOG).all()
    assert recipes and all(r["image_url"] for r in recipes)


def test_catalog_marks_representative_photos():
    c = Catalog(
        [
            {"recipe_id": 1, "name": "apple pie", "course": "desserts", "ingredients": ["apple"]},
            {"recipe_id": 2, "name": "x", "image_url": "https://img/x.jpg", "ingredients": []},
        ]
    )
    assert c.get(1)["image_url"] and c.get(1)["image_representative"] is True
    assert (
        c.get(2)["image_url"] == "https://img/x.jpg" and c.get(2)["image_representative"] is False
    )


def test_catalog_reads_data_v2_flags_and_allergen_list():
    """data-v2 adds is_halal and an `allergens` list; diet flags must still be used."""
    base = {
        "name": "veg rice",
        "ingredients": ["rice", "peas"],
        "is_vegetarian": True,
        "is_vegan": True,
        "is_pescatarian": True,
        "is_gluten_free": True,
        "is_dairy_free": True,
        "is_egg_free": True,
        "is_nut_free": True,
    }
    c = Catalog(
        [
            {**base, "recipe_id": 1, "is_halal": True, "allergens": []},
            {**base, "recipe_id": 2, "is_halal": False, "allergens": ["nuts", "soy"]},
        ]
    )
    assert {"vegan", "vegetarian", "halal"} <= set(c.get(1)["diet_tags"])
    assert "halal" not in c.get(2)["diet_tags"]  # A says not halal -> never halal
    assert {"tree-nut", "soy"} <= set(c.get(2)["allergens"])


class _FakePyfunc:
    """Stands in for B's registered model: predict(DataFrame[user_id, diet, k]) returns one
    list of {recipe_id, score} per row, best first, with raw (unscaled) scores."""

    def __init__(self, ranking: list[int]):
        self.ranking = ranking
        self.calls: list[dict] = []

    def predict(self, frame):
        row = frame.iloc[0]
        self.calls.append({c: frame[c].iloc[0] for c in frame.columns})
        ids = self.ranking[: int(row["k"])]
        return [[{"recipe_id": rid, "score": 40.0 - i} for i, rid in enumerate(ids)]]


def _mlflow_recommender(catalog: Catalog, ranking: list[int]):
    from tasteos_api.adapters.recommender import MlflowRecommender

    rec = object.__new__(MlflowRecommender)  # skip loading from a registry
    rec.model, rec.catalog, rec.version = _FakePyfunc(ranking), catalog, "tasteos-recommender:v1"
    return rec


def test_mlflow_adapter_maps_app_input_to_b_model_and_back():
    from tasteos_api.adapters.recommender import APP_USER_OFFSET, model_user_id

    catalog = Catalog.load(DEFAULT_CATALOG)
    ids = [r["recipe_id"] for r in catalog.all()][:8]
    rec = _mlflow_recommender(catalog, ids)
    profile = {"user_id": 7, "diets": ["gluten-free", "vegan"], "allergies": []}

    out = rec.recommend(profile, [], 5)

    call = rec.model.calls[0]
    assert call["user_id"] == model_user_id(7) and call["user_id"] > APP_USER_OFFSET
    assert call["diet"] == "vegan"  # most restrictive diet, A's vocabulary
    assert call["k"] == 5
    assert [o["recipe_id"] for o in out] == ids[:5]  # model order kept without a pantry
    assert all(0.0 <= o["score"] <= 1.0 for o in out) and out[0]["score"] == 1.0

    rec.recommend({"user_id": 7, "diets": []}, [], 3)
    assert rec.model.calls[-1]["diet"] is None  # no diet -> None, as B's model expects


def test_model_user_id_matches_a_feedback_ingest(monkeypatch):
    data_dir = Path(__file__).resolve().parents[3] / "data"  # A's package, in the mono-repo
    monkeypatch.syspath_prepend(str(data_dir))
    feedback = pytest.importorskip("tasteos_data.feedback")
    from tasteos_api.adapters.recommender import model_user_id
    from tasteos_api.export import feedback_user_id

    assert model_user_id(3) == feedback.app_user_to_int(feedback_user_id(3))


def test_mlflow_adapter_skips_ids_missing_from_catalogue_and_asks_for_more():
    catalog = Catalog.load(DEFAULT_CATALOG)
    known = [r["recipe_id"] for r in catalog.all()][:4]
    unknown = [10**9 + i for i in range(30)]  # recipes only the full data-v1 has
    rec = _mlflow_recommender(catalog, unknown[:3] + known[:1] + unknown[3:] + known[1:])

    out = rec.recommend({"user_id": 1, "diets": []}, [], 4)

    assert [o["recipe_id"] for o in out] == known
    assert [c["k"] for c in rec.model.calls] == [4, 40]


def test_mlflow_adapter_blends_in_the_pantry():
    catalog = Catalog.load(DEFAULT_CATALOG)
    recipes = catalog.all()[:10]
    target = recipes[-1]  # ranked last by the model
    rec = _mlflow_recommender(catalog, [r["recipe_id"] for r in recipes])

    out = rec.recommend({"user_id": 1, "diets": []}, list(target["ingredients"]), 10)

    ranks = {o["recipe_id"]: i for i, o in enumerate(out)}
    assert ranks[target["recipe_id"]] < len(out) - 1  # pantry lifted it
