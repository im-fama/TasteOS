"""Recommender adapter - the seam between the app (D) and B's model.

CONTRACT (see contracts/README.md):

    recommend(user_profile: dict, pantry: list[str], k: int) -> list[dict]

    user_profile = {
        "user_id": int,
        "diets": [...], "allergies": [...], "cuisines": [...],
        "liked_ingredients": [...], "disliked_ingredients": [...],
        "ratings": {"<recipe_id>": 1..5, ...},   # explicit feedback history
        "cooked": [recipe_id, ...], "skipped": [recipe_id, ...],
    }
    returns  [{"recipe_id": int, "score": float in [0, 1], "reasons": [str, ...]?}, ...]
             sorted best-first. "reasons" is optional.

Backends (env RECOMMENDER_BACKEND):
* ``mock``                       - MockRecommender below (pantry + taste heuristics)
* ``mlflow``                     - B's MLflow pyfunc from MLFLOW_MODEL_URI
* ``python:<module>:<callable>`` - any importable function with the signature above

The app ALWAYS re-applies a hard diet/allergen safety filter on whatever comes
back, so a model bug can never show a vegan user a meat recipe.
"""

from __future__ import annotations

import importlib
import json
import logging
import math
import re
from collections.abc import Callable
from typing import Any, Protocol

from ..catalog import Catalog
from ..vocab import STAPLES

log = logging.getLogger(__name__)
_CONDIMENT = re.compile(
    r"(sauce|dressing|vinaigrette|marinade|rub|seasoning|syrup|dip|spread|mix)"
)


class Recommender(Protocol):
    version: str

    def recommend(
        self, user_profile: dict[str, Any], pantry: list[str], k: int
    ) -> list[dict[str, Any]]: ...


class MockRecommender:
    """Deterministic heuristic: pantry overlap + cuisine/likes + popularity.

    Good enough to build and demo the app; B's hybrid model replaces it.
    """

    version = "mock-heuristic-v1"

    def __init__(self, catalog: Catalog):
        self.catalog = catalog

    def recommend(
        self, user_profile: dict[str, Any], pantry: list[str], k: int
    ) -> list[dict[str, Any]]:
        pantry_set = {p.lower() for p in pantry}
        diets = set(user_profile.get("diets", []))
        allergies = set(user_profile.get("allergies", []))
        cuisines = set(user_profile.get("cuisines", []))
        liked = {i.lower() for i in user_profile.get("liked_ingredients", [])}
        disliked = {i.lower() for i in user_profile.get("disliked_ingredients", [])}
        ratings = {int(r): v for r, v in user_profile.get("ratings", {}).items()}
        skipped = set(user_profile.get("skipped", []))

        scored = []
        for r in self.catalog.all():
            if not diets.issubset(r["diet_tags"]) or allergies & set(r["allergens"]):
                continue
            ingr = [i for i in r["ingredients"] if i not in STAPLES]
            if disliked & set(ingr) or r["recipe_id"] in skipped:
                continue
            pantry_ratio = len(pantry_set & set(ingr)) / max(len(ingr), 1)
            cuisine_hit = 1.0 if r["cuisine"] in cuisines else 0.0
            liked_hit = min(len(liked & set(ingr)) / 2, 1.0)
            pop = ((r["avg_rating"] or 3.0) / 5.0) * min(math.log1p(r["n_ratings"]) / 6, 1.0)
            own = ratings.get(r["recipe_id"])
            own_adj = 0.0 if own is None else (own - 3) * 0.05
            score = 0.45 * pantry_ratio + 0.2 * cuisine_hit + 0.15 * liked_hit + 0.2 * pop + own_adj
            # a feed of dishes, not condiments or drinks (data-v1 has many sauces/beverages)
            if r.get("course") == "beverages" or _CONDIMENT.search(r["name"].lower()):
                score *= 0.5
            reasons = []
            if liked_hit:
                reasons.append("Has ingredients you like")
            if own is not None and own >= 4:
                reasons.append("You rated this highly before")
            scored.append(
                {
                    "recipe_id": r["recipe_id"],
                    "score": round(max(0.0, min(score, 1.0)), 4),
                    "reasons": reasons,
                }
            )
        scored.sort(key=lambda x: (-x["score"], x["recipe_id"]))
        return scored[:k]


class CallableRecommender:
    def __init__(self, fn: Callable[..., list[dict[str, Any]]], version: str):
        self.fn = fn
        self.version = version

    def recommend(self, user_profile, pantry, k):
        return list(self.fn(user_profile, pantry, k))


class MlflowRecommender:
    """Loads B's pyfunc. ASSUMPTION (confirm with B): predict() takes a one-row
    DataFrame with JSON-encoded user_profile/pantry and k, and returns rows or
    dicts with recipe_id + score (+ optional reasons)."""

    def __init__(self, model_uri: str):
        import mlflow.pyfunc  # optional dependency

        self.model = mlflow.pyfunc.load_model(model_uri)
        meta = self.model.metadata
        self.version = f"mlflow:{model_uri}:{getattr(meta, 'run_id', 'unknown')[:8]}"

    def recommend(self, user_profile, pantry, k):
        import pandas as pd

        out = self.model.predict(
            pd.DataFrame(
                [{"user_profile": json.dumps(user_profile), "pantry": json.dumps(pantry), "k": k}]
            )
        )
        if hasattr(out, "to_dict"):
            out = out.to_dict(orient="records")
        return list(out)


def _import_callable(spec: str) -> Callable:
    module, _, attr = spec.partition(":")
    if not module or not attr:
        raise ValueError(f"Expected python:<module>:<callable>, got python:{spec}")
    return getattr(importlib.import_module(module), attr)


def load_recommender(
    backend: str, catalog: Catalog, mlflow_model_uri: str
) -> tuple[Recommender, str | None]:
    """Return (recommender, error). On any failure falls back to the mock so the
    app stays up; the error is reported by /health."""
    try:
        if backend == "mock":
            return MockRecommender(catalog), None
        if backend == "mlflow":
            return MlflowRecommender(mlflow_model_uri), None
        if backend.startswith("python:"):
            spec = backend.removeprefix("python:")
            return CallableRecommender(_import_callable(spec), version=spec), None
        raise ValueError(f"Unknown RECOMMENDER_BACKEND={backend!r}")
    except Exception as exc:  # noqa: BLE001 - we really want to stay up
        log.exception("recommender load failed, falling back to mock")
        return MockRecommender(catalog), f"{type(exc).__name__}: {exc}"
