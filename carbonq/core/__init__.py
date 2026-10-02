"""CarbonQ Core Metrology Package"""
from carbonq.core.registry import MetrologicalFactorRegistry, registry
from carbonq.core.normalization import normalize_quantity, UNIT_CONVERSION_FACTORS
from carbonq.core.metrology_engine import calculate_activity_emission, calculate_baseline
from carbonq.core.invariants import project_residual, compute_hybrid_emission, DELTA_MAX_PHYSICAL_DIVERGENCE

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
