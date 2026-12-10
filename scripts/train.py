"""Train CarbonQ ML, conformal, and neural models with optional live/gov/open-source data."""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from carbonq.train import run_training_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="CarbonQ Model Training CLI")
    parser.add_argument(
        "--live",
        action="store_true",
        default=False,
        help="Enrich training with live, government, institutional, and open-source feeds.",
    )
    parser.add_argument("--personas", type=int, default=250, help="Number of personas.")
    parser.add_argument("--days", type=int, default=180, help="Number of longitudinal days.")
    args = parser.parse_args()
    run_training_pipeline(
        num_personas=args.personas,
        num_days=args.days,
        use_live_data=args.live,
    )


if __name__ == "__main__":
    main()
