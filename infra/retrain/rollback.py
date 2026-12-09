"""Rollback: point the registry back to the previous model version.

    python infra/retrain/rollback.py [--version N]

Without --version it uses (current champion version - 1).
"""

import argparse
import os

from mlflow.tracking import MlflowClient

MODEL = "tasteos-recommender"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int)
    args = ap.parse_args()

    client = MlflowClient(os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    current = int(client.get_model_version_by_alias(MODEL, "champion").version)
    target = args.version or current - 1
    if target < 1:
        raise SystemExit(f"nothing to roll back to (champion is v{current})")
    client.set_registered_model_alias(MODEL, "champion", str(target))
    try:
        client.transition_model_version_stage(MODEL, str(target), "Production", True)
    except Exception as exc:
        print(f"stage change skipped ({exc}); alias was updated")
    print(f"rolled back: champion v{current} -> v{target}")


if __name__ == "__main__":
    main()
