"""
Invariant Test Suite: Metrology Core, Mass Conservation & Thermodynamic Safety
"""

import pytest
from carbonq.core.registry import registry
from carbonq.core.normalization import normalize_quantity
from carbonq.core.metrology_engine import calculate_activity_emission, calculate_baseline
from carbonq.core.invariants import project_residual, compute_hybrid_emission


def test_registry_loading():
    """Verify factor registry is populated from verified authorities."""
    factors = registry.list_all()
    assert len(factors) >= 15
    
    # CEA electricity
    cea = registry.get_factor("elec_grid_in_cea_v22_net")
    assert cea["co2e_factor"] == 0.716
    assert cea["uncertainty_pct"] == 4.2
    
    # ARAI petrol
    arai = registry.get_factor("trans_car_petrol_compact_arai2024")
    assert arai["co2e_factor"] == 0.142
    
    # IFCT food
    ifct = registry.get_factor("food_diet_lacto_veg_ifct")
    assert ifct["co2e_factor"] == 1.85


def test_dimensional_normalization():
    """Verify strict unit conversion constants."""
    # Miles to km
    km, unit, mult = normalize_quantity(10.0, "miles", "km")
    assert round(km, 4) == 16.0934
    assert mult == 1.609344

    # Megajoules to kWh
    kwh, unit, mult = normalize_quantity(36.0, "MJ", "kWh")
    assert round(kwh, 4) == 10.0

    # Pounds to kg
    kg, unit, mult = normalize_quantity(100.0, "lb", "kg")
    assert round(kg, 4) == 45.3592

    # Negative inputs raise ValueError
    with pytest.raises(ValueError):
        normalize_quantity(-5.0, "miles", "km")


def test_zero_input_zero_carbon_invariant():
    """Verify Zero Input = Strictly Zero Carbon."""
    act = {
        "category": "transport",
        "activity_type": "car_petrol_compact",
        "raw_quantity": 0.0,
        "raw_unit": "km",
        "quality_grade": "tier1_self_reported"
    }
    res = calculate_activity_emission(act)
    assert res["co2e_kg"] == 0.0
    assert res["variance"] == 0.0

    base_res = calculate_baseline([act])
    assert base_res["baseline_co2e"] == 0.0
    assert base_res["baseline_std_error"] == 0.0

    hybrid_e, bounded_r = compute_hybrid_emission(0.0, 5.0)
    assert hybrid_e == 0.0
    assert bounded_r == 0.0


def test_thermodynamic_bounding_layer():
    """Verify |R_proj| <= 0.35 * E_base and non-negativity."""
    base_co2e = 10.0

    # Positive extreme residual (+100.0) -> must clip to +3.5
    r_proj = project_residual(100.0, base_co2e, delta=0.35)
    assert round(r_proj, 4) == 3.5

    hybrid_e, bounded_r = compute_hybrid_emission(base_co2e, 100.0)
    assert round(hybrid_e, 4) == 13.5
    assert round(bounded_r, 4) == 3.5

    # Negative extreme residual (-100.0) -> must clip to -3.5
    r_proj_neg = project_residual(-100.0, base_co2e, delta=0.35)
    assert round(r_proj_neg, 4) == -3.5

    hybrid_e_neg, bounded_r_neg = compute_hybrid_emission(base_co2e, -100.0)
    assert round(hybrid_e_neg, 4) == 6.5
    assert round(bounded_r_neg, 4) == -3.5


def test_baseline_calculation_and_error_propagation():
    """Verify multi-activity baseline computation and analytical uncertainty propagation."""
    activities = [
        {
            "category": "transport",
            "activity_type": "car_petrol_compact",
            "raw_quantity": 20.0,
            "raw_unit": "km",
            "quality_grade": "tier1_self_reported"
        },
        {
            "category": "electricity",
            "activity_type": "grid_power_net",
            "raw_quantity": 5.0,
            "raw_unit": "kWh",
            "quality_grade": "tier2_receipt_verified"
        }
    ]
    res = calculate_baseline(activities)
    assert res["baseline_co2e"] > 0.0
    assert res["baseline_std_error"] > 0.0
    assert "transport" in res["category_breakdown"]
    assert "electricity" in res["category_breakdown"]
    assert len(res["provenance"]) == 2


def test_factor_registry_validation():
    """Verify registry metrology validation detects zero errors and computes hashes."""
    val = registry.validate_registry()
    assert val["status"] == "valid"
    assert val["total_factors"] >= 20
    assert len(val["errors"]) == 0
    assert len(val["warnings"]) == 0
    # Every factor must possess an individual SHA-256 hash
    for f in registry.list_all():
        assert "hash" in f
        assert len(f["hash"]) == 64

