"""Dimensional normalization invariants (spec 1.2)."""

CONVERSIONS = {
    "mi_to_km": 1.609344,
    "mj_to_kwh": 1 / 3.6,
    "btu_to_kwh": 0.000293071,
    "lb_to_kg": 0.45359237,
}


def normalize(quantity: float, unit: str) -> tuple[float, str]:
    if quantity < 0:
        raise ValueError("quantity must be >= 0")
    u = unit.strip().lower()
    if u in ("mi", "mile", "miles"):
        return quantity * CONVERSIONS["mi_to_km"], "km"
    if u == "mj":
        return quantity * CONVERSIONS["mj_to_kwh"], "kWh"
    if u in ("btu", "btus"):
        return quantity * CONVERSIONS["btu_to_kwh"], "kWh"
    if u in ("lb", "lbs", "pound"):
        return quantity * CONVERSIONS["lb_to_kg"], "kg"
    if u == "cylinder":
        return quantity * 0.473, "kg"  # 14.2kg / 30 days
    return quantity, unit
