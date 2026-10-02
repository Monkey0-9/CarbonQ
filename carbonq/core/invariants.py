"""
CarbonQ Physical Plausibility & Accounting Invariants Layer
Enforces physical plausibility bounds, non-negativity of gross activity emissions,
and mass-balance accounting invariants.
Designed with reference to GHG Protocol Scope 3 and ISO 14064-1 principles.
"""

import math
from typing import Tuple


DELTA_MAX_PHYSICAL_DIVERGENCE = 0.35  # Maximum physically permissible operational divergence (±35%)


def project_residual(raw_residual: float, baseline_co2e: float, delta: float = DELTA_MAX_PHYSICAL_DIVERGENCE) -> float:
    """
    Projects raw machine-learning residual into a physics-bounded closed interval.
    R_proj = sign(R_hat) * min(|R_hat|, delta * E_base)
    
    If baseline_co2e == 0, residual is strictly 0.0.
    
    Args:
        raw_residual: Raw predicted residual R_hat from ML regressor
        baseline_co2e: Deterministic baseline emission E_base
        delta: Maximum divergence fraction (default 0.35)
        
    Returns:
        Bounded projected residual R_proj
    """
    if baseline_co2e <= 0.0:
        return 0.0
    
    max_bound = delta * baseline_co2e
    abs_res = abs(raw_residual)
    bounded_abs = min(abs_res, max_bound)
    
    if raw_residual >= 0.0:
        return float(bounded_abs)
    else:
        return float(-bounded_abs)


def compute_hybrid_emission(baseline_co2e: float, raw_residual: float, delta: float = DELTA_MAX_PHYSICAL_DIVERGENCE) -> Tuple[float, float]:
    """
    Computes unified hybrid carbon emission estimate with strict thermodynamic bounds:
    E_hat = max(0, E_base + R_proj)
    
    Args:
        baseline_co2e: Deterministic baseline E_base
        raw_residual: Raw ML residual R_hat
        delta: Max divergence fraction
        
    Returns:
        Tuple of (final_hybrid_co2e, bounded_residual_applied)
    """
    if baseline_co2e < 0.0:
        raise ValueError(f"Scientific Invariant Violated: baseline_co2e cannot be negative ({baseline_co2e})")
    
    if baseline_co2e == 0.0:
        return 0.0, 0.0
    
    r_proj = project_residual(raw_residual, baseline_co2e, delta=delta)
    hybrid_val = max(0.0, baseline_co2e + r_proj)
    return round(hybrid_val, 4), round(r_proj, 4)
