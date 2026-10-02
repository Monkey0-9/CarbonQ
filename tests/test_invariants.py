"""
CarbonQ Master Invariant Verification Suite
Target: ISO 14064-1, GHG Protocol Scope 3, and Scientific Audit Verification.
Audience: JP Morgan Chase ESG, Apple, Amazon Sustainability, IBM Envizi.
"""

import pytest
import numpy as np
import pandas as pd
from carbonq.core.registry import registry
from carbonq.core.normalization import normalize_quantity
from carbonq.core.metrology_engine import calculate_activity_emission, calculate_baseline
from carbonq.core.invariants import project_residual, compute_hybrid_emission, DELTA_MAX_PHYSICAL_DIVERGENCE
from carbonq.data_engine.splits import get_participant_disjoint_split
from carbonq.assistant.guardrail_verifier import verify_numerical_faithfulness
from carbonq.assistant.circuit_breaker import generate_fallback_explanation
from carbonq.schemas.contracts import (
    ImmutableCarbonComputationContract,
    ComputationMetrics,
    CategorySummary,
    ConformalUncertainty,
    ShapDriver
)


def test_scientific_invariant_zero_input():
    """
    Scientific Invariant 1:
    Inputs A_{c,i} = 0 MUST yield E_base = 0.0000 and E_hat = 0.0000.
    """
    act = {
        "category": "transport",
        "activity_type": "car_petrol_compact",
        "raw_quantity": 0.0,
        "raw_unit": "km"
    }
    res = calculate_activity_emission(act)
    assert res["co2e_kg"] == 0.0
    assert res["variance"] == 0.0

    base = calculate_baseline([act])
    assert base["baseline_co2e"] == 0.0

    hybrid_e, bounded_r = compute_hybrid_emission(0.0, 50.0)
    assert hybrid_e == 0.0
    assert bounded_r == 0.0


def test_scientific_invariant_negative_input_rejection():
    """
    Scientific Invariant 2:
    Inputs A_{c,i} < 0 must raise validation error immediately.
    """
    with pytest.raises(ValueError):
        normalize_quantity(-10.0, "km", "km")

    act_neg = {
        "category": "transport",
        "activity_type": "car_petrol_compact",
        "raw_quantity": -15.0,
        "raw_unit": "km"
    }
    with pytest.raises(ValueError):
        calculate_activity_emission(act_neg)


def test_thermodynamic_bounding_invariant():
    """
    Physical Invariant 3:
    Raw residual R_hat MUST be strictly clipped to [-0.35 * E_base, +0.35 * E_base].
    Final hybrid E_hat MUST be >= 0.0.
    """
    e_base = 10.0

    # Extreme positive perturbation (+500.0)
    r_proj_pos = project_residual(500.0, e_base, delta=DELTA_MAX_PHYSICAL_DIVERGENCE)
    assert r_proj_pos == 3.5
    e_hat_pos, _ = compute_hybrid_emission(e_base, 500.0)
    assert e_hat_pos == 13.5

    # Extreme negative perturbation (-500.0)
    r_proj_neg = project_residual(-500.0, e_base, delta=DELTA_MAX_PHYSICAL_DIVERGENCE)
    assert r_proj_neg == -3.5
    e_hat_neg, _ = compute_hybrid_emission(e_base, -500.0)
    assert e_hat_neg == 6.5

    # Near-zero baseline
    r_proj_small = project_residual(-1.0, 0.5, delta=DELTA_MAX_PHYSICAL_DIVERGENCE)
    assert r_proj_small == -0.175


def test_participant_disjoint_leakage_guard():
    """
    Leakage Invariant 4:
    Train Users ∩ Test Users = ∅.
    """
    personas = [f"user_{i:03d}" for i in range(100)]
    days = [1, 2]
    records = []
    for p in personas:
        for d in days:
            records.append({"persona_id": p, "day": d})
    df = pd.DataFrame(records)

    train_df, val_df, test_df = get_participant_disjoint_split(df, train_personas_frac=0.80, val_personas_frac=0.10)

    train_users = set(train_df["persona_id"].unique())
    val_users = set(val_df["persona_id"].unique())
    test_users = set(test_df["persona_id"].unique())

    assert len(train_users.intersection(test_users)) == 0
    assert len(train_users.intersection(val_users)) == 0
    assert len(val_users.intersection(test_users)) == 0


def test_guardrail_adversarial_rejection():
    """
    Audit Invariant 5:
    Simulate LLM output containing ungrounded fabricated numbers.
    Must return False and engage circuit breaker.
    """
    context = {
        "calculation_date": "2026-10-02",
        "final_hybrid_co2e": 9.74,
        "baseline_co2e": 8.62,
        "ml_residual_applied": 1.12
    }

    hallucinated_text = "Your emissions were calculated as 15.89 kg with an extra 42.1 kg penalty."
    is_valid, violations, _ = verify_numerical_faithfulness(hallucinated_text, context)
    assert is_valid is False
    assert len(violations) >= 2


def test_provenance_integrity_invariant():
    """
    Audit Invariant 6:
    Every calculation must trace back to a valid certified factor_id, version, and authority.
    """
    factors = registry.list_all()
    for f in factors:
        assert f["id"] is not None
        assert f["source_authority"] is not None
        assert f["version"] is not None
        assert f["co2e_factor"] >= 0.0
        assert f["uncertainty_pct"] >= 0.0
        citation = registry.get_provenance_citation(f["id"])
        assert f["version"] in citation
