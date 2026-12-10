"""
FastAPI Route: Deterministic Counterfactual What-If Sandbox
POST /api/v1/scenarios/what-if
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from carbonq.core.normalization import normalize_quantity
from carbonq.core.recommendations import generate_recommendations_from_activities
from carbonq.core.registry import registry
from carbonq.core.security import require_identity
from carbonq.db.repository import CarbonRepository
from carbonq.db.session import get_db
from carbonq.schemas.contracts import (
    CompoundScenarioRequest,
    CompoundScenarioResponse,
    RecommendationPlanResponse,
    RecommendationRequest,
    WhatIfRequest,
    WhatIfResponse,
)

router = APIRouter(prefix="/scenarios", tags=["Scenarios"])


def _check_calculation_ownership(repo: CarbonRepository, calc_id: str, identity: dict) -> None:
    contract = repo.get_computation_contract(calc_id)
    if contract:
        caller_id = str(identity.get("sub", ""))
        caller_role = str(identity.get("role", "USER"))
        if caller_role not in ("ADMIN", "AUDITOR") and caller_id != str(contract.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: calculation contract belongs to another user",
            )


def _resolve_factor(category: Optional[str], activity_type: str) -> dict:
    """Resolve a certified factor or fail closed with a 422 (never a raw 500)."""
    try:
        return registry.find_factor(category, activity_type)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"No certified emission factor registered for activity type "
                f"'{activity_type}' in category '{category}'."
            ),
        ) from exc


@router.post("/what-if", response_model=WhatIfResponse, status_code=status.HTTP_200_OK)
def evaluate_what_if_scenario(
    payload: WhatIfRequest,
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """
    Evaluates deterministic counterfactual scenario without model guessing.
    Delta E = Sum_i (A_scenario * EF_scenario - A_current * EF_current)
    """
    repo = CarbonRepository(db)
    current_emissions = payload.baseline_co2e or 0.0

    if payload.calculation_id:
        _check_calculation_ownership(repo, payload.calculation_id, identity)
        contract = repo.get_computation_contract(payload.calculation_id)
        if contract:
            current_emissions = contract.metrics.final_hybrid_co2e

    if current_emissions <= 0.0 and payload.baseline_co2e is not None:
        current_emissions = float(payload.baseline_co2e)

    # Fail closed: never invent a synthetic baseline anchor. An unresolvable
    # baseline is an explicit 422, not a fabricated comparison number.
    if current_emissions <= 0.0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot resolve baseline: provide a valid calculation_id or baseline_co2e > 0.",
        )

    citations = []
    delta_sum = 0.0

    for mod in payload.modifications:
        # Original Factor
        orig_factor = _resolve_factor(mod.original_category, mod.original_type)
        orig_cat = mod.original_category or orig_factor.get("category", "transport")
        # Target Factor
        target_factor = _resolve_factor(orig_cat, mod.target_type)

        unit = mod.unit or orig_factor["primary_unit"]
        # Normalize quantity — incompatible units are client error, not a 500.
        try:
            norm_orig_q, _, _ = normalize_quantity(mod.quantity, unit, orig_factor["primary_unit"])
            norm_target_q, _, _ = normalize_quantity(
                mod.quantity, unit, target_factor["primary_unit"]
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
            ) from exc

        orig_co2e = norm_orig_q * float(orig_factor["co2e_factor"])
        target_co2e = norm_target_q * float(target_factor["co2e_factor"])

        delta = target_co2e - orig_co2e
        delta_sum += delta

        citations.append(
            f"{orig_factor['source_authority']} ({orig_factor['subcategory']}): {orig_factor['co2e_factor']} kg/{orig_factor['primary_unit']} -> "
            f"{target_factor['source_authority']} ({target_factor['subcategory']}): {target_factor['co2e_factor']} kg/{target_factor['primary_unit']}"
        )

    scenario_emissions = max(0.0, current_emissions + delta_sum)
    absolute_reduction = max(0.0, current_emissions - scenario_emissions)
    pct_reduction = (
        (absolute_reduction / current_emissions * 100.0) if current_emissions > 0.0 else 0.0
    )

    return WhatIfResponse(
        calculation_id=payload.calculation_id,
        current_emissions_kg=round(current_emissions, 4),
        scenario_emissions_kg=round(scenario_emissions, 4),
        absolute_reduction_kg=round(absolute_reduction, 4),
        percentage_reduction=round(pct_reduction, 2),
        factor_provenance_citations=citations,
    )


@router.post(
    "/compound-interventions",
    response_model=CompoundScenarioResponse,
    status_code=status.HTTP_200_OK,
)
def evaluate_compound_interventions(
    payload: CompoundScenarioRequest,
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """
    Evaluates compound multi-sector decarbonization interventions (Transport + Energy + Food + Waste).
    """
    repo = CarbonRepository(db)
    current_emissions = payload.baseline_co2e or 0.0

    if payload.calculation_id:
        _check_calculation_ownership(repo, payload.calculation_id, identity)
        contract = repo.get_computation_contract(payload.calculation_id)
        if contract:
            current_emissions = contract.metrics.final_hybrid_co2e

    if current_emissions <= 0.0 and payload.baseline_co2e is not None:
        current_emissions = float(payload.baseline_co2e)

    if current_emissions <= 0.0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot resolve baseline: provide a valid calculation_id or baseline_co2e > 0.",
        )

    citations = []
    delta_total = 0.0
    breakdown = []

    for item in payload.interventions:
        orig_factor = _resolve_factor(item.category, item.original_type)
        target_factor = _resolve_factor(item.category, item.target_type)

        unit = item.unit or orig_factor["primary_unit"]
        try:
            norm_orig_q, _, _ = normalize_quantity(item.quantity, unit, orig_factor["primary_unit"])
            norm_target_q, _, _ = normalize_quantity(
                item.quantity, unit, target_factor["primary_unit"]
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
            ) from exc

        orig_co2e = norm_orig_q * float(orig_factor["co2e_factor"])
        target_co2e = norm_target_q * float(target_factor["co2e_factor"])

        delta = target_co2e - orig_co2e
        delta_total += delta
        abatement = max(0.0, -delta)

        breakdown.append(
            {
                "intervention": item.intervention_name,
                "category": item.category,
                "original": f"{item.quantity} {unit} {item.original_type} ({orig_co2e:.3f} kg CO2e)",
                "target": f"{item.quantity} {unit} {item.target_type} ({target_co2e:.3f} kg CO2e)",
                "daily_reduction_kg": round(abatement, 4),
                "annual_reduction_kg": round(abatement * 365.0, 2),
            }
        )

        citations.append(
            f"{orig_factor['source_authority']}: {orig_factor['co2e_factor']} -> {target_factor['source_authority']}: {target_factor['co2e_factor']}"
        )

    scenario_emissions = max(0.0, current_emissions + delta_total)
    total_reduction = max(0.0, current_emissions - scenario_emissions)
    pct_reduction = (
        (total_reduction / current_emissions * 100.0) if current_emissions > 0.0 else 0.0
    )

    return CompoundScenarioResponse(
        calculation_id=payload.calculation_id,
        initial_emissions_kg=round(current_emissions, 4),
        compound_emissions_kg=round(scenario_emissions, 4),
        total_reduction_kg=round(total_reduction, 4),
        total_reduction_pct=round(pct_reduction, 2),
        annualized_reduction_kg=round(total_reduction * 365.0, 2),
        interventions_breakdown=breakdown,
        provenance_citations=citations,
    )


@router.post(
    "/recommendations", response_model=RecommendationPlanResponse, status_code=status.HTTP_200_OK
)
def get_actionable_recommendations(
    payload: RecommendationRequest,
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """
    Generates Pareto-ranked decarbonization recommendations based on user activities.
    """
    repo = CarbonRepository(db)
    activities = []
    current_emissions = payload.baseline_co2e or 0.0

    if payload.calculation_id:
        _check_calculation_ownership(repo, payload.calculation_id, identity)
        contract = repo.get_computation_contract(payload.calculation_id)
        if contract:
            current_emissions = contract.metrics.final_hybrid_co2e
        raw_acts = repo.get_calculation_inputs(payload.calculation_id)
        if raw_acts:
            activities = raw_acts

    if payload.activities:
        activities = [
            {
                "category": a.category,
                "activity_type": a.activity_type,
                "raw_quantity": a.quantity,
                "raw_unit": a.unit,
                "quality_grade": a.quality_grade,
                "factor_id": a.factor_id,
            }
            for a in payload.activities
        ]
        if current_emissions <= 0.0:
            from carbonq.core.metrology_engine import calculate_baseline

            try:
                base_calc = calculate_baseline(activities)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
                ) from exc
            current_emissions = base_calc["baseline_co2e"]

    if not activities or current_emissions <= 0.0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot generate recommendations without activities or a valid calculation_id with logged inputs.",
        )

    return generate_recommendations_from_activities(
        activities=activities,
        current_daily_co2e=current_emissions,
        calculation_id=payload.calculation_id,
    )
