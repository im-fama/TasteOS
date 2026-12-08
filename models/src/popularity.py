
import pandas as pd


class PopularityRecommender:

    def __init__(self):
        self.ranking = None
        self.user_seen = {}

    def fit(self, train):

        stats = (
            train.groupby("recipe_id")
            .agg(
                avg_rating=("rating", "mean"),
                n_ratings=("rating", "count")
            )
        )

        C = train["rating"].mean()
        m = stats["n_ratings"].quantile(0.60)

        stats["popularity_score"] = (
            (
                stats["n_ratings"]
                / (stats["n_ratings"] + m)
            )
            * stats["avg_rating"]
            +
            (
                m / (stats["n_ratings"] + m)
            )
            * C
        )

        self.ranking = (
            stats.sort_values(
                "popularity_score",
                ascending=False
            )
        )

        self.user_seen = (
            train.groupby("user_id")["recipe_id"]
            .apply(set)
            .to_dict()
        )

        return self

    def recommend(self, user_id, k=10):

        if self.ranking is None:
            raise RuntimeError("Model has not been fitted.")

        seen = self.user_seen.get(user_id, set())
        recommendations = []

        for recipe_id in self.ranking.index:

            if recipe_id not in seen:
                recommendations.append(int(recipe_id))

            if len(recommendations) >= k:
                break

        return recommendations
