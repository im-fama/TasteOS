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
        r["cuisine"] == "italian" and r["steps"] == ["boil", "serve"] and "vegan" in r["diet_tags"]
    )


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


def test_genai_guardrail_rejects_diet_and_allergy_violations():
    from genai.service import _guardrail

    recipe = {
        "name": "Test",
        "ingredients": ["chickpeas"],
        "ingredients_raw": ["chickpeas"],
        "steps": ["Cook."],
        "diet_tags": ["vegan"],
        "allergens": [],
    }
    unsafe = {
        "name": "Test",
        "ingredients": ["chicken", "milk"],
        "ingredients_raw": ["chicken", "milk"],
        "steps": ["Cook chicken with milk."],
    }
    guardrail = _guardrail(
        recipe,
        unsafe,
        {
            "diets": ["vegan"],
            "allergies": ["dairy"],
            "exclude_ingredients": [],
            "missing_ingredients": [],
        },
    )
    assert guardrail["passed"] is False
    assert any("chicken" in violation for violation in guardrail["violations"])
    assert unsafe["diet_tags"]


def test_genai_rules_first_uses_c_substitution_knowledge():
    from genai.service import _rules_first

    cat = Catalog.load(DEFAULT_CATALOG)
    baseline = _rules_first(cat.get(100003), {"diets": ["vegan"]})
    assert "chicken breast" not in baseline["ingredients"]
    assert "firm tofu" in baseline["ingredients"] or "chickpeas" in baseline["ingredients"]
    assert "heavy cream" not in baseline["ingredients"]
    assert "coconut cream" in baseline["ingredients"]
    assert any(diff["action"] == "replace" for diff in baseline["_diff"])


def test_genai_rules_first_honors_missing_and_excluded_items():
    from genai.service import _rules_first

    cat = Catalog.load(DEFAULT_CATALOG)
    baseline = _rules_first(
        cat.get(100002),
        {
            "diets": ["gluten-free"],
            "exclude_ingredients": ["bacon"],
            "missing_ingredients": ["parmesan"],
        },
    )
    assert "bacon" not in baseline["ingredients"]
    assert "parmesan" not in baseline["ingredients"]
    assert "spaghetti" not in baseline["ingredients"]
    assert any(
        "gluten" in ingredient or "zucchini" in ingredient for ingredient in baseline["ingredients"]
    )


def test_genai_guardrail_uses_tagged_diets_and_allergens():
    from genai.service import _guardrail

    recipe = {
        "name": "Test",
        "ingredients": ["rice"],
        "ingredients_raw": ["rice"],
        "steps": ["Cook."],
        "diet_tags": ["vegan"],
        "allergens": [],
    }
    unsafe = {
        "name": "Test",
        "ingredients": ["rice", "shrimp", "soy sauce"],
        "ingredients_raw": ["rice", "shrimp", "soy sauce"],
        "steps": ["Cook all ingredients."],
    }
    guardrail = _guardrail(
        recipe,
        unsafe,
        {
            "diets": ["vegan", "gluten-free"],
            "allergies": ["shellfish", "soy"],
            "exclude_ingredients": [],
            "missing_ingredients": [],
        },
    )
    assert guardrail["passed"] is False
    assert any("shellfish" in violation for violation in guardrail["violations"])
    assert any("soy" in violation for violation in guardrail["violations"])


def test_genai_mocked_llm_retries_once_after_guardrail_failure():
    from unittest.mock import patch

    from genai.service import modify

    from tasteos_api.config import DEFAULT_CATALOG

    cat = Catalog.load(DEFAULT_CATALOG)
    recipe = cat.get(100003)
    unsafe = {
        "name": "Unsafe",
        "ingredients": ["chicken breast", "heavy cream"],
        "ingredients_raw": ["600 g chicken breast", "120 ml heavy cream"],
        "steps": ["Cook chicken and cream."],
        "diff": [],
    }
    safe = {
        "name": "Safe",
        "ingredients": ["firm tofu", "coconut cream", "tomato", "rice"],
        "ingredients_raw": ["firm tofu", "coconut cream", "tomato", "rice"],
        "steps": ["Cook tofu and coconut cream with tomato; serve with rice."],
        "diff": [],
    }

    with patch(
        "genai.service._call_gemini",
        side_effect=[
            (unsafe, "gemini-test", 10, 20),
            (safe, "gemini-test", 10, 20),
        ],
    ) as call:
        out = modify(100003, {"diets": ["vegan"]}, recipe)
    assert call.call_count == 2
    assert out["guardrail"]["passed"] is True
    assert out["fallback_used"] is False
    assert out["usage"]["prompt_tokens"] == 20


def test_genai_llm_failure_returns_rules_fallback():
    from unittest.mock import patch

    from genai.service import modify

    from tasteos_api.config import DEFAULT_CATALOG

    cat = Catalog.load(DEFAULT_CATALOG)
    with patch("genai.service._call_gemini", side_effect=RuntimeError("Gemini down")):
        out = modify(100003, {"diets": ["vegan"]}, cat.get(100003))
    assert out["fallback_used"] is True
    assert out["guardrail"]["passed"] is True
    assert "rules-only" in out["notice"].lower()


def test_genai_request_cost_ceiling_returns_rules_fallback():
    from unittest.mock import patch

    from genai import budget
    from genai.service import modify

    budget.reset_for_tests()
    cat = Catalog.load(DEFAULT_CATALOG)
    with patch.dict(
        "os.environ",
        {
            "GEMINI_REQUEST_COST_CEILING_USD": "0.00000001",
            "GEMINI_DAILY_BUDGET_USD": "5",
        },
    ), patch(
        "genai.service._call_gemini",
        return_value=(
            {
                "name": "Safe",
                "ingredients": ["firm tofu", "coconut cream"],
                "ingredients_raw": ["firm tofu", "coconut cream"],
                "steps": ["Cook tofu with coconut cream."],
                "diff": [],
            },
            "gemini-test",
            100,
            100,
        ),
    ) as call:
        out = modify(100003, {"diets": ["vegan"]}, cat.get(100003))
    assert call.call_count == 1
    assert out["fallback_used"] is True
    assert out["usage"]["refusal"] is True
    assert out["usage"]["budget_status"] == "request_cost_ceiling"
    assert out["usage"]["refusal_reason"] == "request_cost_ceiling"


def test_genai_daily_budget_shutdown_blocks_future_calls():
    from unittest.mock import patch

    from genai import budget
    from genai.service import modify

    budget.reset_for_tests()
    cat = Catalog.load(DEFAULT_CATALOG)
    with patch.dict(
        "os.environ",
        {
            "GEMINI_REQUEST_COST_CEILING_USD": "5",
            "GEMINI_DAILY_BUDGET_USD": "0.00000001",
        },
    ), patch(
        "genai.service._call_gemini",
        return_value=(
            {
                "name": "Safe",
                "ingredients": ["firm tofu", "coconut cream"],
                "ingredients_raw": ["firm tofu", "coconut cream"],
                "steps": ["Cook tofu with coconut cream."],
                "diff": [],
            },
            "gemini-test",
            100,
            100,
        ),
    ) as call:
        out = modify(100003, {"diets": ["vegan"]}, cat.get(100003))
        out2 = modify(100003, {"diets": ["vegan"]}, cat.get(100003))
    assert call.call_count == 1
    assert out["usage"]["budget_status"] == "daily_budget_shutdown"
    assert out2["usage"]["budget_status"] == "daily_budget_shutdown"
    assert out2["usage"]["refusal_reason"] == "daily_budget_shutdown"


def test_genai_golden_set_has_sixty_cases():
    import json
    from pathlib import Path

    golden = Path(__file__).resolve().parents[3] / "genai" / "data" / "golden_set-v1.json"
    payload = json.loads(golden.read_text(encoding="utf-8"))
    assert payload["version"] == "golden-set-v1"
    assert payload["case_count"] == 60
    assert len(payload["cases"]) == 60


def test_genai_prompt_is_versioned_and_hashed():
    from genai.service import PROMPT_HASH, PROMPT_PATH, PROMPT_VERSION

    assert PROMPT_VERSION == "modifier-v1"
    assert PROMPT_PATH.is_file()
    assert len(PROMPT_HASH) == 64
