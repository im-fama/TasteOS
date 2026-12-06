"""Recipe catalogue: loads the processed recipe table and serves lookups.

Accepted inputs (CATALOG_PATH):
* ``.json``  - list of recipe objects (the bundled sample uses this)
* ``.csv`` / ``.parquet`` - A's processed table, or Food.com RAW_recipes.csv

Columns understood (anything else is ignored):
  recipe_id | id, name, description, minutes, cuisine, ingredients,
  ingredients_raw, steps, diet_tags, allergens, avg_rating, n_ratings, image_url, tags

``ingredients`` may be a list of normalised names, or a list of
``[quantity, name]`` pairs (sample format). List-valued CSV cells may be JSON or
Python-repr strings (Food.com style). If ``diet_tags``/``allergens`` are missing
they are derived with the mock tagger, so the app always has them.
"""

from __future__ import annotations

import ast
import csv
import json
import logging
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .adapters.kb import normalise, tag_ingredients
from .vocab import CUISINES

log = logging.getLogger(__name__)


def _as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, list | tuple):
        return list(value)
    if hasattr(value, "tolist"):  # numpy array from parquet
        return list(value.tolist())
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return []
        for parser in (json.loads, ast.literal_eval):
            try:
                parsed = parser(s)
                if isinstance(parsed, list | tuple):
                    return list(parsed)
            except (ValueError, SyntaxError):
                continue
        return [s]
    return [value]


def _num(value: Any, cast, default=None):
    try:
        if value is None or value == "":
            return default
        return cast(value)
    except (TypeError, ValueError):
        return default


def normalise_recipe(raw: dict[str, Any]) -> dict[str, Any]:
    rid = raw.get("recipe_id", raw.get("id"))
    if rid is None:
        raise ValueError(f"recipe without id: {raw.get('name')!r}")

    ingredients: list[str] = []
    ingredients_raw: list[str] = [str(x) for x in _as_list(raw.get("ingredients_raw"))]
    for item in _as_list(raw.get("ingredients")):
        if isinstance(item, list | tuple) and len(item) == 2:
            qty, name = item
            ingredients.append(normalise(str(name)))
            if not raw.get("ingredients_raw"):
                ingredients_raw.append(f"{qty} {name}".strip())
        else:
            ingredients.append(normalise(str(item)))
    if not ingredients_raw:
        ingredients_raw = list(ingredients)

    diet_tags = [str(t) for t in _as_list(raw.get("diet_tags"))]
    allergens = [str(t) for t in _as_list(raw.get("allergens"))]
    if "diet_tags" not in raw and "allergens" not in raw:
        diet_tags, allergens = tag_ingredients(ingredients)

    cuisine = raw.get("cuisine")
    if not cuisine:  # Food.com keeps cuisine inside its free-form tags
        tags = {str(t).lower() for t in _as_list(raw.get("tags"))}
        cuisine = next((c for c in CUISINES if c in tags), None)

    return {
        "recipe_id": int(rid),
        "name": str(raw.get("name") or f"Recipe {rid}").strip(),
        "description": str(raw.get("description") or "").strip(),
        "minutes": _num(raw.get("minutes"), int),
        "cuisine": cuisine,
        "ingredients": ingredients,
        "ingredients_raw": ingredients_raw,
        "steps": [str(s) for s in _as_list(raw.get("steps"))],
        "diet_tags": diet_tags,
        "allergens": allergens,
        "avg_rating": _num(raw.get("avg_rating"), float),
        "n_ratings": _num(raw.get("n_ratings"), int, 0),
        "image_url": raw.get("image_url") or None,
    }


class Catalog:
    def __init__(self, recipes: Iterable[dict[str, Any]], source: str = "memory"):
        self.source = source
        self._by_id: dict[int, dict[str, Any]] = {}
        for r in recipes:
            rec = normalise_recipe(r)
            self._by_id[rec["recipe_id"]] = rec
        self.vocabulary: list[str] = sorted(
            {i for r in self._by_id.values() for i in r["ingredients"]}
        )

    # -- loading ---------------------------------------------------------
    @classmethod
    def load(cls, path: str | Path) -> Catalog:
        p = Path(path)
        suffix = p.suffix.lower()
        if suffix == ".json":
            rows = json.loads(p.read_text(encoding="utf-8"))
        elif suffix == ".csv":
            with p.open(newline="", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
        elif suffix == ".parquet":
            import pandas as pd  # optional dependency, only for A's parquet output

            rows = pd.read_parquet(p).to_dict(orient="records")
        else:
            raise ValueError(f"Unsupported catalogue format: {p}")
        cat = cls(rows, source=str(p))
        log.info("catalog loaded", extra={"recipes": len(cat), "source": str(p)})
        return cat

    # -- queries ---------------------------------------------------------
    def __len__(self) -> int:
        return len(self._by_id)

    def __contains__(self, recipe_id: int) -> bool:
        return recipe_id in self._by_id

    def get(self, recipe_id: int) -> dict[str, Any] | None:
        return self._by_id.get(recipe_id)

    def all(self) -> list[dict[str, Any]]:
        return list(self._by_id.values())

    def search(
        self,
        q: str | None = None,
        diets: Iterable[str] = (),
        cuisine: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[int, list[dict[str, Any]]]:
        ql = (q or "").strip().lower()
        diets = list(diets)
        hits = []
        for r in self._by_id.values():
            if ql and ql not in r["name"].lower() and not any(ql in i for i in r["ingredients"]):
                continue
            if any(d not in r["diet_tags"] for d in diets):
                continue
            if cuisine and r["cuisine"] != cuisine:
                continue
            hits.append(r)
        hits.sort(key=lambda r: (-(r["avg_rating"] or 0), r["name"]))
        return len(hits), hits[offset : offset + limit]

    def suggest_ingredients(self, q: str, limit: int = 15) -> list[str]:
        ql = q.strip().lower()
        if not ql:
            return self.vocabulary[:limit]
        starts = [i for i in self.vocabulary if i.startswith(ql)]
        contains = [i for i in self.vocabulary if ql in i and not i.startswith(ql)]
        return (starts + contains)[:limit]
