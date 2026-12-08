"""Generate the C golden evaluation set from TasteOS catalogue recipes."""

from __future__ import annotations

import json
from pathlib import Path

from tasteos_api.catalog import Catalog
from tasteos_api.config import DEFAULT_CATALOG

OUT = Path(__file__).resolve().parent / "data" / "golden_set-v1.json"

CONSTRAINT_PATTERNS = [
    {"diets": ["vegan"], "allergies": [], "exclude_ingredients": [], "missing_ingredients": []},
    {
        "diets": ["gluten-free"],
        "allergies": ["gluten"],
        "exclude_ingredients": [],
        "missing_ingredients": [],
    },
    {
        "diets": ["dairy-free"],
        "allergies": ["dairy"],
        "exclude_ingredients": [],
        "missing_ingredients": [],
    },
    {
        "diets": ["nut-free"],
        "allergies": ["peanut", "tree-nut"],
        "exclude_ingredients": [],
        "missing_ingredients": [],
    },
    {
        "diets": ["halal"],
        "allergies": [],
        "exclude_ingredients": ["pork"],
        "missing_ingredients": [],
    },
    {
        "diets": ["vegetarian"],
        "allergies": [],
        "exclude_ingredients": [],
        "missing_ingredients": ["garlic"],
    },
    {
        "diets": [],
        "allergies": ["shellfish"],
        "exclude_ingredients": ["shrimp"],
        "missing_ingredients": [],
    },
    {
        "diets": [],
        "allergies": ["soy"],
        "exclude_ingredients": ["soy sauce"],
        "missing_ingredients": ["firm tofu"],
    },
    {
        "diets": ["vegan"],
        "allergies": ["gluten"],
        "exclude_ingredients": ["egg"],
        "missing_ingredients": ["spaghetti"],
    },
    {
        "diets": ["gluten-free"],
        "allergies": ["gluten"],
        "exclude_ingredients": ["pasta"],
        "missing_ingredients": ["parmesan"],
    },
]


def main() -> int:
    catalog = Catalog.load(DEFAULT_CATALOG)
    recipes = catalog.all()
    cases = []
    for index in range(60):
        recipe = recipes[index % len(recipes)]
        constraints = CONSTRAINT_PATTERNS[index % len(CONSTRAINT_PATTERNS)]
        cases.append(
            {
                "id": f"golden-{index + 1:03d}",
                "recipe_id": recipe["recipe_id"],
                "constraints": constraints,
            }
        )
    payload = {
        "version": "golden-set-v1",
        "case_count": len(cases),
        "quality_score": "Automated proxy: guardrail pass 0.5, non-empty steps 0.25, diff/changes 0.25",
        "cases": cases,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(cases)} cases to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
