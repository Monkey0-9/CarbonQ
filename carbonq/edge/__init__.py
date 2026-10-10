"""CarbonQ edge ingestion package (Roadmap Issue #4).

Client-side trip vectorizer, missingness-mask builder, and offline buffer.
Converts high-frequency GPS pings into discrete trip vectors so the
/batch endpoint receives kilometers — not raw tracks.
"""

from carbonq.edge.buffer import OfflineBuffer
from carbonq.edge.masks import ACTIVITY_COLUMNS, build_mask, validate_mask
from carbonq.edge.vectorizer import TripVector, vectorize_pings

__all__ = [
    "ACTIVITY_COLUMNS",
    "OfflineBuffer",
    "TripVector",
    "build_mask",
    "validate_mask",
    "vectorize_pings",
]
