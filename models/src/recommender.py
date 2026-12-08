
import sys
from pathlib import Path

import joblib
import numpy as np

DATA_PATH = Path(__file__).resolve().parents[2] / "data"

if str(DATA_PATH) not in sys.path:
    sys.path.insert(0, str(DATA_PATH))

from tasteos_data.tagger import DIETS, find_violations


class TasteOSRecommender:

    def __init__(
        self,
        model_path,
        recipes,
        popularity_model_path=None
    ):
        self.model = joblib.load(model_path)

        self.popularity = (
            joblib.load(popularity_model_path)
            if popularity_model_path
            else None
        )

        self.recipes = recipes.set_index(
            "recipe_id",
            drop=False
        )

    def recommend(self, user_profile, pantry=None, k=10):

        user_profile = user_profile or {}
        user_id = user_profile.get("user_id")
        diet = user_profile.get("diet")

        if k <= 0:
            return []

        if diet is not None and diet not in DIETS:
            raise ValueError(f"Unsupported diet: {diet}")

        raw_scores = (
            self.model.score(user_id)
            if user_id is not None
            else None
        )

        if raw_scores is None:
            if self.popularity is None:
                return []

            candidates = [
                (
                    int(recipe_id),
                    float(row["popularity_score"])
                )
                for recipe_id, row
                in self.popularity.ranking.iterrows()
            ]

        else:
            scores = np.asarray(
                raw_scores,
                dtype=float
            ).copy()

            seen = self.model.user_seen.get(
                user_id,
                set()
            )

            for recipe_id in seen:
                idx = self.model.item_to_idx.get(
                    int(recipe_id)
                )
                if idx is not None:
                    scores[idx] = -np.inf

            ranked_indices = np.argsort(scores)[::-1]

            candidates = [
                (
                    int(self.model.item_ids[idx]),
                    float(scores[idx])
                )
                for idx in ranked_indices
                if np.isfinite(scores[idx])
            ]

        results = []

        for recipe_id, score in candidates:

            if recipe_id not in self.recipes.index:
                continue

            recipe = self.recipes.loc[recipe_id]

            if diet:
                ingredients = list(recipe["ingredients"])

                if find_violations(ingredients, diet):
                    continue

                if not bool(recipe[f"is_{diet}"]):
                    continue

            results.append({
                "recipe_id": recipe_id,
                "score": score
            })

            if len(results) >= k:
                break

        return results
