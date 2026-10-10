"""CarbonQ Core Metrology Package"""

from carbonq.core.invariants import (
    DELTA_MAX_PHYSICAL_DIVERGENCE,
    compute_hybrid_emission,
    project_residual,
)
from carbonq.core.metrology_engine import calculate_activity_emission, calculate_baseline
from carbonq.core.normalization import UNIT_CONVERSION_FACTORS, normalize_quantity
from carbonq.core.registry import MetrologicalFactorRegistry, registry

__all__ = [
    "MetrologicalFactorRegistry",
    "registry",
    "normalize_quantity",
    "UNIT_CONVERSION_FACTORS",
    "calculate_activity_emission",
    "calculate_baseline",
    "project_residual",
    "compute_hybrid_emission",
    "DELTA_MAX_PHYSICAL_DIVERGENCE",
]
