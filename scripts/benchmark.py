"""Run experiments A-D benchmark suite (baseline vs ML vs hybrid)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from carbonq.benchmarks.run_all import main

if __name__ == "__main__":
    main()
