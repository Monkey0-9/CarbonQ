"""Missingness masks in the Carbon-Weighted Autoencoder channel order."""

from __future__ import annotations

from typing import Dict, List

ACTIVITY_COLUMNS: List[str] = ["km_car", "km_metro", "km_2w", "kwh_elec", "food_co2e", "waste_kg"]


def build_mask(observed: Dict[str, bool]) -> Dict[str, bool]:
    """Build a full 6-channel mask; unspecified channels default to missing."""
    mask = {col: bool(observed.get(col, False)) for col in ACTIVITY_COLUMNS}
    return mask


def validate_mask(mask: Dict[str, bool]) -> Dict[str, bool]:
    """Reject unknown channels and non-boolean entries (fail closed)."""
    unknown = sorted(set(mask) - set(ACTIVITY_COLUMNS))
    if unknown:
        raise ValueError(f"Unknown mask channels rejected: {unknown}")
    validated = {}
    for col in ACTIVITY_COLUMNS:
        value = mask.get(col, False)
        if not isinstance(value, bool):
            raise ValueError(f"Mask channel '{col}' must be boolean (got {value!r}).")
        validated[col] = value
    return validated


def to_imputer_row(values: Dict[str, float], mask: Dict[str, bool]) -> List[float]:
    """Materialize the autoencoder input row: missing channels become NaN."""
    import math

    validated = validate_mask(mask)
    return [
        float(values.get(col, math.nan)) if validated[col] else math.nan for col in ACTIVITY_COLUMNS
    ]
