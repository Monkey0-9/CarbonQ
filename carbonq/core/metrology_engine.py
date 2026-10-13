"""
CarbonQ Metrology Engine
Computes deterministic baseline emissions E_base and propagates analytical standard error
according to the Guide to the Expression of Uncertainty in Measurement (GUM) and ISO 14064-1.
"""

import math
from typing import Any, Dict, List

from carbonq.core.normalization import normalize_quantity
from carbonq.core.registry import registry

QUALITY_GRADE_UNCERTAINTY = {
    "tier3_sensor_telemetry": 0.02,  # 2% instrument precision error
    "tier2_receipt_verified": 0.05,  # 5% verification precision error
    "tier1_self_reported": 0.10,  # 10% self-reporting estimation error
}


def calculate_activity_emission(activity: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calculates emission for an individual activity with full provenance.

    Args:
        activity: Dict containing:
            - category: str (transport, electricity, food, waste, consumption)
            - activity_type: str (e.g. car_petrol, grid_power)
            - raw_quantity: float
            - raw_unit: str
            - factor_id: Optional[str]
            - quality_grade: Optional[str]

    Returns:
        Dict with normalized quantity, factor info, co2e, and variance
    """
    raw_qty = float(activity["raw_quantity"])
    if not math.isfinite(raw_qty) or math.isnan(raw_qty):
        raise ValueError(
            f"Physical Invariant Violated: raw_quantity must be a finite number ({raw_qty})"
        )
    if raw_qty < 0.0:
        raise ValueError(
            f"Physical Invariant Violated: raw_quantity cannot be negative ({raw_qty})"
        )

    # If raw_qty is strictly 0, emission is strictly 0 (Conservation of Mass)
    if raw_qty == 0.0:
        factor_id = activity.get("factor_id")
        factor = (
            registry.get_factor(factor_id)
            if factor_id
            else registry.find_factor(activity["category"], activity["activity_type"])
        )
        return {
            "category": activity["category"],
            "activity_type": activity["activity_type"],
            "raw_quantity": 0.0,
            "raw_unit": activity["raw_unit"],
            "normalized_quantity": 0.0,
            "normalized_unit": factor["primary_unit"],
            "factor_id": factor["id"],
            "factor_value": float(factor["co2e_factor"]),
            "authority": factor["source_authority"],
            "version": factor["version"],
            "scope": factor.get("scope", "Scope 3"),
            "quality_grade": activity.get("quality_grade", "tier1_self_reported"),
            "co2e_kg": 0.0,
            "co2e_kg_raw": 0.0,
            "variance": 0.0,
        }

    factor_id = activity.get("factor_id")
    if factor_id:
        factor = registry.get_factor(factor_id)
    else:
        factor = registry.find_factor(activity["category"], activity["activity_type"])

    target_unit = factor["primary_unit"]
    norm_qty, canon_unit, _ = normalize_quantity(raw_qty, activity["raw_unit"], target_unit)

    ef = float(factor["co2e_factor"])
    co2e = norm_qty * ef

    # Analytical variance propagation:
    # σ²_EF = (EF * uncertainty_pct / 100)²
    sigma_ef = ef * (float(factor.get("uncertainty_pct", 5.0)) / 100.0)

    # σ²_A = (A * measurement_precision_pct)²
    q_grade = activity.get("quality_grade", "tier1_self_reported")
    sigma_a_rel = QUALITY_GRADE_UNCERTAINTY.get(q_grade, 0.10)
    sigma_a = norm_qty * sigma_a_rel

    # Var = A² * σ²_EF + EF² * σ²_A
    item_variance = (norm_qty**2) * (sigma_ef**2) + (ef**2) * (sigma_a**2)

    return {
        "category": activity["category"],
        "activity_type": activity["activity_type"],
        "raw_quantity": raw_qty,
        "raw_unit": activity["raw_unit"],
        "normalized_quantity": round(norm_qty, 4),
        "normalized_unit": canon_unit,
        "factor_id": factor["id"],
        "factor_value": ef,
        "authority": factor["source_authority"],
        "version": factor["version"],
        "scope": factor.get("scope", "Scope 3"),
        "quality_grade": q_grade,
        "co2e_kg": round(co2e, 4),
        "co2e_kg_raw": co2e,
        "variance": item_variance,
    }


def calculate_baseline(activities: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Computes deterministic E_base, analytical standard error, and category breakdowns.

    Args:
        activities: List of activity dictionaries

    Returns:
        Dict with baseline_co2e, baseline_std_error, category_breakdown, provenance, and items
    """
    total_co2e_raw = 0.0
    total_variance = 0.0
    category_totals_raw = {
        "transport": 0.0,
        "electricity": 0.0,
        "food": 0.0,
        "waste": 0.0,
        "consumption": 0.0,
    }
    processed_items = []
    provenance_list = []
    seen_factors = set()

    for act in activities:
        res = calculate_activity_emission(act)
        processed_items.append(res)

        cat = res["category"]
        c_val_raw = res.get("co2e_kg_raw", res["co2e_kg"])

        total_co2e_raw += c_val_raw
        total_variance += res["variance"]

        if cat in category_totals_raw:
            category_totals_raw[cat] += c_val_raw
        else:
            category_totals_raw[cat] = c_val_raw

        fid = res["factor_id"]
        if fid not in seen_factors:
            seen_factors.add(fid)
            provenance_list.append(
                {
                    "category": cat,
                    "factor_id": fid,
                    "authority": res["authority"],
                    "version": res["version"],
                    "scope": res["scope"],
                    "co2e_factor": res["factor_value"],
                    "citation": registry.get_provenance_citation(fid),
                }
            )

    std_error = math.sqrt(total_variance) if total_variance > 0.0 else 0.0

    category_breakdown = {}
    for cat, val in category_totals_raw.items():
        pct = (val / total_co2e_raw * 100.0) if total_co2e_raw > 0.0 else 0.0
        category_breakdown[cat] = {"co2e": round(val, 4), "percentage": round(pct, 2)}

    return {
        "baseline_co2e": round(total_co2e_raw, 4),
        "baseline_std_error": round(std_error, 4),
        "category_breakdown": category_breakdown,
        "provenance": provenance_list,
        "items": processed_items,
    }
