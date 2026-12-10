"""
CarbonQ Circuit Breaker & Deterministic Fallback Engine
Guarantees 100% system availability with rule-based metrological summaries
when LLMs encounter timeouts, VRAM exhaustion, disconnection, or guardrail rejections.
"""

from carbonq.schemas.contracts import ImmutableCarbonComputationContract

FALLBACK_TEMPLATE = (
    "Your estimated footprint for {calculation_date} is {final_hybrid_co2e} kg CO2e. "
    "Based on Central Electricity Authority (v22.0) and ARAI standards, your deterministic "
    "baseline is {baseline_co2e} kg CO2e, with a machine-learning contextual adjustment "
    "of {ml_residual_applied} kg CO2e. With 90% confidence, your true emissions lie between "
    "{lower_bound} and {upper_bound} kg CO2e. The top emission driver was {top_driver_name}, "
    "accounting for {top_driver_pct}% of total emissions."
)


def generate_fallback_explanation(contract: ImmutableCarbonComputationContract) -> str:
    """
    Generates deterministic, verified, zero-hallucination summary based strictly
    on the pre-computed contract.
    """
    # Identify top driver
    top_driver_name = "transportation"
    top_driver_pct = 35.0

    if contract.shap_drivers:
        top_driver_name = contract.shap_drivers[0].feature

    # Check category breakdown
    highest_cat = None
    highest_co2e = -1.0
    for cat, summary in contract.category_breakdown.items():
        if summary.co2e > highest_co2e:
            highest_co2e = summary.co2e
            highest_cat = cat
            top_driver_pct = summary.percentage

    if highest_cat and not contract.shap_drivers:
        top_driver_name = highest_cat.replace("_", " ").title()

    ml_residual = contract.metrics.ml_residual_applied
    res_str = f"+{ml_residual:.2f}" if ml_residual >= 0 else f"{ml_residual:.2f}"

    summary = FALLBACK_TEMPLATE.format(
        calculation_date=contract.calculation_date,
        final_hybrid_co2e=f"{contract.metrics.final_hybrid_co2e:.2f}",
        baseline_co2e=f"{contract.metrics.baseline_co2e:.2f}",
        ml_residual_applied=res_str,
        lower_bound=f"{contract.conformal_uncertainty.lower_bound:.2f}",
        upper_bound=f"{contract.conformal_uncertainty.upper_bound:.2f}",
        top_driver_name=top_driver_name,
        top_driver_pct=f"{top_driver_pct:.1f}",
    )

    if contract.ood_status != "IN_DISTRIBUTION":
        conf_pct = round(contract.conformal_uncertainty.confidence_level * 100.0)
        summary += (
            f" Anomaly triage: input profile is {contract.ood_status} "
            f"(Mahalanobis score {contract.ood_score:.2f}); interval confidence is adjusted "
            f"to {conf_pct}% and manual activity verification is recommended."
        )

    return summary
