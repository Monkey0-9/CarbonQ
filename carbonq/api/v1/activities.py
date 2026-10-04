"""
FastAPI Route: Batch Activity Ingestion
POST /api/v1/activities/batch
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Dict, Any, List

from carbonq.db.session import get_db
from carbonq.db.repository import CarbonRepository
from carbonq.core.registry import registry
from carbonq.core.normalization import normalize_quantity
from carbonq.core.security import require_identity, resolve_user_id
from carbonq.schemas.contracts import BatchActivityRequest

router = APIRouter(prefix="/activities", tags=["Activities"])


@router.post("/batch", status_code=status.HTTP_201_CREATED)
def batch_log_activities(
    payload: BatchActivityRequest,
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """
    Ingests activity streams, applies dimensional normalization, maps to verified
    emission factors, and persists to the relational store.
    Identity is server-derived: the token wins; anonymous writes are
    development-only (production returns 401 without a token).
    """
    user_id = resolve_user_id(payload.user_id, identity)
    repo = CarbonRepository(db)
    user = repo.get_or_create_user(user_id=user_id)

    try:
        act_date = datetime.strptime(payload.activity_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid activity_date format. Expected YYYY-MM-DD."
        )

    normalized_records = []
    for item in payload.activities:
        # Lookup factor
        if item.factor_id:
            factor = registry.get_factor(item.factor_id)
        else:
            factor = registry.find_factor(item.category, item.activity_type)

        target_unit = factor["primary_unit"]
        try:
            norm_qty, canon_unit, mult = normalize_quantity(item.quantity, item.unit, target_unit)
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

        normalized_records.append({
            "category": item.category,
            "activity_type": item.activity_type,
            "raw_quantity": item.quantity,
            "raw_unit": item.unit,
            "normalized_quantity": norm_qty,
            "normalized_unit": canon_unit,
            "factor_id": factor["id"],
            "quality_grade": item.quality_grade
        })

    saved = repo.record_activities(str(user.id), act_date, normalized_records)

    return {
        "status": "success",
        "message": f"Successfully ingested and normalized {len(saved)} activities",
        "user_id": user.id,
        "activity_date": payload.activity_date,
        "items": [
            {
                "id": s.id,
                "category": s.category,
                "activity_type": s.activity_type,
                "raw": f"{s.raw_quantity} {s.raw_unit}",
                "normalized": f"{s.normalized_quantity} {s.normalized_unit}",
                "factor_id": s.factor_id,
                "quality_grade": s.quality_grade
            }
            for s in saved
        ],
        "normalized": [
            {
                "type": s.activity_type,
                "normalized_quantity": round(s.normalized_quantity, 4),
                "normalized_unit": s.normalized_unit,
                "factor_id": s.factor_id
            }
            for s in saved
        ]
    }
