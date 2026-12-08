
import numpy as np


def normalize_scores(scores):
    """Min-max normalization without changing the original array."""

    scores = np.asarray(scores, dtype=np.float32)

    result = np.zeros_like(scores)

    finite = np.isfinite(scores)

    if not finite.any():
        return result

    minimum = scores[finite].min()
    maximum = scores[finite].max()

    if maximum > minimum:
        result[finite] = (
            (scores[finite] - minimum)
            / (maximum - minimum)
        )

    return result


class HybridRecommender:

    def __init__(
        self,
        popularity,
        content,
        collaborative,
        weights=(0.70, 0.25, 0.05)
    ):
        self.popularity = popularity
        self.content = content
        self.collaborative = collaborative
        self.weights = weights

        self.recipe_ids = (
            content.recipe_ids.astype(int)
        )

        self.recipe_to_idx = {
            int(recipe_id): idx
            for idx, recipe_id
            in enumerate(self.recipe_ids)
        }

        self.popularity_scores = np.zeros(
            len(self.recipe_ids),
            dtype=np.float32
        )

        if popularity.ranking is not None:

            for recipe_id, row in popularity.ranking.iterrows():

                idx = self.recipe_to_idx.get(
                    int(recipe_id)
                )

                if idx is not None:
                    self.popularity_scores[idx] = (
                        row["popularity_score"]
                    )

    def component_scores(self, user_id):

        # Content scores for all recipes
        content_scores = self.content.score(user_id)

        if content_scores is None:
            content_scores = np.zeros(
                len(self.recipe_ids),
                dtype=np.float32
            )

        # CF scores only exist for training items
        cf_scores = np.zeros(
            len(self.recipe_ids),
            dtype=np.float32
        )

        raw_cf = self.collaborative.score(user_id)

        if raw_cf is not None:

            for item_idx, recipe_id in enumerate(
                self.collaborative.item_ids
            ):

                idx = self.recipe_to_idx.get(
                    int(recipe_id)
                )

                if idx is not None:
                    cf_scores[idx] = raw_cf[item_idx]

        return (
            normalize_scores(cf_scores),
            normalize_scores(content_scores),
            normalize_scores(self.popularity_scores)
        )

    def recommend_from_scores(
        self,
        user_id,
        component_scores,
        weights,
        k=10
    ):

        cf, content, popularity = component_scores

        cf_weight, content_weight, pop_weight = weights

        scores = (
            cf_weight * cf
            + content_weight * content
            + pop_weight * popularity
        )

        scores = scores.copy()

        seen = self.content.user_seen.get(
            user_id,
            set()
        )

        for recipe_id in seen:

            idx = self.recipe_to_idx.get(
                int(recipe_id)
            )

            if idx is not None:
                scores[idx] = -np.inf

        available = len(scores) - len(seen)

        if available <= 0:
            return []

        k = min(k, available)

        top_indices = np.argpartition(
            scores,
            -k
        )[-k:]

        top_indices = top_indices[
            np.argsort(scores[top_indices])[::-1]
        ]

        return [
            int(self.recipe_ids[idx])
            for idx in top_indices
        ]

    def recommend(self, user_id, k=10):

        components = self.component_scores(user_id)

        return self.recommend_from_scores(
            user_id,
            components,
            self.weights,
            k
        )
