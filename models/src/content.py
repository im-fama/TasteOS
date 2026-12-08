
import numpy as np

from sklearn.feature_extraction.text import TfidfVectorizer


def list_to_text(value):
    if value is None:
        return ""

    if isinstance(value, (list, tuple, np.ndarray)):
        return " ".join(map(str, value))

    return str(value)


class ContentRecommender:

    def __init__(
        self,
        max_features=30000,
        min_df=3
    ):
        self.vectorizer = TfidfVectorizer(
            stop_words="english",
            min_df=min_df,
            max_features=max_features,
            ngram_range=(1, 2),
            dtype=np.float32
        )

        self.matrix = None
        self.recipe_ids = None
        self.recipe_to_index = {}
        self.user_history = {}
        self.user_seen = {}

    def fit(self, recipes, train):

        content_text = (
            recipes["name"].fillna("")
            + " "
            + recipes["description"].fillna("")
            + " "
            + recipes["ingredients"].apply(list_to_text)
            + " "
            + recipes["tags"].apply(list_to_text)
            + " "
            + recipes["cuisine"].fillna("")
            + " "
            + recipes["course"].fillna("")
        )

        self.matrix = self.vectorizer.fit_transform(
            content_text
        )

        self.recipe_ids = recipes[
            "recipe_id"
        ].to_numpy()

        self.recipe_to_index = {
            int(recipe_id): idx
            for idx, recipe_id
            in enumerate(self.recipe_ids)
        }

        self.user_history = (
            train.groupby("user_id")["recipe_id"]
            .apply(list)
            .to_dict()
        )

        self.user_seen = (
            train.groupby("user_id")["recipe_id"]
            .apply(set)
            .to_dict()
        )

        return self

    def score(self, user_id):

        if self.matrix is None:
            raise RuntimeError("Model has not been fitted.")

        liked = self.user_history.get(
            user_id,
            []
        )

        indices = [
            self.recipe_to_index[int(recipe_id)]
            for recipe_id in liked
            if int(recipe_id) in self.recipe_to_index
        ]

        if not indices:
            return None

        profile = np.asarray(
            self.matrix[indices].mean(axis=0)
        ).ravel()

        norm = np.linalg.norm(profile)

        if norm > 0:
            profile = profile / norm

        return np.asarray(
            self.matrix @ profile
        ).ravel()

    def recommend(self, user_id, k=10):

        scores = self.score(user_id)

        if scores is None:
            return []

        seen = self.user_seen.get(
            user_id,
            set()
        )

        # Exclude previously seen recipes before Top-K
        scores = scores.copy()

        for recipe_id in seen:
            idx = self.recipe_to_index.get(
                int(recipe_id)
            )

            if idx is not None:
                scores[idx] = -np.inf

        available = len(scores) - len(seen)

        if available <= 0:
            return []

        k = min(k, available)

        candidate_idx = np.argpartition(
            scores,
            -k
        )[-k:]

        candidate_idx = candidate_idx[
            np.argsort(scores[candidate_idx])[::-1]
        ]

        return [
            int(self.recipe_ids[idx])
            for idx in candidate_idx
        ]
