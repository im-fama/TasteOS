"""Feedback format, shifted-cohort simulator, drift check and Prometheus metrics."""

import numpy as np
import pandas as pd
import pytest
from tasteos_data import check_drift, clean, drift, feedback, ingest, schema, simulate

NOW = pd.Timestamp("2026-12-09T12:00:00Z")


def _event(
    i,
    user="u1",
    recipe=1,
    etype="rating",
    rating=5,
    ts="2026-12-09T10:00:00Z",
    diet="vegan",
):
    return {
        "event_id": f"e{i}",
        "user_id": user,
        "recipe_id": recipe,
        "event_type": etype,
        "rating": rating,
        "timestamp": ts,
        "diet": diet,
        "model_version": "hybrid:1",
    }


# ------------------------------------------------------------------ feedback
def test_clean_feedback_drops_bad_rows():
    raw = pd.DataFrame(
        [
            _event(1),
            _event(2, etype="click", rating=None),
            _event(3, rating=9),  # bad rating
            _event(4, recipe=999),  # unknown recipe
            _event(5, ts="2030-01-01T00:00:00Z"),  # future
            _event(6, etype="like"),  # unknown event type
            _event(7, diet="keto"),  # unknown diet
            _event(1),  # duplicate event id
        ]
    )
    events, drops = feedback.clean_feedback(raw, {1, 2, 6}, now=NOW)
    assert sorted(events["event_id"]) == ["e1", "e2"]
    assert drops["rating_missing_or_out_of_range"] == 1
    assert drops["recipe_not_in_catalogue"] == 1
    assert drops["timestamp_in_future"] == 1
    assert drops["unknown_event_type"] == 1
    assert drops["unknown_diet"] == 1
    assert drops["duplicate_event_id"] == 1


def test_missing_column_is_rejected():
    raw = pd.DataFrame([_event(1)]).drop(columns=["timestamp"])
    with pytest.raises(ValueError, match="timestamp"):
        feedback.clean_feedback(raw, {1}, now=NOW)


def test_ratings_become_interactions_schema():
    raw = pd.DataFrame(
        [
            _event(1, rating=3, ts="2026-12-08T10:00:00Z"),
            _event(2, rating=5),
            _event(3, etype="click", rating=None, recipe=2),
        ]
    )
    events, _ = feedback.clean_feedback(raw, {1, 2}, now=NOW)
    inter = feedback.to_interactions(events)
    schema.validate(inter, "interactions")
    assert len(inter) == 1 and inter.loc[0, "rating"] == 5  # latest rating wins, clicks excluded
    assert inter.loc[0, "user_id"] >= feedback.APP_USER_OFFSET  # never collides with Food.com ids


def test_app_user_ids_are_stable():
    assert feedback.app_user_to_int("persona_vegan_1") == feedback.app_user_to_int(
        "persona_vegan_1"
    )
    assert feedback.app_user_to_int("a") != feedback.app_user_to_int("b")


# ------------------------------------------------------- end-to-end on fixture
@pytest.fixture
def processed(raw_dir, tmp_path):
    ingest.main(
        [
            "--raw-dir",
            str(raw_dir),
            "--out-dir",
            str(tmp_path / "i"),
            "--n-recipes",
            "7",
        ]
    )
    clean.main(["--in-dir", str(tmp_path / "i"), "--out-dir", str(tmp_path / "p")])
    return tmp_path / "p"


@pytest.fixture
def params(monkeypatch):
    p = {
        "drift": dict(split_date="2010-03-01", n_bins=5, psi_warn=0.1, psi_fail=0.25, min_rows=50),
        "feedback": dict(max_bad_share=0.05),
    }
    monkeypatch.setattr(drift, "load_params", lambda: p)
    monkeypatch.setattr(feedback, "load_params", lambda: p)
    return p


def test_empty_inbox_writes_empty_files(processed, tmp_path, params):
    (tmp_path / "inbox").mkdir()
    assert (
        feedback.main(
            [
                "--inbox",
                str(tmp_path / "inbox"),
                "--processed-dir",
                str(processed),
                "--report-dir",
                str(tmp_path / "r"),
            ]
        )
        == 0
    )
    assert len(pd.read_parquet(processed / "feedback_interactions.parquet")) == 0


def test_bad_export_fails_stage(processed, tmp_path, params):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    pd.DataFrame([_event(i, rating=9) for i in range(10)]).to_csv(
        inbox / "feedback_bad.csv", index=False
    )
    assert (
        feedback.main(
            [
                "--inbox",
                str(inbox),
                "--processed-dir",
                str(processed),
                "--report-dir",
                str(tmp_path / "r"),
            ]
        )
        == 1
    )


def test_shifted_cohort_triggers_drift_and_baseline_does_not(processed, tmp_path, params):
    recipes = pd.read_parquet(processed / "recipes.parquet")
    inter = pd.read_parquet(processed / "interactions.parquet")
    # make data-v1 bigger than min_rows so the comparison is meaningful
    inter = pd.concat([inter] * 40, ignore_index=True)
    inter["user_id"] = np.arange(len(inter))
    inter.to_parquet(processed / "interactions.parquet", index=False)

    def run(mode, diet="vegan"):
        inbox = tmp_path / f"inbox_{mode}"
        df = simulate.simulate(
            recipes,
            inter,
            mode,
            diet,
            n_users=100,
            events_per_user=5,
            seed=1,
            now=pd.Timestamp.now(tz="UTC").floor("s"),
        )
        inbox.mkdir()
        df.to_csv(inbox / "feedback_sim.csv", index=False)
        assert (
            feedback.main(
                [
                    "--inbox",
                    str(inbox),
                    "--processed-dir",
                    str(processed),
                    "--report-dir",
                    str(tmp_path / "r"),
                ]
            )
            == 0
        )
        return check_drift.check_drift(str(processed), str(tmp_path / "r"))

    shifted = run("shifted")
    assert shifted.drifted and shifted.status == "major"
    assert shifted.comparison == "data-v1 vs app feedback"
    baseline = run("baseline")
    assert not baseline.drifted


def test_check_drift_exit_codes_and_force(processed, tmp_path, params):
    rd = str(tmp_path / "r")
    # tiny fixture -> insufficient data -> not drifted -> exit 0; --force -> 10
    assert check_drift.main(["--processed-dir", str(processed), "--report-dir", rd]) == 0
    assert (
        check_drift.main(["--processed-dir", str(processed), "--report-dir", rd, "--force"]) == 10
    )
    assert check_drift.main(["--report-dir", rd, "--from-report"]) == 0


def test_prometheus_metrics_text(processed, tmp_path, params):
    report = drift.main(["--processed-dir", str(processed), "--report-dir", str(tmp_path / "r")])
    text = (tmp_path / "r" / "drift.prom").read_text(encoding="utf-8")
    assert "data_drift_detected 0" in text
    assert "data_drift_status -1" in text  # insufficient data on the tiny fixture
    full = drift.drift_metrics_text(
        {
            **report,
            "status": "major",
            "drift_detected": True,
            "max_psi": 0.4,
            "features": {"is_vegan": {"psi": 0.4}},
        },
        timestamp=0,
    )
    assert (
        'data_drift_feature_psi{feature="is_vegan"} 0.4' in full and "data_drift_detected 1" in full
    )
