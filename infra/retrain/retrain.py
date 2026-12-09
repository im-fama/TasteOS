"""One command runs the whole loop and logs the decision.

    python3 infra/retrain/retrain.py [--force] [--skip-dvc]

Steps: dvc repro -> drift check -> train -> evaluate -> promotion gate -> log.
Data steps run in the DVC venv, model steps in the model venv (different pyarrow).
Promotion is diagnostic only (agreed with B): a PROMOTE is logged as
"would_promote" and Production is never changed automatically.
Exit code: 0 = finished (would_promote, rejected or skipped), 2 = a step crashed.
"""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HOME = Path.home()
DATA_PY = os.environ.get("DATA_PY", str(HOME / "dvcenv/bin/python"))
MODEL_PY = os.environ.get("MODEL_PY", str(HOME / "modelenv/bin/python"))
CONFIG = "models/configs/model.yaml"
DECISION_FILE = Path("models/artifacts/promotion_decision.json")
DECISIONS = Path("infra/retrain/decisions.jsonl")
PUSHGATEWAY = "http://localhost:9091/metrics/job/retrain"


def log(msg: str) -> None:
    print(f"[retrain {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def run(cmd: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
    log("run: " + " ".join(cmd) + (f"  (in {cwd})" if cwd else ""))
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def record(decision: str, reason: str, detail: dict | None = None) -> None:
    entry = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "decision": decision,
        "reason": reason,
        "detail": detail or {},
    }
    DECISIONS.parent.mkdir(parents=True, exist_ok=True)
    with DECISIONS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    log(f"DECISION: {decision} - {reason}")
    value = {"would_promote": 1, "rejected": 0}.get(decision)
    if value is not None:
        body = f"tasteos_retrain_last_promoted {value}\n".encode()
        try:
            req = urllib.request.Request(PUSHGATEWAY, data=body, method="POST")
            urllib.request.urlopen(req, timeout=5)
        except OSError as exc:
            log(f"could not push to Pushgateway ({exc}); decision is still logged")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="retrain even if no drift")
    ap.add_argument("--skip-dvc", action="store_true", help="do not run dvc repro")
    args = ap.parse_args()

    if not args.skip_dvc:
        res = run([DATA_PY, "-m", "dvc", "repro"], cwd="data")
        if res.returncode != 0:
            record("error", "dvc repro failed: " + res.stderr[-200:])
            return 2

    drift = run([DATA_PY, "-m", "tasteos_data.check_drift", "--from-report"], cwd="data")
    if drift.returncode not in (0, 10):
        record("error", "drift check crashed: " + drift.stderr[-200:])
        return 2
    run([DATA_PY, "infra/scripts/push_drift.py"])
    drifted = drift.returncode == 10
    log(f"drift detected: {drifted}")
    if not drifted and not args.force:
        record("skipped", "no drift detected")
        return 0

    for name, mod in (("train", "models.train"), ("evaluate", "models.evaluate")):
        res = run([MODEL_PY, "-u", "-m", mod, "--config", CONFIG])
        if res.returncode != 0:
            record("error", f"{name} failed: " + res.stderr[-200:])
            return 2

    res = run([MODEL_PY, "-m", "models.promotion_gate"])
    if res.returncode != 0:
        record("error", "promotion gate failed: " + res.stderr[-200:])
        return 2

    gate = json.loads(DECISION_FILE.read_text(encoding="utf-8"))
    if gate["decision"] == "PROMOTE":
        record("would_promote", "candidate beats champion; promotion is diagnostic only", gate)
    else:
        record("rejected", "candidate does not beat champion; keeping current model", gate)
    return 0


if __name__ == "__main__":
    sys.exit(main())
