"""
CarbonQ Dimensional Normalization Subsystem
Enforces programmatic, audited unit conversion invariants prior to emission calculation ingestion.
Standard: GHG Protocol Scope 3 & ISO 14064-1.
"""

import math
from typing import Tuple

# Canonical conversion multipliers: key = (source_unit.lower(), target_canonical_unit.lower())
UNIT_CONVERSION_FACTORS = {
    # Length / Distance -> km
    ("miles", "km"): 1.609344,
    ("mi", "km"): 1.609344,
    ("kilometer", "km"): 1.0,
    ("km", "km"): 1.0,
    ("m", "km"): 0.001,
    ("meters", "km"): 0.001,
    ("passenger_km", "passenger_km"): 1.0,
    ("p-km", "passenger_km"): 1.0,
    ("km", "passenger_km"): 1.0,
    ("passenger_km", "km"): 1.0,
    ("miles", "passenger_km"): 1.609344,
    # Energy -> kWh
    ("megajoules", "kwh"): 0.2777777777777778,
    ("mj", "kwh"): 0.2777777777777778,
    ("btu", "kwh"): 0.00029307107,
    ("british_thermal_units", "kwh"): 0.00029307107,
    ("kwh", "kwh"): 1.0,
    ("kilowatt_hours", "kwh"): 1.0,
    ("mwh", "kwh"): 1000.0,
    # Mass -> kg
    ("pounds", "kg"): 0.45359237,
    ("lb", "kg"): 0.45359237,
    ("lbs", "kg"): 0.45359237,
    ("kilogram", "kg"): 1.0,
    ("kg", "kg"): 1.0,
    ("grams", "kg"): 0.001,
    ("g", "kg"): 0.001,
    ("tonnes", "kg"): 1000.0,
    ("metric_ton", "kg"): 1000.0,
    # Time / Duration -> day
    ("day", "day"): 1.0,
    ("days", "day"): 1.0,
    ("week", "day"): 7.0,
    ("month", "day"): 30.0,
    # Discrete count
    ("item", "item"): 1.0,
    ("items", "item"): 1.0,
    ("unit", "item"): 1.0,
    ("garment", "item"): 1.0,
    # Cooking gas cylinder -> kg / day
    ("cylinder", "kg"): 14.2,  # 1 standard domestic LPG cylinder = 14.2 kg
    ("cylinder_day", "kg"): 14.2 / 30.0,  # ~0.4733 kg/day
}


def normalize_quantity(
    raw_quantity: float, raw_unit: str, target_canonical_unit: str
) -> Tuple[float, str, float]:
    """
    Normalizes a raw quantity to its verified canonical unit.

    Args:
        raw_quantity: Non-negative magnitude reported by user or telemetry
        raw_unit: Unit string submitted (e.g. 'miles', 'lb', 'MJ')
        target_canonical_unit: Canonical factor unit required by registry (e.g. 'km', 'kg', 'kWh')

    Returns:
        Tuple of (normalized_quantity, canonical_unit, conversion_multiplier)

    Raises:
        ValueError: If quantity is negative or if unit conversion is unsupported
    """
    if not math.isfinite(raw_quantity) or math.isnan(raw_quantity):
        raise ValueError(
            f"Physical invariant violation: raw_quantity must be a finite number ({raw_quantity})"
        )
    if raw_quantity < 0.0:
        raise ValueError(
            f"Non-negative physical invariant violation: raw_quantity cannot be negative ({raw_quantity})"
        )

    u_src = raw_unit.strip().lower()
    u_tgt = target_canonical_unit.strip().lower()

    if u_src == u_tgt:
        return float(raw_quantity), target_canonical_unit, 1.0

    pair = (u_src, u_tgt)
    if pair in UNIT_CONVERSION_FACTORS:
        multiplier = UNIT_CONVERSION_FACTORS[pair]
        normalized_val = float(raw_quantity) * multiplier
        return normalized_val, target_canonical_unit, multiplier

    raise ValueError(
        f"Unsupported dimensional normalization from '{raw_unit}' to canonical '{target_canonical_unit}'."
    )
