
import ast
from pathlib import Path


def test_train_automation_contract():

    source = Path("models/train.py").read_text()
    ast.parse(source)

    assert "mlflow.start_run" in source
    assert "candidate_artifacts" in source
    assert "print(run_id" in source


def test_evaluate_automation_contract():

    source = Path("models/evaluate.py").read_text()
    ast.parse(source)

    assert '"--run-id"' in source
    assert "REVIEW_REQUIRED" in source
    assert "sys.exit(main())" in source


def test_no_automatic_production_promotion():

    source = Path("models/evaluate.py").read_text()

    assert "transition_model_version_stage(" not in source
    assert "set_registered_model_alias(" not in source
