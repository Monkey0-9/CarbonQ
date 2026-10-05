"""
FastAPI Route: Deterministic Counterfactual What-If Sandbox
POST /api/v1/scenarios/what-if
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from carbonq.db.session import get_db
from carbonq.db.repository import CarbonRepository
from carbonq.core.registry import registry
from carbonq.core.normalization import normalize_quantity
from carbonq.schemas.contracts import WhatIfRequest, WhatIfResponse

router = APIRouter(prefix="/scenarios", tags=["Scenarios"])


@router.post("/what-if", response_model=WhatIfResponse, status_code=status.HTTP_200_OK)
def evaluate_what_if_scenario(payload: WhatIfRequest, db: Session = Depends(get_db)):
    """
    Evaluates deterministic counterfactual scenario without model guessing.
    Delta E = Sum_i (A_scenario * EF_scenario - A_current * EF_current)
    """
    repo = CarbonRepository(db)
    current_emissions = payload.baseline_co2e or 0.0

    if payload.calculation_id:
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
        orig_factor = registry.find_factor(mod.original_category, mod.original_type)
        orig_cat = mod.original_category or orig_factor.get("category", "transport")
        # Target Factor
        target_factor = registry.find_factor(orig_cat, mod.target_type)

        unit = mod.unit or orig_factor["primary_unit"]
        # Normalize quantity
        norm_orig_q, _, _ = normalize_quantity(mod.quantity, unit, orig_factor["primary_unit"])
        norm_target_q, _, _ = normalize_quantity(mod.quantity, unit, target_factor["primary_unit"])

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
    pct_reduction = (absolute_reduction / current_emissions * 100.0) if current_emissions > 0.0 else 0.0

    return WhatIfResponse(
        calculation_id=payload.calculation_id,
        current_emissions_kg=round(current_emissions, 4),
        scenario_emissions_kg=round(scenario_emissions, 4),
        absolute_reduction_kg=round(absolute_reduction, 4),
        percentage_reduction=round(pct_reduction, 2),
        factor_provenance_citations=citations
    )
