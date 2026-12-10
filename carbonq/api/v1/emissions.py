"""
FastAPI Route: Hybrid Emission Estimation & Conformal Uncertainty
POST /api/v1/emissions/calculate

Thin adapter — the pipeline lives in carbonq.core.calculation_engine.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from carbonq.api.rate_limit import limiter
from carbonq.core import calculation_engine as _engine
from carbonq.core.calculation_engine import run_calculation
from carbonq.core.security import require_identity, resolve_user_id
from carbonq.db.models import Activity
from carbonq.db.repository import CarbonRepository
from carbonq.db.session import get_db
from carbonq.schemas.contracts import (
    CalculateEmissionsRequest,
    ImmutableCarbonComputationContract,
)

# Back-compat re-exports: the canonical loader lives in the engine.
CHECKPOINT_DIR = _engine._checkpoint_dir()
get_models = _engine.get_models

router = APIRouter(prefix="/emissions", tags=["Emissions"])


@router.post(
    "/calculate", response_model=ImmutableCarbonComputationContract, status_code=status.HTTP_200_OK
)
@limiter.limit("30/minute")
def calculate_daily_emissions(
    payload: CalculateEmissionsRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    identity: Annotated[dict, Depends(require_identity)],
):
    """
    Unified Hybrid Carbon Estimation Pipeline (canonical engine):
    baseline -> ML residual -> CQR interval -> SHAP -> contract -> persist.
    Identity is server-derived (token wins; anonymous is development-only).
    """
    user_id = resolve_user_id(payload.user_id, identity)
    repo = CarbonRepository(db)
    user = repo.get_or_create_user(user_id=user_id)

    if payload.activities:
        act_list = [
            {
                "category": a.category,
                "activity_type": a.activity_type,
                "raw_quantity": a.quantity,
                "raw_unit": a.unit,
                "factor_id": a.factor_id,
                "quality_grade": a.quality_grade,
            }
            for a in payload.activities
        ]
    else:
        try:
            act_date = datetime.strptime(payload.calculation_date, "%Y-%m-%d").date()
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid calculation_date format (YYYY-MM-DD)",
            ) from exc
        db_acts = (
            db.query(Activity)
            .filter_by(user_id=str(user.id), activity_date=act_date, is_deleted=False)
            .all()
        )
        act_list = [
            {
                "category": str(a.category),
                "activity_type": str(a.activity_type),
                "raw_quantity": float(a.raw_quantity),
                "raw_unit": str(a.raw_unit),
                "factor_id": str(a.factor_id) if a.factor_id else None,
                "quality_grade": str(a.quality_grade),
            }
            for a in db_acts
        ]
        if not act_list:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"No activity records found for user '{payload.user_id}' on {payload.calculation_date}. At least one activity is required.",
            )

    from carbonq.core.config import get_settings

    region = payload.region or getattr(user, "home_region", None) or "IN-NAT"
    ctx = payload.context.model_dump() if payload.context else {}
    if payload.live_weather or get_settings().LIVE_WEATHER_CONTEXT_ENABLED:
        from carbonq.data_engine.live_sources import fetch_live_temperature_for_region

        live_temp = fetch_live_temperature_for_region(region)
        if live_temp is not None:
            ctx["ambient_temp_c"] = live_temp

    try:
        result = run_calculation(
            user_id=str(user.id),
            calculation_date=payload.calculation_date,
            activities=act_list,
            context=ctx or None,
            region=region,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return result["contract"]
