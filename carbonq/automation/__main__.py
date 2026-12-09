"""CLI for the CarbonQ drift/retraining automation.

Examples
--------
    python -m carbonq.automation --check
    python -m carbonq.automation --check --window-days 14 --json
    python -m carbonq.automation --retrain

``--retrain`` is a no-op unless the drift decision is ``retrain`` and the
24-hour minimum interval has elapsed; the report explains any skip.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict

from carbonq.automation.cycle import DEFAULT_MIN_INTERVAL_HOURS, run_cycle
from carbonq.automation.drift import DriftThresholds


def _print_human(report: Dict[str, Any]) -> None:
    print("CarbonQ drift automation")
    print("-" * 60)
    print(f"status:   {report.get('status')}")
    print(f"decision: {report.get('decision')}")
    if "window_days" in report:
        print(
            "window:   "
            f"{report['window_days']}d "
            f"({report.get('current_days')}) vs reference ({report.get('reference_days')})"
        )
    print(f"max PSI:  {report.get('max_psi', 0.0):.3f}")
    print(f"outliers: {report.get('outlier_rate', 0.0):.3f}")
    recon = report.get("recon_ratio")
    print(f"recon:    {'n/a' if recon is None else f'{recon:.3f}x reference'}")
    for reason in report.get("reasons", []):
        print(f"  - {reason}")
    retrain = report.get("retrain", {})
    print(
        "retrain:  "
        + (
            "performed"
            if retrain.get("performed")
            else f"skipped ({retrain.get('skipped_reason') or retrain.get('error')})"
        )
    )
    if report.get("report_path"):
        print(f"report:   {report['report_path']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="measure drift and write a report (default action)"
    )
    parser.add_argument(
        "--retrain", action="store_true", help="retrain when drift policy recommends it"
    )
    parser.add_argument("--window-days", type=int, default=30)
    parser.add_argument("--min-interval-hours", type=int, default=DEFAULT_MIN_INTERVAL_HOURS)
    parser.add_argument("--json", action="store_true", help="print the full JSON report")
    args = parser.parse_args(argv)

    report = run_cycle(
        retrain=args.retrain,
        window_days=args.window_days,
        min_interval_hours=args.min_interval_hours,
        thresholds=DriftThresholds(),
    )

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        _print_human(report)

    # Exit 2 signals "retraining recommended" for schedulers that gate on it.
    if report.get("decision") == "retrain" and not args.retrain:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
