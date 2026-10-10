"""
CarbonQ Property-Based Invariant Verification Suite
Uses Hypothesis to rigorously test physical plausibility, accounting invariants,
and numerical stability across thousands of generated inputs.
"""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from carbonq.core.invariants import (
    DELTA_MAX_PHYSICAL_DIVERGENCE,
    compute_hybrid_emission,
    project_residual,
)
from carbonq.core.metrology_engine import calculate_activity_emission
from carbonq.core.registry import registry


# Strategies for generating valid activities
@st.composite
def valid_activity_strategy(draw):
    all_factors = registry.list_all()
    factor = draw(st.sampled_from(all_factors))
    quantity = draw(
        st.floats(min_value=0.0, max_value=10000.0, allow_nan=False, allow_infinity=False)
    )
    return {
        "category": factor["category"],
        "activity_type": factor.get("subcategory", factor["id"]),
        "raw_quantity": quantity,
        "raw_unit": factor["primary_unit"],
        "factor_id": factor["id"],
        "quality_grade": draw(
            st.sampled_from(
                ["tier1_self_reported", "tier2_receipt_verified", "tier3_sensor_telemetry"]
            )
        ),
    }


class TestPropertyBasedInvariants:
    @given(st.floats(min_value=-1000.0, max_value=-0.0001, allow_nan=False, allow_infinity=False))
    def test_negative_activity_strictly_rejected(self, negative_qty):
        """Property: Ingestion must reject negative activity quantities."""
        act = {
            "category": "transport",
            "activity_type": "car_petrol_compact",
            "raw_quantity": negative_qty,
            "raw_unit": "km",
        }
        with pytest.raises(ValueError):
            calculate_activity_emission(act)

    @given(valid_activity_strategy())
    def test_zero_input_has_zero_gross_emissions(self, activity):
        """Property: Exactly zero input quantity yields strictly zero gross emissions."""
        activity["raw_quantity"] = 0.0
        result = calculate_activity_emission(activity)
        assert result["co2e_kg"] == 0.0
        assert result["variance"] == 0.0

    @given(valid_activity_strategy())
    def test_factor_calculation_is_non_negative(self, activity):
        """Property: Any non-negative quantity multiplied by factor is non-negative."""
        result = calculate_activity_emission(activity)
        assert result["co2e_kg"] >= 0.0
        assert result["variance"] >= 0.0

    @given(valid_activity_strategy())
    def test_same_input_same_factor_same_result(self, activity):
        """Property: Deterministic calculation: f(x) == f(x) bit-exact."""
        res1 = calculate_activity_emission(activity)
        res2 = calculate_activity_emission(activity)
        assert res1["co2e_kg"] == res2["co2e_kg"]
        assert res1["variance"] == res2["variance"]

    @given(
        st.floats(min_value=0.0, max_value=500.0, allow_nan=False, allow_infinity=False),
        st.floats(min_value=-500.0, max_value=500.0, allow_nan=False, allow_infinity=False),
    )
    def test_projection_layer_bounds_residual(self, baseline, raw_residual):
        """Property: Projected residual |R_proj| <= delta * E_base, and E_hybrid >= 0."""
        r_proj = project_residual(raw_residual, baseline, delta=DELTA_MAX_PHYSICAL_DIVERGENCE)
        max_allowed = DELTA_MAX_PHYSICAL_DIVERGENCE * baseline
        assert abs(r_proj) <= max_allowed + 1e-9

        hybrid_val, applied_proj = compute_hybrid_emission(
            baseline, raw_residual, delta=DELTA_MAX_PHYSICAL_DIVERGENCE
        )
        assert hybrid_val >= 0.0
        assert applied_proj == round(r_proj, 4)

    @given(
        st.floats(min_value=0.0, max_value=1000.0, allow_nan=False, allow_infinity=False),
        st.floats(min_value=0.0, max_value=1000.0, allow_nan=False, allow_infinity=False),
    )
    def test_monotonicity_of_deterministic_baseline(self, q1, q2):
        """Property: For any single activity category, q1 <= q2 => E(q1) <= E(q2)."""
        act1 = {
            "category": "transport",
            "activity_type": "car_petrol_compact",
            "raw_quantity": min(q1, q2),
            "raw_unit": "km",
        }
        act2 = {
            "category": "transport",
            "activity_type": "car_petrol_compact",
            "raw_quantity": max(q1, q2),
            "raw_unit": "km",
        }
        res1 = calculate_activity_emission(act1)
        res2 = calculate_activity_emission(act2)
        assert res1["co2e_kg"] <= res2["co2e_kg"]
