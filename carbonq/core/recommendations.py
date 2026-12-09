"""
CarbonQ Metrologically Grounded Deterministic Recommendation Engine
Generates actionable, Pareto-ranked decarbonization pathways based on
rigorous GHG Protocol Scope 3 metrology and certified emission factors.
Audience: Enterprise ESG, Household Decarbonization, Compliance Auditing.
"""

from typing import Any, Dict, List, Optional

from carbonq.core.normalization import normalize_quantity
from carbonq.core.registry import registry
from carbonq.schemas.contracts import (
    ActionableRecommendation,
    RecommendationPlanResponse,
)

# Standard decarbonization transition templates
TRANSITION_CATALOG: List[Dict[str, Any]] = [
    # --- Transport Transitions ---
    {
        "id": "trans-ev-shift",
        "category": "transport",
        "title": "Transition from ICE Private Vehicle to Electric Mobility",
        "trigger_types": ["car_petrol_compact", "car_diesel_suv", "car_petrol_sedan"],
        "target_type": "car_electric_suv",
        "description": "Replace internal combustion vehicle miles with battery-electric vehicle charged on standard grid.",
        "feasibility": "Medium",
        "capex_tier": "High",
        "inr_saving_per_unit": 5.20,  # ~5.2 INR saved per km fuel vs electric
    },
    {
        "id": "trans-metro-modal-shift",
        "category": "transport",
        "title": "Shift Commute to Rapid Transit / Metro Rail",
        "trigger_types": ["car_petrol_compact", "car_diesel_suv", "two_wheeler_ice"],
        "target_type": "metro_rail",
        "description": "Shift motorized personal transit distance to electrified urban metro rail systems.",
        "feasibility": "High",
        "capex_tier": "None",
        "inr_saving_per_unit": 6.80,  # saved per km compared to car
    },
    # --- Electricity Transitions ---
    {
        "id": "elec-solar-rooftop",
        "category": "electricity",
        "title": "Deploy Distributed Rooftop Solar Photovoltaic Net-Metering",
        "trigger_types": ["grid_power_net"],
        "target_type": "solar_rooftop_offset",
        "description": "Offset thermal grid imports with behind-the-meter crystalline silicon rooftop solar generation.",
        "feasibility": "Medium",
        "capex_tier": "Medium",
        "inr_saving_per_unit": 6.50,  # INR saved per kWh imported from grid
    },
    # --- Food & Diet Transitions ---
    {
        "id": "diet-lacto-veg",
        "category": "food",
        "title": "Shift to Sustainable Lacto-Vegetarian Diet",
        "trigger_types": ["diet_non_vegetarian_heavy", "diet_non_vegetarian_moderate"],
        "target_type": "diet_lacto_vegetarian",
        "description": "Adopt plant-forward lacto-vegetarian nutrition with reduced high-methane ruminant proteins.",
        "feasibility": "High",
        "capex_tier": "None",
        "inr_saving_per_unit": 45.0,  # estimated INR saved per day in food expenditure
    },
    # --- Waste Transitions ---
    {
        "id": "waste-composting",
        "category": "waste",
        "title": "Segregate Organic Wet Waste for Aerobic Composting",
        "trigger_types": ["waste_landfill_mixed"],
        "target_type": "waste_composting_aerobic",
        "description": "Divert household kitchen organics from anaerobic landfills to localized aerobic composting.",
        "feasibility": "High",
        "capex_tier": "Low",
        "inr_saving_per_unit": 4.0,
    },
]

FEASIBILITY_WEIGHTS = {"High": 3.0, "Medium": 2.0, "Low": 1.0}


def generate_recommendations_from_activities(
    activities: List[Dict[str, Any]],
    current_daily_co2e: float,
    calculation_id: Optional[str] = None,
) -> RecommendationPlanResponse:
    """
    Evaluates current activities against transition catalog and generates
    Pareto-ranked decarbonization recommendations with full metrological lineage.
    """
    recommendations: List[ActionableRecommendation] = []
    seen_recommendation_ids = set()

    # Pre-lookup factors
    for act in activities:
        cat = act.get("category", "")
        act_type = act.get("activity_type", "")
        raw_q = float(act.get("raw_quantity", act.get("quantity", 0.0)))
        raw_u = act.get("raw_unit", act.get("unit", ""))

        if raw_q <= 0.0:
            continue

        for template in TRANSITION_CATALOG:
            if template["category"] == cat and act_type in template["trigger_types"]:
                rec_id = f"{template['id']}-{act_type}"
                if rec_id in seen_recommendation_ids:
                    continue

                try:
                    orig_factor = registry.find_factor(cat, act_type)
                    target_factor = registry.find_factor(cat, template["target_type"])
                except Exception:
                    continue

                unit = raw_u or orig_factor["primary_unit"]
                norm_orig_q, _, _ = normalize_quantity(raw_q, unit, orig_factor["primary_unit"])
                norm_target_q, _, _ = normalize_quantity(raw_q, unit, target_factor["primary_unit"])

                orig_co2e = norm_orig_q * float(orig_factor["co2e_factor"])
                target_co2e = norm_target_q * float(target_factor["co2e_factor"])

                daily_reduction = max(0.0, orig_co2e - target_co2e)
                if daily_reduction <= 0.001:
                    continue

                annual_reduction = daily_reduction * 365.0
                reduction_pct = (
                    (daily_reduction / current_daily_co2e * 100.0)
                    if current_daily_co2e > 0.0
                    else 0.0
                )
                annual_saving_inr = daily_reduction * template["inr_saving_per_unit"] * 365.0

                feas_score = FEASIBILITY_WEIGHTS.get(template["feasibility"], 1.0)
                # Composite Pareto ranking score
                pareto_score = (
                    (daily_reduction * 5.0)
                    + (feas_score * 2.0)
                    + (1.0 if template["capex_tier"] in ["None", "Low"] else 0.5)
                )

                citation = (
                    f"Baseline: {orig_factor['source_authority']} ({orig_factor['co2e_factor']} kg/{orig_factor['primary_unit']}) "
                    f"-> Target: {target_factor['source_authority']} ({target_factor['co2e_factor']} kg/{target_factor['primary_unit']})"
                )

                recommendations.append(
                    ActionableRecommendation(
                        id=rec_id,
                        title=template["title"],
                        category=cat,
                        action_type=template["id"],
                        description=template["description"],
                        current_activity=f"{raw_q:.1f} {unit} {act_type}",
                        recommended_activity=f"{raw_q:.1f} {unit} {template['target_type']}",
                        daily_reduction_kg=round(daily_reduction, 4),
                        annual_reduction_kg=round(annual_reduction, 2),
                        reduction_pct=round(reduction_pct, 2),
                        feasibility=template["feasibility"],
                        estimated_capex_tier=template["capex_tier"],
                        estimated_annual_cost_saving_inr=round(annual_saving_inr, 2),
                        pareto_score=round(pareto_score, 3),
                        provenance_citation=citation,
                    )
                )
                seen_recommendation_ids.add(rec_id)

    # Sort descending by Pareto score
    recommendations.sort(key=lambda r: r.pareto_score, reverse=True)

    total_potential_reduction = sum(r.daily_reduction_kg for r in recommendations)
    total_potential_pct = (
        (total_potential_reduction / current_daily_co2e * 100.0)
        if current_daily_co2e > 0.0
        else 0.0
    )

    return RecommendationPlanResponse(
        calculation_id=calculation_id,
        current_daily_co2e=round(current_daily_co2e, 4),
        current_annual_co2e=round(current_daily_co2e * 365.0, 2),
        recommendations=recommendations,
        total_potential_reduction_kg=round(total_potential_reduction, 4),
        total_potential_reduction_pct=round(min(100.0, total_potential_pct), 2),
    )
