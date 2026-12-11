#!/usr/bin/env bash
# Demo helper: one action per call, run on the server. Used by the "Demo actions" workflow.
set -u
cd "$HOME/TasteOS" || exit 1
DVC_BIN="$HOME/dvcenv/bin"
export PATH="$DVC_BIN:$PATH"
export MLFLOW_TRACKING_URI="${MLFLOW_TRACKING_URI:-http://localhost:5000}"

case "${1:-}" in
  inject_drift)
    (cd data && "$DVC_BIN/python" -m tasteos_data.simulate --mode shifted)
    ;;
  publish_drift)
    (cd data && "$DVC_BIN/dvc" repro) && "$DVC_BIN/python" infra/scripts/push_drift.py
    ;;
  start_loop)
    nohup setsid python3 infra/retrain/retrain.py > /tmp/retrain_run.log 2>&1 < /dev/null &
    echo "loop started; run loop_status to follow it"
    ;;
  loop_status)
    tail -n 8 /tmp/retrain_run.log | cut -c1-300
    tail -n 1 infra/retrain/decisions.jsonl | cut -c1-500
    if pgrep -f "retrain[.]py" > /dev/null; then echo "STATUS: running"; else echo "STATUS: not running"; fi
    ;;
  simulate_promote_v2)
    "$HOME/modelenv/bin/python" infra/retrain/rollback.py --version 2
    ;;
  rollback_to_v1)
    "$HOME/modelenv/bin/python" infra/retrain/rollback.py --version 1
    ;;
  restart_api)
    docker compose restart api && sleep 40 && curl -s localhost:8000/health | cut -c1-300
    ;;
  reset)
    rm -f data/feedback/inbox/feedback_sim_*.csv
    (cd data && "$DVC_BIN/dvc" repro) && "$DVC_BIN/python" infra/scripts/push_drift.py
    ;;
  *)
    echo "unknown action: ${1:-}"
    exit 2
    ;;
esac
