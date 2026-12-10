"""
FastAPI Routes: Activity Logging & Lifecycle Management
Includes single-item ingestion, batch telemetry, live formula previews,
filtering/inspection, deterministic updates, soft deletion, and immutable audit logs.
"""

import hashlib
import math
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from carbonq.core.metrology_engine import calculate_activity_emission
from carbonq.core.normalization import normalize_quantity
from carbonq.core.registry import registry
from carbonq.core.security import require_identity, resolve_user_id
from carbonq.db.models import Activity, ActivityAuditLog
from carbonq.db.repository import CarbonRepository
from carbonq.db.session import get_db
from carbonq.schemas.contracts import (
    TRIP_MODE_ACTIVITY,
    ActivityAuditLogResponse,
    ActivityPreviewRequest,
    ActivityPreviewResponse,
    ActivityRecordResponse,
    ActivityUpdateRequest,
    BatchActivityRequest,
    SingleActivityCreateRequest,
)

router = APIRouter(prefix="/activities", tags=["Activities"])

_IDEMPOTENCY_KEY_MAX_LEN = 64


def _derive_idempotency_key(
    base: Optional[str], scope: str, index: int, explicit: Optional[str] = None
) -> Optional[str]:
    """Return a deterministic per-item idempotency key.

    A batch-level key identifies the *batch*, not every row inside it. Forwarding
    it verbatim to each item makes them all collide on the database unique
    constraint ``(user_id, idempotency_key)``, so every item after the first is
    silently dropped. Scoping the key by position keeps a re-sent batch
    idempotent while each item retains a distinct identity.
    """
    if explicit:
        return explicit[:_IDEMPOTENCY_KEY_MAX_LEN]
    if not base:
        return None
    key = f"{base}:{scope}:{index}"
    if len(key) <= _IDEMPOTENCY_KEY_MAX_LEN:
        return key
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return f"{key[: _IDEMPOTENCY_KEY_MAX_LEN - 17]}:{digest[:16]}"


def _parse_date(value: Optional[str], field_name: str):
    """Parse an optional YYYY-MM-DD query parameter, failing as 422 not 500."""
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid {field_name} format. Expected YYYY-MM-DD.",
        ) from None


def _activity_to_dict(act: Activity) -> Dict[str, Any]:
    return {
        "id": str(act.id),
        "user_id": str(act.user_id),
        "activity_date": act.activity_date.isoformat()
        if hasattr(act.activity_date, "isoformat")
        else str(act.activity_date),
        "category": str(act.category),
        "activity_type": str(act.activity_type),
        "raw_quantity": float(act.raw_quantity),
        "raw_unit": str(act.raw_unit),
        "normalized_quantity": float(act.normalized_quantity),
        "normalized_unit": str(act.normalized_unit),
        "factor_id": str(act.factor_id),
        "quality_grade": str(act.quality_grade or "tier1_self_reported"),
        "location": act.location or "Bengaluru, IN",
        "source": act.source or "sensor_telemetry",
        "co2e_kg": float(act.co2e_kg or 0.0),
        "uncertainty_kg": float(act.uncertainty_kg or 0.0),
        "uncertainty_pct": float(act.uncertainty_pct or 0.0),
        "factor_version": act.factor_version,
        "factor_source": act.factor_source,
        "calculation_engine_version": act.calculation_engine_version or "1.3.0",
        "idempotency_key": act.idempotency_key,
        "is_deleted": bool(act.is_deleted),
        "created_at": act.created_at.isoformat()
        if hasattr(act.created_at, "isoformat")
        else str(act.created_at),
        "updated_at": act.updated_at.isoformat()
        if hasattr(act.updated_at, "isoformat")
        else str(act.updated_at),
    }


def _activity_to_response(act: Activity) -> ActivityRecordResponse:
    return ActivityRecordResponse(**_activity_to_dict(act))


def _audit_to_response(log: ActivityAuditLog) -> ActivityAuditLogResponse:
    return ActivityAuditLogResponse(
        id=str(log.id),
        activity_id=str(log.activity_id),
        user_id=str(log.user_id),
        action=str(log.action),
        old_values=log.old_values,
        new_values=log.new_values,
        factor_id=log.factor_id,
        engine_version=log.engine_version or "1.3.0",
        created_at=log.created_at.isoformat()
        if hasattr(log.created_at, "isoformat")
        else str(log.created_at),
    )


@router.post("", response_model=ActivityRecordResponse, status_code=status.HTTP_201_CREATED)
@router.post(
    "/",
    response_model=ActivityRecordResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def create_activity(
    payload: SingleActivityCreateRequest,
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """
    Ingests a single activity item, executes canonical deterministic GUM calculation,
    safely checks idempotency, records full factor provenance, and appends an audit event.
    """
    claimed = payload.user_id or (identity.get("sub") if identity else None)
    user_id = resolve_user_id(claimed, identity)
    repo = CarbonRepository(db)
    repo.get_or_create_user(user_id=user_id)

    try:
        act_date = datetime.strptime(payload.activity_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid activity_date format. Expected YYYY-MM-DD.",
        )

    # Idempotent write check
    if payload.idempotency_key:
        existing = (
            db.query(Activity)
            .filter_by(user_id=user_id, idempotency_key=payload.idempotency_key, is_deleted=False)
            .first()
        )
        if existing:
            return _activity_to_response(existing)

    # Certified factor lookup
    try:
        if payload.factor_id:
            factor = registry.get_factor(payload.factor_id)
        else:
            factor = registry.find_factor(payload.category, payload.activity_type)
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    # Deterministic GUM Metrology Calculation
    try:
        calc_res = calculate_activity_emission(
            {
                "category": payload.category,
                "activity_type": payload.activity_type,
                "raw_quantity": payload.quantity,
                "raw_unit": payload.unit,
                "factor_id": factor["id"],
                "quality_grade": payload.quality_grade,
            }
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    u_kg = round(math.sqrt(calc_res["variance"]), 4)
    u_pct = float(factor.get("uncertainty_pct", 5.0))

    norm_rec = {
        "category": payload.category,
        "activity_type": payload.activity_type,
        "raw_quantity": payload.quantity,
        "raw_unit": payload.unit,
        "normalized_quantity": calc_res["normalized_quantity"],
        "normalized_unit": calc_res["normalized_unit"],
        "factor_id": factor["id"],
        "quality_grade": payload.quality_grade,
        "location": payload.location or "Bengaluru, IN",
        "source": payload.source or "sensor_telemetry",
        "co2e_kg": calc_res["co2e_kg"],
        "uncertainty_kg": u_kg,
        "uncertainty_pct": u_pct,
        "factor_version": factor.get("version"),
        "factor_source": factor.get("source_authority"),
        "calculation_engine_version": "1.3.0",
        "idempotency_key": payload.idempotency_key,
    }

    saved = repo.record_activities(user_id, act_date, [norm_rec])
    return _activity_to_response(saved[0])


@router.post("/preview", response_model=ActivityPreviewResponse)
def preview_activity(
    payload: ActivityPreviewRequest,
    identity: dict = Depends(require_identity),
):
    """
    Returns live deterministic calculation trace and uncertainty bounds for UI inputs
    without persisting to the database. Eliminates mock math on the client.
    """
    try:
        if payload.factor_id:
            factor = registry.get_factor(payload.factor_id)
        else:
            factor = registry.find_factor(payload.category, payload.activity_type)
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    try:
        calc_res = calculate_activity_emission(
            {
                "category": payload.category,
                "activity_type": payload.activity_type,
                "raw_quantity": payload.quantity,
                "raw_unit": payload.unit,
                "factor_id": factor["id"],
                "quality_grade": "tier1_self_reported",
            }
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    u_kg = round(math.sqrt(calc_res["variance"]), 4)
    u_pct = float(factor.get("uncertainty_pct", 5.0))
    ef_val = float(factor["co2e_factor"])
    auth = str(factor.get("source_authority", "Standard"))
    ver = str(factor.get("version", "2023"))
    reg = str(factor.get("region", "IN-NAT"))

    trace = (
        f"{payload.quantity} {payload.unit} → {calc_res['normalized_quantity']} {calc_res['normalized_unit']} "
        f"× {ef_val:.5f} kg CO2e/{calc_res['normalized_unit']} ({auth} v{ver}) = {calc_res['co2e_kg']:.4f} kg CO2e "
        f"(±{u_pct}% GUM uncertainty)"
    )

    return ActivityPreviewResponse(
        category=payload.category,
        activity_type=payload.activity_type,
        raw_quantity=payload.quantity,
        raw_unit=payload.unit,
        normalized_quantity=calc_res["normalized_quantity"],
        normalized_unit=calc_res["normalized_unit"],
        factor_id=factor["id"],
        factor_value=ef_val,
        authority=auth,
        region=reg,
        version=ver,
        uncertainty_pct=u_pct,
        co2e_kg=calc_res["co2e_kg"],
        uncertainty_kg=u_kg,
        trace_equation=trace,
        calculation_engine_version="1.3.0",
    )


@router.get("", response_model=Dict[str, Any])
@router.get("/", response_model=Dict[str, Any], include_in_schema=False)
def list_activities(
    start_date: Optional[str] = Query(None, description="Start date YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="End date YYYY-MM-DD"),
    category: Optional[str] = Query(None, description="Activity category"),
    include_deleted: bool = Query(False, description="Include soft-deleted activities"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """Lists and filters activities for the authenticated user."""
    claimed = user_id or (identity.get("sub") if identity else None)
    resolved_id = resolve_user_id(claimed, identity)
    repo = CarbonRepository(db)

    s_dt = _parse_date(start_date, "start_date")
    e_dt = _parse_date(end_date, "end_date")

    records, total = repo.list_activities(
        resolved_id,
        start_date=s_dt,
        end_date=e_dt,
        category=category,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )
    return {
        "items": [_activity_to_dict(r) for r in records],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/{activity_id}", response_model=ActivityRecordResponse)
def get_activity(
    activity_id: str,
    user_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """Retrieves a specific activity record belonging to the user."""
    claimed = user_id or (identity.get("sub") if identity else None)
    resolved_id = resolve_user_id(claimed, identity)
    repo = CarbonRepository(db)
    act = repo.get_activity(activity_id, resolved_id)
    if not act:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    return _activity_to_response(act)


@router.put("/{activity_id}", response_model=ActivityRecordResponse)
def update_activity(
    activity_id: str,
    payload: ActivityUpdateRequest,
    user_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """
    Deterministically recalculates emissions upon field edits, persists changes,
    and appends a granular delta to the immutable audit log.
    """
    claimed = user_id or (identity.get("sub") if identity else None)
    resolved_id = resolve_user_id(claimed, identity)
    repo = CarbonRepository(db)
    act = repo.get_activity(activity_id, resolved_id)
    if not act or act.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found or deleted"
        )

    target_category = payload.category or act.category
    target_type = payload.activity_type or act.activity_type
    target_qty = payload.quantity if payload.quantity is not None else act.raw_quantity
    target_unit = payload.unit or act.raw_unit
    target_fid = payload.factor_id or act.factor_id
    target_grade = payload.quality_grade or act.quality_grade

    try:
        if target_fid:
            factor = registry.get_factor(str(target_fid))
        else:
            factor = registry.find_factor(str(target_category), str(target_type))
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    try:
        calc_res = calculate_activity_emission(
            {
                "category": target_category,
                "activity_type": target_type,
                "raw_quantity": target_qty,
                "raw_unit": target_unit,
                "factor_id": factor["id"],
                "quality_grade": target_grade,
            }
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

    u_kg = round(math.sqrt(calc_res["variance"]), 4)
    u_pct = float(factor.get("uncertainty_pct", 5.0))

    updates = {
        "category": target_category,
        "activity_type": target_type,
        "raw_quantity": target_qty,
        "raw_unit": target_unit,
        "normalized_quantity": calc_res["normalized_quantity"],
        "normalized_unit": calc_res["normalized_unit"],
        "factor_id": factor["id"],
        "quality_grade": target_grade,
        "co2e_kg": calc_res["co2e_kg"],
        "uncertainty_kg": u_kg,
        "uncertainty_pct": u_pct,
        "factor_version": factor.get("version"),
        "factor_source": factor.get("source_authority"),
        "calculation_engine_version": "1.3.0",
    }
    if payload.location is not None:
        updates["location"] = payload.location
    if payload.source is not None:
        updates["source"] = payload.source

    updated = repo.update_activity(activity_id, resolved_id, updates)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Failed to update activity"
        )
    return _activity_to_response(updated)


@router.delete("/{activity_id}")
def delete_activity(
    activity_id: str,
    user_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """Soft-deletes (archives) an activity record and appends a DELETED audit event."""
    claimed = user_id or (identity.get("sub") if identity else None)
    resolved_id = resolve_user_id(claimed, identity)
    repo = CarbonRepository(db)
    success = repo.delete_activity(activity_id, resolved_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found or already deleted"
        )
    return {
        "status": "success",
        "message": f"Activity {activity_id} successfully archived",
        "id": activity_id,
    }


@router.get("/{activity_id}/audit", response_model=List[ActivityAuditLogResponse])
def get_activity_audit(
    activity_id: str,
    user_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """Retrieves full chronological audit trail for a specific activity record."""
    claimed = user_id or (identity.get("sub") if identity else None)
    resolved_id = resolve_user_id(claimed, identity)
    repo = CarbonRepository(db)
    act = repo.get_activity(activity_id, resolved_id)
    if not act:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    logs = repo.get_activity_audit_logs(activity_id, resolved_id)
    return [_audit_to_response(log_entry) for log_entry in logs]


@router.post("/batch", status_code=status.HTTP_201_CREATED)
def batch_log_activities(
    payload: BatchActivityRequest,
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """
    Ingests activity streams, applies dimensional normalization, maps to verified
    emission factors, computes deterministic individual emissions, and persists
    with audit log to the relational store.
    """
    user_id = resolve_user_id(payload.user_id, identity)
    repo = CarbonRepository(db)
    user = repo.get_or_create_user(user_id=user_id)

    try:
        act_date = datetime.strptime(payload.activity_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid activity_date format. Expected YYYY-MM-DD.",
        )

    normalized_records = []
    vectors_accepted = []

    for vec_idx, vec in enumerate(payload.trip_vectors or []):
        category, activity_type = TRIP_MODE_ACTIVITY[vec.mode]
        factor = registry.find_factor(category, activity_type)
        target_unit = factor["primary_unit"]
        try:
            norm_qty, canon_unit, mult = normalize_quantity(vec.km, "km", target_unit)
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

        calc_res = calculate_activity_emission(
            {
                "category": category,
                "activity_type": activity_type,
                "raw_quantity": vec.km,
                "raw_unit": "km",
                "factor_id": factor["id"],
                "quality_grade": "tier3_sensor_telemetry",
            }
        )
        u_kg = round(math.sqrt(calc_res["variance"]), 4)

        normalized_records.append(
            {
                "category": category,
                "activity_type": activity_type,
                "raw_quantity": vec.km,
                "raw_unit": "km",
                "normalized_quantity": norm_qty,
                "normalized_unit": canon_unit,
                "factor_id": factor["id"],
                "quality_grade": "tier3_sensor_telemetry",
                "location": "Bengaluru, IN",
                "source": "sensor_telemetry",
                "co2e_kg": calc_res["co2e_kg"],
                "uncertainty_kg": u_kg,
                "uncertainty_pct": float(factor.get("uncertainty_pct", 5.0)),
                "factor_version": factor.get("version"),
                "factor_source": factor.get("source_authority"),
                "calculation_engine_version": "1.3.0",
                "idempotency_key": _derive_idempotency_key(
                    payload.idempotency_key, "trip", vec_idx
                ),
            }
        )
        vectors_accepted.append(
            {
                "mode": vec.mode,
                "km": vec.km,
                "avg_velocity_kmh": vec.avg_velocity_kmh,
                "idle_minutes": vec.idle_minutes,
                "normalized_quantity": norm_qty,
                "normalized_unit": canon_unit,
                "factor_id": factor["id"],
                "missingness_mask": vec.missingness_mask,
            }
        )

    if not normalized_records and not payload.activities:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Empty batch rejected: provide activities or trip_vectors.",
        )

    for item_idx, item in enumerate(payload.activities):
        try:
            if item.factor_id:
                factor = registry.get_factor(item.factor_id)
            else:
                factor = registry.find_factor(item.category, item.activity_type)
        except KeyError as e:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

        try:
            calc_res = calculate_activity_emission(
                {
                    "category": item.category,
                    "activity_type": item.activity_type,
                    "raw_quantity": item.quantity,
                    "raw_unit": item.unit,
                    "factor_id": factor["id"],
                    "quality_grade": item.quality_grade,
                }
            )
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

        u_kg = round(math.sqrt(calc_res["variance"]), 4)

        normalized_records.append(
            {
                "category": item.category,
                "activity_type": item.activity_type,
                "raw_quantity": item.quantity,
                "raw_unit": item.unit,
                "normalized_quantity": calc_res["normalized_quantity"],
                "normalized_unit": calc_res["normalized_unit"],
                "factor_id": factor["id"],
                "quality_grade": item.quality_grade,
                "location": item.location or "Bengaluru, IN",
                "source": item.source or "sensor_telemetry",
                "co2e_kg": calc_res["co2e_kg"],
                "uncertainty_kg": u_kg,
                "uncertainty_pct": float(factor.get("uncertainty_pct", 5.0)),
                "factor_version": factor.get("version"),
                "factor_source": factor.get("source_authority"),
                "calculation_engine_version": "1.3.0",
                "idempotency_key": _derive_idempotency_key(
                    payload.idempotency_key, "item", item_idx, item.idempotency_key
                ),
            }
        )

    saved = repo.record_activities(str(user.id), act_date, normalized_records)

    return {
        "status": "success",
        "message": f"Successfully ingested and normalized {len(saved)} activities",
        "user_id": user.id,
        "activity_date": payload.activity_date,
        "trip_vectors_accepted": vectors_accepted,
        "items": [
            {
                "id": s.id,
                "category": s.category,
                "activity_type": s.activity_type,
                "raw": f"{s.raw_quantity} {s.raw_unit}",
                "normalized": f"{s.normalized_quantity} {s.normalized_unit}",
                "factor_id": s.factor_id,
                "co2e_kg": s.co2e_kg,
                "quality_grade": s.quality_grade,
            }
            for s in saved
        ],
        "normalized": [
            {
                "type": s.activity_type,
                "normalized_quantity": round(s.normalized_quantity, 4),
                "normalized_unit": s.normalized_unit,
                "factor_id": s.factor_id,
                "co2e_kg": s.co2e_kg,
            }
            for s in saved
        ],
    }
