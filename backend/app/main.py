"""CarbonQ Authoritative FastAPI Gateway.

Unified production API gateway bridging carbonq.api.main with PostgreSQL persistence,
trained LightGBM residual learning, Conformal Quantile Regression (CQR),
and TreeSHAP feature attributions.
"""

import os
import sys

# Ensure repository root is on sys.path so carbonq package is fully discoverable
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from carbonq.api.main import app

# Export authoritative FastAPI instance
__all__ = ["app"]
