
import pandas as pd


def chronological_split(
    positive_interactions,
    min_interactions=5
):
    """
    Chronological train/validation/test split.

    Each eligible user contributes:
    - Latest interaction to test
    - Second latest to validation
    - All earlier interactions to training
    """

    counts = (
        positive_interactions
        .groupby("user_id")
        .size()
    )

    eligible_users = counts[
        counts >= min_interactions
    ].index

    data = positive_interactions[
        positive_interactions["user_id"].isin(
            eligible_users
        )
    ].copy()

    data["date"] = pd.to_datetime(
        data["date"],
        errors="raise"
    )

    # Deterministic ordering, including same-date interactions
    data = data.sort_values(
        ["user_id", "date", "recipe_id"],
        kind="mergesort"
    )

    test = (
        data.groupby(
            "user_id",
            group_keys=False
        )
        .tail(1)
        .copy()
    )

    remaining = data.drop(
        index=test.index
    )

    validation = (
        remaining.groupby(
            "user_id",
            group_keys=False
        )
        .tail(1)
        .copy()
    )

    train = remaining.drop(
        index=validation.index
    ).copy()

    train = train.reset_index(drop=True)
    validation = validation.reset_index(drop=True)
    test = test.reset_index(drop=True)

    # Validate chronological ordering
    train_dates = (
        train.groupby("user_id")["date"].max()
    )

    validation_dates = (
        validation.set_index("user_id")["date"]
    )

    test_dates = (
        test.set_index("user_id")["date"]
    )

    users = train_dates.index

    assert (
        train_dates.loc[users]
        <= validation_dates.loc[users]
    ).all()

    assert (
        validation_dates.loc[users]
        <= test_dates.loc[users]
    ).all()

    assert (
        validation.groupby("user_id")
        .size()
        .eq(1)
        .all()
    )

    assert (
        test.groupby("user_id")
        .size()
        .eq(1)
        .all()
    )

    return train, validation, test
