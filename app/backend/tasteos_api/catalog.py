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

A's data-v1 (contracts/data_schema.md) is read natively:
* ``is_vegan`` / ``is_vegetarian`` / ``is_pescatarian`` / ``is_gluten_free`` /
  ``is_dairy_free`` flags become diet tags. Safety first: a diet tag is kept only if
  A's flag AND the app's own tagger agree, so neither can let unsafe food through.
* ``is_gluten_free`` / ``is_dairy_free`` / ``is_egg_free`` / ``is_nut_free`` = False add
  the matching allergen. Halal is not in data-v1, so it comes from the app's tagger.
* lower-case Food.com text is tidied for display (title-case names, capitalised steps),
  cuisine aliases are mapped onto the app vocabulary, ``course`` is kept.
"""

from __future__ import annotations

import ast
import csv
import json
import logging
import math
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .adapters.kb import normalise, tag_ingredients
from .photos import representative_photo
from .vocab import CUISINE_ALIASES, CUISINES, DIETS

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


_A_DIET_FLAGS = {
    "is_vegan": "vegan",
    "is_vegetarian": "vegetarian",
    "is_pescatarian": "pescatarian",
    "is_gluten_free": "gluten-free",
    "is_dairy_free": "dairy-free",
    "is_halal": "halal",  # data-v2
}
_A_ALLERGEN_FLAGS = {"is_gluten_free": "gluten", "is_dairy_free": "dairy", "is_egg_free": "egg"}
# data-v2 `allergens` list -> app vocabulary (A says "nuts"; the app splits peanut / tree-nut)
_A_ALLERGEN_NAMES = {"nuts": "tree-nut", "nut": "tree-nut", "tree_nut": "tree-nut"}
_ROMAN = {"ii", "iii", "iv", "vi", "vii", "viii", "ix", "xi", "xii"}
_SMALL_WORDS = {
    "a",
    "an",
    "and",
    "as",
    "at",
    "but",
    "by",
    "for",
    "in",
    "n",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}


def _truthy(v: Any) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in {"1", "true", "yes"}
    return bool(v)


def _title(name: str) -> str:
    """'mom s best chicken and rice' -> 'Mom's Best Chicken and Rice' (Food.com names are lower-case)."""
    if not name or name != name.lower():
        return name
    name = re.sub(r"\b(\w+) s\b", r"\1's", name)
    # "d i y rice milk" -> "DIY rice milk"
    name = re.sub(r"\b(?:[a-z] )+[a-z]\b", lambda m: m.group(0).replace(" ", "").upper(), name)
    words = name.split()
    out = [
        w.upper() if w in _ROMAN else w if (i and w in _SMALL_WORDS) else w[:1].upper() + w[1:]
        for i, w in enumerate(words)
    ]
    return " ".join(out)


def _sentence(text: str) -> str:
    text = re.sub(r"\s+([,.;:!?)])", r"\1", re.sub(r"\s+", " ", text.strip()))
    text = re.sub(r"\(\s+", "(", text)
    return text[:1].upper() + text[1:]


def _cuisine(raw: dict[str, Any]) -> str | None:
    c = str(raw.get("cuisine") or "").strip().lower()
    c = CUISINE_ALIASES.get(c, c)
    if c in CUISINES:
        return c
    tags = {str(t).lower() for t in _as_list(raw.get("tags"))}  # Food.com free-form tags
    for t in tags:
        t = CUISINE_ALIASES.get(t, t)
        if t in CUISINES:
            return t
    return None


def _diets_and_allergens(
    raw: dict[str, Any], ingredients: list[str]
) -> tuple[list[str], list[str]]:
    has_flags = any(k in raw for k in _A_DIET_FLAGS)
    if "diet_tags" in raw and not has_flags:  # app's own sample format: tags given as lists
        return [str(t) for t in _as_list(raw.get("diet_tags"))], [
            str(t) for t in _as_list(raw.get("allergens"))
        ]
    own_diets, own_allergens = tag_ingredients(ingredients, str(raw.get("name") or ""))
    if not has_flags:
        return own_diets, own_allergens
    # A's data-v1/v2 flags, intersected with the app's tagger (safety first). data-v1 has no
    # is_halal, so halal then comes from the app's tagger alone.
    a_diets = {d for flag, d in _A_DIET_FLAGS.items() if _truthy(raw.get(flag))}
    diets = [
        d
        for d in DIETS
        if d in own_diets and (d in a_diets or (d == "halal" and "is_halal" not in raw))
    ]
    allergens = set(own_allergens)
    for flag, allergen in _A_ALLERGEN_FLAGS.items():
        if flag in raw and not _truthy(raw[flag]):
            allergens.add(allergen)
    for a in _as_list(raw.get("allergens")):  # data-v2: union with A's allergen list
        name = str(a).strip().lower()
        allergens.add(_A_ALLERGEN_NAMES.get(name, name))
    allergens.discard("")
    if (
        "is_nut_free" in raw
        and not _truthy(raw["is_nut_free"])
        and not allergens & {"peanut", "tree-nut"}
    ):
        allergens.add("tree-nut")
    return diets, sorted(allergens)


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

    diet_tags, allergens = _diets_and_allergens(raw, ingredients)
    course = str(raw.get("course") or "").strip().lower() or None
    course = None if course == "other" else course
    name = _title(re.sub(r"\s+", " ", str(raw.get("name") or f"Recipe {rid}").strip()))
    image_url = raw.get("image_url") or None
    representative = False
    if not image_url:  # data-v1 has no photos: show a photo of this kind of dish instead
        image_url = representative_photo(name, course, diet_tags, int(rid))
        representative = image_url is not None

    return {
        "recipe_id": int(rid),
        "name": name,
        "description": _sentence(str(raw.get("description") or "")),
        "minutes": _num(raw.get("minutes"), int),
        "cuisine": _cuisine(raw),
        "course": course,
        "ingredients": ingredients,
        "ingredients_raw": ingredients_raw,
        "steps": [_sentence(str(s)) for s in _as_list(raw.get("steps")) if str(s).strip()],
        "diet_tags": diet_tags,
        "allergens": allergens,
        "avg_rating": _num(raw.get("avg_rating"), float),
        "n_ratings": _num(raw.get("n_ratings"), int, 0),
        "image_url": image_url,
        "image_representative": representative,
    }


def popularity(r: dict[str, Any]) -> float:
    """Bayesian-smoothed rating, so one 5-star review does not beat 200 4.8-star ones."""
    n = r.get("n_ratings") or 0
    avg = r.get("avg_rating") or 0.0
    return (avg * n + 4.0 * 5) / (n + 5) + math.log1p(n) * 0.01


class Catalog:
    def __init__(self, recipes: Iterable[dict[str, Any]], source: str = "memory"):
        self.source = source
        self._by_id: dict[int, dict[str, Any]] = {}
        for r in recipes:
            rec = normalise_recipe(r)
            self._by_id[rec["recipe_id"]] = rec
        self.courses: list[str] = sorted({r["course"] for r in self._by_id.values() if r["course"]})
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

    @classmethod
    def load_first(cls, paths: str) -> Catalog:
        """CATALOG_PATH may list several candidates (comma separated); the first that exists wins.

        Deployments use "full data-v1, else A's committed sample", and if neither is present
        (e.g. DVC not pulled yet) the bundled sample keeps the app up instead of crashing.
        """
        from .config import DEFAULT_CATALOG

        candidates = [c.strip() for c in paths.split(",") if c.strip()]
        for c in candidates:
            if Path(c).exists():
                return cls.load(c)
        log.warning("no catalogue found, using bundled sample", extra={"tried": candidates})
        return cls.load(DEFAULT_CATALOG)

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
        course: str | None = None,
        exclude_allergens: Iterable[str] = (),
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[int, list[dict[str, Any]]]:
        ql = (q or "").strip().lower()
        diets = list(diets)
        banned = set(exclude_allergens)
        hits = []
        for r in self._by_id.values():
            if ql and ql not in r["name"].lower() and not any(ql in i for i in r["ingredients"]):
                continue
            if any(d not in r["diet_tags"] for d in diets):
                continue
            if cuisine and r["cuisine"] != cuisine:
                continue
            if course and r["course"] != course:
                continue
            if banned & set(r["allergens"]):
                continue
            hits.append(r)
        hits.sort(key=lambda r: (-popularity(r), r["name"]))
        return len(hits), hits[offset : offset + limit]

    def suggest_ingredients(self, q: str, limit: int = 15) -> list[str]:
        ql = q.strip().lower()
        if not ql:
            return self.vocabulary[:limit]
        starts = [i for i in self.vocabulary if i.startswith(ql)]
        contains = [i for i in self.vocabulary if ql in i and not i.startswith(ql)]
        return (starts + contains)[:limit]
