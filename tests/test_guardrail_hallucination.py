"""
Invariant Test Suite: AST/Regex Numerical Guardrails & Circuit Breaker
Verifies zero hallucination invariant and fallback triggering.
"""

import pytest
from carbonq.schemas.contracts import (
    ImmutableCarbonComputationContract,
    ComputationMetrics,
    CategorySummary,
    ConformalUncertainty,
    ShapDriver,
    FactorProvenance
)
from carbonq.assistant.guardrail_verifier import (
    extract_numbers_from_json,
    extract_numerical_tokens,
    verify_numerical_faithfulness
)
from carbonq.assistant.circuit_breaker import generate_fallback_explanation
from carbonq.assistant.ollama_client import GuardrailedAssistantService


@pytest.fixture
def sample_contract():
    return ImmutableCarbonComputationContract(
        computation_id="c7a80b8e-8e5a-4b92-939e-4e4b5003c27e",
        user_id="3fa85f64-5717-4562-b3fc-2c963f66afa6",
        calculation_date="2026-10-02",
        region="IN-NAT",
        metrics=ComputationMetrics(
            baseline_co2e=8.62,
            baseline_std_error=0.45,
            ml_residual_applied=1.12,
            final_hybrid_co2e=9.74
        ),
        category_breakdown={
            "transport": CategorySummary(co2e=3.06, percentage=31.42),
            "electricity": CategorySummary(co2e=3.22, percentage=33.06),
            "food": CategorySummary(co2e=2.82, percentage=28.95),
            "waste": CategorySummary(co2e=0.64, percentage=6.57)
        },
        conformal_uncertainty=ConformalUncertainty(
            lower_bound=8.45,
            upper_bound=11.20,
            confidence_level=0.90,
            interval_width=2.75
        ),
        shap_drivers=[
            ShapDriver(feature="Traffic Congestion Penalty", attribution_kg=0.64, direction="positive"),
            ShapDriver(feature="Cooling Degree Days (AC Load)", attribution_kg=0.48, direction="positive")
        ],
        provenance=[
            FactorProvenance(
                category="electricity",
                factor_id="elec_grid_in_cea_v22_net",
                authority="Central Electricity Authority (CEA)",
                version="22.0",
                scope="Scope 2",
                co2e_factor=0.716
            )
        ]
    )


def test_guardrail_passes_on_faithful_numbers(sample_contract):
    """Output with numbers purely from context must pass verification."""
    contract_dict = sample_contract.model_dump()
    grounded_output = (
        "Your estimated footprint for 2026-10-02 is 9.74 kg CO2e. "
        "Your deterministic baseline is 8.62 kg CO2e, with a machine-learning contextual adjustment "
        "of 1.12 kg CO2e. With 90% confidence, your emissions lie between 8.45 and 11.20 kg CO2e. "
        "Traffic Congestion Penalty added 0.64 kg CO2e."
    )
    is_valid, violations, nums = verify_numerical_faithfulness(grounded_output, contract_dict)
    assert is_valid is True
    assert len(violations) == 0


def test_guardrail_rejects_hallucinated_numbers(sample_contract):
    """Output containing fabricated numbers (e.g. 14.82, 99.5) must be intercepted."""
    contract_dict = sample_contract.model_dump()
    hallucinated_output = (
        "Your footprint is 14.82 kg CO2e because you drove 99.5 km today."
    )
    is_valid, violations, nums = verify_numerical_faithfulness(hallucinated_output, contract_dict)
    assert is_valid is False
    assert len(violations) >= 1
    assert any("14.82" in v for v in violations)


def test_circuit_breaker_deterministic_fallback(sample_contract):
    """Fallback generator emits numbers strictly present in the contract."""
    fallback_text = generate_fallback_explanation(sample_contract)
    assert "9.74" in fallback_text
    assert "8.62" in fallback_text
    assert "1.12" in fallback_text
    assert "8.45" in fallback_text
    assert "11.20" in fallback_text
    
    # Must pass guardrail verification against itself
    is_valid, violations, nums = verify_numerical_faithfulness(fallback_text, sample_contract.model_dump())
    assert is_valid is True
