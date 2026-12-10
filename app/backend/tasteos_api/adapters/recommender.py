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
* ``mlflow``                     - B's MLflow pyfunc from MLFLOW_MODEL_URI (see MlflowRecommender)
* ``python:<module>:<callable>`` - any importable function with the signature above

The app ALWAYS re-applies a hard diet/allergen safety filter on whatever comes
back, so a model bug can never show a vegan user a meat recipe.
"""

from __future__ import annotations

import importlib
import logging
import math
import re
import zlib
from collections.abc import Callable
from typing import Any, Protocol

from ..catalog import Catalog
from ..export import feedback_user_id, main_diet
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


# Same constant as A's data/tasteos_data/feedback.py: app users get ids above every Food.com id.
APP_USER_OFFSET = 10_000_000_000
PANTRY_WEIGHT = 0.25  # share of the final score that comes from the user's pantry
_MAX_ASK = 20_000  # most recipes ever requested from the model in one call


def model_user_id(app_user_id: int) -> int:
    """The int id B's model knows an app user by.

    A's feedback ingest turns the exported user "app_<id>" into this same id, so once a
    retrain includes the app's ratings the model recognises the user. Until then the id
    is unknown to the model, which then serves its cold-start (popularity) ranking.
    """
    return APP_USER_OFFSET + zlib.crc32(feedback_user_id(app_user_id).encode())


def _rows(out: Any) -> list[dict[str, Any]]:
    """B's predict() returns one list of {recipe_id, score} per input row; we send one row."""
    if hasattr(out, "to_dict"):  # a DataFrame of rows
        return out.to_dict(orient="records")
    out = list(out)
    if out and not isinstance(out[0], dict):  # [[...]] - one list per input row
        out = list(out[0])
    return out


def _registry_version(model_uri: str) -> str | None:
    """ "tasteos-recommender:v3" for models:/name/Stage, models:/name@alias or models:/name/3."""
    m = re.fullmatch(r"models:/([^/@]+)(?:/([^/]+)|@(.+))", model_uri)
    if not m:
        return None
    name, stage, alias = m.groups()
    from mlflow import MlflowClient

    client = MlflowClient()
    if alias:
        version = client.get_model_version_by_alias(name, alias).version
    elif stage.isdigit():
        version = stage
    else:
        version = client.get_latest_versions(name, stages=[stage])[0].version
    return f"{name}:v{version}"


class MlflowRecommender:
    """B's registered pyfunc (models:/tasteos-recommender/Production).

    B's model takes ``predict(DataFrame[user_id, diet, k])`` and returns, per row, a list of
    ``{"recipe_id", "score"}`` best first. This adapter maps the app's call onto that:

    * ``user_id``: the app user's id in A's feedback ingest (see model_user_id)
    * ``diet``:    the user's most restrictive diet in A's vocabulary, or None
    * ``k``:       grown until k recipes that exist in the app's catalogue come back

    and back again: raw model scores are scaled to [0, 1] and blended with pantry overlap
    (B's model does not see the pantry). Allergies and any further diets are enforced by
    the app's safety filter, like for every backend.
    """

    def __init__(self, model_uri: str, catalog: Catalog):
        import mlflow.pyfunc  # optional dependency

        self.model = mlflow.pyfunc.load_model(model_uri)
        self.catalog = catalog
        try:
            self.version = _registry_version(model_uri)
        except Exception:  # noqa: BLE001 - only used as a label
            self.version = None
        if not self.version:
            run_id = getattr(self.model.metadata, "run_id", None) or "unknown"
            self.version = f"mlflow:{model_uri}:{run_id[:8]}"

    def _predict(self, user_id: int, diet: str | None, k: int) -> list[dict[str, Any]]:
        import pandas as pd

        frame = pd.DataFrame({"user_id": [user_id], "diet": [diet], "k": [k]})
        return _rows(self.model.predict(frame))

    def recommend(self, user_profile, pantry, k):
        diet = main_diet(user_profile.get("diets"))
        user_id = model_user_id(int(user_profile["user_id"]))

        # B's model knows every Food.com recipe; the app may serve a smaller catalogue
        # (A's sample when the full data-v1 has not been pulled), so ask for more if needed.
        ask, kept = k, []
        while True:
            raw = self._predict(user_id, None if diet == "none" else diet, ask)
            kept = [r for r in raw if self.catalog.get(int(r["recipe_id"])) is not None]
            if len(kept) >= k or len(raw) < ask or ask >= _MAX_ASK:
                break
            ask = min(ask * 10, _MAX_ASK)
        kept = kept[:k]
        if not kept:
            return []

        scores = [float(r["score"]) for r in kept]
        lo, hi = min(scores), max(scores)
        pantry_set = {p.lower() for p in pantry}
        out = []
        for rank, (r, s) in enumerate(zip(kept, scores)):
            model_score = (s - lo) / (hi - lo) if hi > lo else 1.0 - rank / (2 * len(kept))
            recipe = self.catalog.get(int(r["recipe_id"]))
            ingr = [i for i in recipe["ingredients"] if i not in STAPLES]
            pantry_ratio = len(pantry_set & set(ingr)) / max(len(ingr), 1) if pantry_set else 0.0
            w = PANTRY_WEIGHT if pantry_set else 0.0
            out.append(
                {
                    "recipe_id": int(r["recipe_id"]),
                    "score": round((1 - w) * model_score + w * pantry_ratio, 4),
                    "reasons": list(r.get("reasons") or []),
                }
            )
        out.sort(key=lambda x: -x["score"])  # stable: ties keep the model's order
        return out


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
            return MlflowRecommender(mlflow_model_uri, catalog), None
        if backend.startswith("python:"):
            spec = backend.removeprefix("python:")
            return CallableRecommender(_import_callable(spec), version=spec), None
        raise ValueError(f"Unknown RECOMMENDER_BACKEND={backend!r}")
    except Exception as exc:  # noqa: BLE001 - we really want to stay up
        log.exception("recommender load failed, falling back to mock")
        return MockRecommender(catalog), f"{type(exc).__name__}: {exc}"
