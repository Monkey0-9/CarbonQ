"""Evaluate conformal calibration: target 90% coverage, width, strata."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from carbonq.evaluation.conformal import main

if __name__ == "__main__":
    main()
