"""Read A's drift report and publish tasteos_drift_status to the Pushgateway.

1 = ok (no drift), 0 = drift detected. Run on the server:
    python3 infra/scripts/push_drift.py [path/to/drift_report.json]
"""

import json
import sys
import urllib.request

PUSHGATEWAY = "http://localhost:9091/metrics/job/drift_check"
DEFAULT_REPORT = "data/reports/drift_report.json"


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_REPORT
    with open(path, encoding="utf-8") as f:
        report = json.load(f)
    status = 0 if report["drift_detected"] else 1
    psi = report.get("max_psi", 0)
    body = f"tasteos_drift_status {status}\ntasteos_drift_max_psi {psi}\n".encode()
    urllib.request.urlopen(urllib.request.Request(PUSHGATEWAY, data=body, method="POST"))
    print(f"pushed tasteos_drift_status={status} (max_psi={report.get('max_psi')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
