
import math
import numpy as np


def precision_at_k(recommended, relevant, k):
    hits = sum(
        item in relevant
        for item in recommended[:k]
    )
    return hits / k


def recall_at_k(recommended, relevant, k):
    if not relevant:
        return 0.0

    hits = sum(
        item in relevant
        for item in recommended[:k]
    )
    return hits / len(relevant)


def ndcg_at_k(recommended, relevant, k):
    dcg = sum(
        1 / math.log2(rank + 1)
        for rank, item in enumerate(
            recommended[:k],
            start=1
        )
        if item in relevant
    )

    ideal_hits = min(len(relevant), k)

    idcg = sum(
        1 / math.log2(rank + 1)
        for rank in range(1, ideal_hits + 1)
    )

    return dcg / idcg if idcg else 0.0


def evaluate_recommender(
    recommend_function,
    truth,
    catalogue_size,
    k=10
):
    precisions = []
    recalls = []
    ndcgs = []
    recommended_items = set()

    for user_id, relevant in truth.items():

        recommendations = recommend_function(
            user_id,
            k
        )

        recommended_items.update(recommendations)

        precisions.append(
            precision_at_k(recommendations, relevant, k)
        )

        recalls.append(
            recall_at_k(recommendations, relevant, k)
        )

        ndcgs.append(
            ndcg_at_k(recommendations, relevant, k)
        )

    return {
        "precision_at_10": float(np.mean(precisions)),
        "recall_at_10": float(np.mean(recalls)),
        "ndcg_at_10": float(np.mean(ndcgs)),
        "catalogue_coverage": (
            len(recommended_items) / catalogue_size
        )
    }
