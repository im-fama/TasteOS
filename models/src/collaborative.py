
import numpy as np

from scipy.sparse import csr_matrix
from sklearn.decomposition import TruncatedSVD


class CollaborativeRecommender:

    def __init__(
        self,
        n_factors=100,
        random_state=42
    ):
        self.n_factors = n_factors
        self.random_state = random_state

        self.model = None
        self.user_factors = None
        self.item_factors = None

        self.user_to_idx = {}
        self.item_to_idx = {}
        self.item_ids = None
        self.user_seen = {}

    def fit(self, train):

        users = np.sort(
            train["user_id"].unique()
        )

        items = np.sort(
            train["recipe_id"].unique()
        )

        self.user_to_idx = {
            int(user_id): idx
            for idx, user_id in enumerate(users)
        }

        self.item_to_idx = {
            int(recipe_id): idx
            for idx, recipe_id in enumerate(items)
        }

        self.item_ids = items

        rows = (
            train["user_id"]
            .map(self.user_to_idx)
            .to_numpy()
        )

        cols = (
            train["recipe_id"]
            .map(self.item_to_idx)
            .to_numpy()
        )

        values = np.ones(
            len(train),
            dtype=np.float32
        )

        matrix = csr_matrix(
            (values, (rows, cols)),
            shape=(len(users), len(items))
        )

        self.model = TruncatedSVD(
            n_components=min(
                self.n_factors,
                min(matrix.shape) - 1
            ),
            random_state=self.random_state
        )

        self.user_factors = (
            self.model.fit_transform(matrix)
        )

        self.item_factors = (
            self.model.components_.T
        )

        self.user_seen = (
            train.groupby("user_id")["recipe_id"]
            .apply(set)
            .to_dict()
        )

        return self

    def score(self, user_id):

        if self.model is None:
            raise RuntimeError(
                "Model has not been fitted."
            )

        user_idx = self.user_to_idx.get(
            int(user_id)
        )

        if user_idx is None:
            return None

        return (
            self.user_factors[user_idx]
            @ self.item_factors.T
        )

    def recommend(self, user_id, k=10):

        scores = self.score(user_id)

        if scores is None:
            return []

        scores = scores.copy()

        seen = self.user_seen.get(
            user_id,
            set()
        )

        for recipe_id in seen:

            idx = self.item_to_idx.get(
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
            int(self.item_ids[idx])
            for idx in candidate_idx
        ]
