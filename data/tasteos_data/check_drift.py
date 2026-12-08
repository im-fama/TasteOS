"""Drift pass/fail check for E's retrain.py. Owner: A.

Python:
    from tasteos_data.check_drift import check_drift
    result = check_drift()          # runs a fresh drift report
    if result.drifted: ...retrain...

Shell (exit codes make it easy to use from bash or GitHub Actions):
    python -m tasteos_data.check_drift            # 0 = no drift, 10 = drift detected, 1 = error
    python -m tasteos_data.check_drift --force    # always report drift
                                                  # (demo / testing the retrain path)

"Drifted" means at least one feature has PSI above params.yaml drift.psi_fail
(0.25). "insufficient_data" (fewer than drift.min_rows new ratings) counts as
NOT drifted, so retraining never starts on a handful of ratings.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from . import drift

EXIT_NO_DRIFT, EXIT_DRIFT = 0, 10


@dataclass
class DriftResult:
    drifted: bool
    status: str  # stable | moderate | major | insufficient_data
    max_psi: float | None
    worst_feature: str | None
    comparison: str
    n_current: int
    report_path: str
    reason: str


def check_drift(
    processed_dir: str = "processed",
    report_dir: str = "reports",
    current: str | None = None,
    from_report: bool = False,
    force: bool = False,
) -> DriftResult:
    report_path = Path(report_dir) / "drift_report.json"
    if from_report:
        report = json.loads(report_path.read_text())
    else:
        argv = ["--processed-dir", processed_dir, "--report-dir", report_dir]
        if current:
            argv += ["--current", current]
        report = drift.main(argv)

    drifted = bool(report["drift_detected"]) or force
    if force:
        reason = "forced by --force"
    elif report["status"] == "insufficient_data":
        reason = report.get("note", "not enough new data")
    elif drifted:
        reason = (
            f"{report['worst_feature']} PSI {report['max_psi']} > {report['thresholds']['fail']}"
        )
    else:
        reason = f"max PSI {report['max_psi']} <= {report['thresholds']['fail']}"
    return DriftResult(
        drifted,
        report["status"],
        report.get("max_psi"),
        report.get("worst_feature"),
        report["comparison"],
        report["n_current"],
        str(report_path),
        reason,
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--processed-dir", default="processed")
    ap.add_argument("--report-dir", default="reports")
    ap.add_argument("--current")
    ap.add_argument(
        "--from-report", action="store_true", help="read the last report instead of recomputing"
    )
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--json", action="store_true", help="print the result as one JSON line")
    a = ap.parse_args(argv)
    r = check_drift(a.processed_dir, a.report_dir, a.current, a.from_report, a.force)
    print(
        json.dumps(asdict(r))
        if a.json
        else f"DRIFT {'DETECTED' if r.drifted else 'NOT DETECTED'}: {r.reason}"
    )
    return EXIT_DRIFT if r.drifted else EXIT_NO_DRIFT


if __name__ == "__main__":
    sys.exit(main())
