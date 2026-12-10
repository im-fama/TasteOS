"""Tests for the retrain loop decisions (no server, no MLflow needed)."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "retrain", Path(__file__).parents[1] / "retrain.py"
)
retrain = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(retrain)


def run_loop(monkeypatch, tmp_path, drift_rc, eval_rc):
    def fake_run(cmd, cwd=None):
        text = " ".join(cmd)
        out = ""
        rc = 0
        if "check_drift" in text:
            rc = drift_rc
        elif "models.train" in text:
            out = "some output\nrun123\n"
        elif "models.evaluate" in text:
            rc = eval_rc
        return subprocess.CompletedProcess(cmd, rc, out, "")

    decisions = tmp_path / "decisions.jsonl"
    monkeypatch.setattr(retrain, "run", fake_run)
    monkeypatch.setattr(retrain, "DECISIONS", decisions)
    monkeypatch.setattr(retrain.urllib.request, "urlopen", lambda *a, **k: None)
    monkeypatch.setattr(sys, "argv", ["retrain.py", "--skip-dvc"])
    code = retrain.main()
    last = json.loads(decisions.read_text(encoding="utf-8").splitlines()[-1])
    return code, last["decision"]


def test_no_drift_skips(monkeypatch, tmp_path):
    assert run_loop(monkeypatch, tmp_path, 0, 0) == (0, "skipped")


def test_drift_and_better_model_would_promote(monkeypatch, tmp_path):
    assert run_loop(monkeypatch, tmp_path, 10, 0) == (0, "would_promote")


def test_drift_and_worse_model_is_rejected(monkeypatch, tmp_path):
    assert run_loop(monkeypatch, tmp_path, 10, 1) == (0, "rejected")


def test_evaluate_crash_is_logged_as_error(monkeypatch, tmp_path):
    assert run_loop(monkeypatch, tmp_path, 10, 2) == (2, "error")
