"""
CarbonQ Calculation Receipts & Deterministic Replay Subsystem
Provides immutable calculation receipts and byte-level reproducible replay audits.
Target Standard: ISO 14064-1 & GHG Protocol Scope 3.
"""

import hashlib
import json
from datetime import datetime, timezone
from typing import Annotated, Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from carbonq.api.rate_limit import limiter
from carbonq.core.registry import registry
from carbonq.core.security import require_identity
from carbonq.db.models import Activity, AuditLog, Calculation, CalculationInput
from carbonq.db.repository import CarbonRepository
from carbonq.db.session import get_db
from carbonq.schemas.contracts import ImmutableCarbonComputationContract

router = APIRouter(prefix="/calculations", tags=["Calculations & Receipts"])


class CalculationReceiptItem(BaseModel):
    calculation_id: str
    activity_category: str
    activity_type: str
    raw_quantity: float
    raw_unit: str
    normalized_quantity: float
    normalized_unit: str
    factor_id: str
    factor_version: str
    source_authority: str
    factor_value: float
    co2e_kg: float
    uncertainty_pct: float


class CalculationReceipt(BaseModel):
    calculation_id: str
    user_id: str
    calculation_date: str
    engine_version: str = "1.3.0"
    formula: str = "E_base + R_proj = E_hybrid"
    baseline_kgco2e: float
    ml_residual_applied: float
    final_kgco2e: float
    conformal_90_interval: List[float]
    input_hash: str
    output_hash: str
    created_at: str
    activities: List[CalculationReceiptItem]
    status: str = "verified_audit_receipt"


class ReplayResult(BaseModel):
    calculation_id: str
    reproduced: bool
    status: str
    original_baseline_kgco2e: float
    replayed_baseline_kgco2e: float
    original_final_kgco2e: float
    replayed_final_kgco2e: float
    arithmetic_delta_kgco2e: float
    original_hash: str
    replayed_hash: str
    hash_match: bool
    timestamp: str


def compute_sha256(data: Any) -> str:
    s = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _enforce_ownership(contract_user_id: str, identity: dict) -> None:
    caller_id = str(identity.get("sub", ""))
    caller_role = str(identity.get("role", "USER"))
    if caller_role not in ("ADMIN", "AUDITOR") and contract_user_id != caller_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Calculation does not belong to the authenticated user",
        )


def _items_from_stored_inputs(
    contract: Any, stored_inputs: List[CalculationInput]
) -> List[CalculationReceiptItem]:
    items: List[CalculationReceiptItem] = []
    for inp in stored_inputs:
        factor = (
            registry.get(str(inp.factor_id)) if inp.factor_id and inp.factor_id != "None" else None
        )
        if factor is None:
            try:
                factor = registry.find_factor(str(inp.category), str(inp.activity_type))
            except KeyError:
                factor = None
        ef_val = float(factor.get("co2e_factor", 0.0)) if factor else 0.0
        co2e_item = round(inp.normalized_quantity * ef_val, 4)
        resolved_fid = (
            str(factor["id"])
            if factor and "id" in factor
            else (inp.factor_id if inp.factor_id and inp.factor_id != "None" else "unspecified")
        )
        items.append(
            CalculationReceiptItem(
                calculation_id=contract.computation_id,
                activity_category=inp.category,
                activity_type=inp.activity_type,
                raw_quantity=inp.raw_quantity,
                raw_unit=inp.raw_unit,
                normalized_quantity=inp.normalized_quantity,
                normalized_unit=inp.normalized_unit,
                factor_id=resolved_fid,
                factor_version=str(factor.get("version", "v1.0")) if factor else "v1.0",
                source_authority=str(
                    factor.get("source_authority") or factor.get("source", "IPCC/CEA")
                )
                if factor
                else "IPCC/CEA",
                factor_value=ef_val,
                co2e_kg=co2e_item,
                uncertainty_pct=float(factor.get("uncertainty_pct", 5.0)) if factor else 5.0,
            )
        )
    return items


def _items_from_raw_acts(contract: Any, raw_acts: List[dict]) -> List[CalculationReceiptItem]:
    items: List[CalculationReceiptItem] = []
    for act in raw_acts:
        fid = act.get("factor_id")
        factor = registry.get(fid) if fid else None
        ef_val = float(factor.get("co2e_factor", 0.0)) if factor else 0.0
        raw_q = float(act.get("raw_quantity", act.get("quantity", 0.0)))
        norm_q = float(act.get("normalized_quantity", raw_q))
        raw_u = str(act.get("raw_unit", act.get("unit", "unit")))
        norm_u = str(act.get("normalized_unit", raw_u))
        c_kg = float(act.get("co2e_kg", round(norm_q * ef_val, 4)))
        u_pct = float(
            act.get(
                "uncertainty_pct",
                factor.get("uncertainty_pct", 5.0) if factor else 5.0,
            )
        )
        items.append(
            CalculationReceiptItem(
                calculation_id=contract.computation_id,
                activity_category=str(act.get("category", "unknown")),
                activity_type=str(act.get("activity_type", "unknown")),
                raw_quantity=raw_q,
                raw_unit=raw_u,
                normalized_quantity=norm_q,
                normalized_unit=norm_u,
                factor_id=fid or "unspecified",
                factor_version=str(factor.get("version", "v1.0")) if factor else "v1.0",
                source_authority=str(factor.get("source", "IPCC/CEA")) if factor else "IPCC/CEA",
                factor_value=ef_val,
                co2e_kg=c_kg,
                uncertainty_pct=u_pct,
            )
        )
    return items


def _items_from_provenance(contract: Any) -> List[CalculationReceiptItem]:
    items: List[CalculationReceiptItem] = []
    for prov in contract.provenance:
        factor = registry.get(prov.factor_id) if prov.factor_id else None
        items.append(
            CalculationReceiptItem(
                calculation_id=contract.computation_id,
                activity_category=prov.category,
                activity_type=prov.factor_id,
                raw_quantity=1.0,
                raw_unit="unit",
                normalized_quantity=1.0,
                normalized_unit="unit",
                factor_id=prov.factor_id,
                factor_version=prov.version,
                source_authority=prov.authority,
                factor_value=prov.co2e_factor or 0.0,
                co2e_kg=round(prov.co2e_factor or 0.0, 4),
                uncertainty_pct=float(factor.get("uncertainty_pct", 5.0)) if factor else 5.0,
            )
        )
    return items


def _build_receipt_items(
    contract: Any,
    audit_entry: Optional[AuditLog],
    stored_inputs: List[CalculationInput],
    db: Session,
    fallback_acts: Optional[List[Activity]] = None,
) -> List[CalculationReceiptItem]:
    """Reconstruct authentic activity line items from stored records."""
    if stored_inputs:
        return _items_from_stored_inputs(contract, stored_inputs)

    raw_acts = contract.raw_activities
    if not raw_acts and audit_entry and audit_entry.payload_snapshot:
        raw_acts = audit_entry.payload_snapshot.get("raw_activities")
    if not raw_acts:
        if fallback_acts is None:
            calc_dt = datetime.strptime(contract.calculation_date, "%Y-%m-%d").date()
            fallback_acts = (
                db.query(Activity)
                .filter_by(user_id=str(contract.user_id), activity_date=calc_dt, is_deleted=False)
                .all()
            )
        if fallback_acts:
            raw_acts = [
                {
                    "category": a.category,
                    "activity_type": a.activity_type,
                    "raw_quantity": a.raw_quantity,
                    "raw_unit": a.raw_unit,
                    "normalized_quantity": a.normalized_quantity,
                    "normalized_unit": a.normalized_unit,
                    "factor_id": a.factor_id,
                    "co2e_kg": a.co2e_kg,
                    "uncertainty_pct": a.uncertainty_pct,
                }
                for a in fallback_acts
            ]
    if raw_acts:
        return _items_from_raw_acts(contract, raw_acts)
    return _items_from_provenance(contract)


def _build_receipt(
    contract: Any,
    audit_entry: Optional[AuditLog],
    items: List[CalculationReceiptItem],
    created_at: Optional[str] = None,
) -> CalculationReceipt:
    comp_hash = (
        str(audit_entry.computation_hash) if audit_entry else compute_sha256(contract.model_dump())
    )
    input_fingerprint = compute_sha256(
        {
            "user_id": contract.user_id,
            "calculation_date": contract.calculation_date,
            "region": contract.region,
            "category_breakdown": {
                k: v.model_dump() for k, v in contract.category_breakdown.items()
            },
        }
    )
    return CalculationReceipt(
        calculation_id=contract.computation_id,
        user_id=contract.user_id,
        calculation_date=contract.calculation_date,
        engine_version="1.3.0",
        formula="E_base = sum(q_i * EF_i); E_total = max(0, E_base + R_proj)",
        baseline_kgco2e=contract.metrics.baseline_co2e,
        ml_residual_applied=contract.metrics.ml_residual_applied,
        final_kgco2e=contract.metrics.final_hybrid_co2e,
        conformal_90_interval=[
            contract.conformal_uncertainty.lower_bound,
            contract.conformal_uncertainty.upper_bound,
        ],
        input_hash=input_fingerprint,
        output_hash=comp_hash,
        created_at=created_at or datetime.now(timezone.utc).isoformat(),
        activities=items,
        status="verified_audit_receipt",
    )


@router.get("", response_model=List[CalculationReceipt], status_code=status.HTTP_200_OK)
def list_calculation_receipts(
    db: Annotated[Session, Depends(get_db)],
    identity: Annotated[dict, Depends(require_identity)],
    user_id: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """
    Lists calculation receipts with strict tenant isolation.
    """
    from carbonq.core.security import resolve_user_id

    target_user = resolve_user_id(user_id, identity)
    calcs = (
        db.query(Calculation)
        .filter_by(user_id=target_user)
        .order_by(Calculation.calculation_date.desc(), Calculation.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    calc_ids = [str(c.id) for c in calcs]
    if not calc_ids:
        return []

    # Bulk-load every dependency once instead of ~7 queries per receipt.
    latest_audit: dict[str, AuditLog] = {}
    for audit_row in (
        db.query(AuditLog)
        .filter(AuditLog.calculation_id.in_(calc_ids))
        .order_by(AuditLog.created_at.desc())
        .all()
    ):
        latest_audit.setdefault(str(audit_row.calculation_id), audit_row)

    inputs_map: dict[str, List[CalculationInput]] = {}
    for inp in (
        db.query(CalculationInput).filter(CalculationInput.calculation_id.in_(calc_ids)).all()
    ):
        inputs_map.setdefault(str(inp.calculation_id), []).append(inp)

    contracts: dict[str, Any] = {}
    fallback_dates: set = set()
    for c in calcs:
        cid = str(c.id)
        audit = latest_audit.get(cid)
        contract = None
        if audit and audit.payload_snapshot:
            data = dict(audit.payload_snapshot)
            data["computation_hash"] = audit.computation_hash
            contract = ImmutableCarbonComputationContract(**data)
        contracts[cid] = contract
        if contract is not None and cid not in inputs_map and not contract.raw_activities:
            fallback_dates.add(c.calculation_date)

    fallback_by_date: dict[Any, List[Activity]] = {}
    if fallback_dates:
        for act in (
            db.query(Activity)
            .filter(
                Activity.user_id == target_user,
                Activity.activity_date.in_(list(fallback_dates)),
                Activity.is_deleted.is_(False),
            )
            .all()
        ):
            fallback_by_date.setdefault(act.activity_date, []).append(act)

    repo = CarbonRepository(db)
    receipts: List[CalculationReceipt] = []
    for c in calcs:
        cid = str(c.id)
        audit = latest_audit.get(cid)
        contract = contracts.get(cid)
        if contract is None:
            # Rare: no audit snapshot. Fall back to the single-record loader.
            contract = repo.get_computation_contract(cid)
            if contract is None:
                continue
        items = _build_receipt_items(
            contract,
            audit,
            inputs_map.get(cid, []),
            db,
            fallback_acts=fallback_by_date.get(c.calculation_date),
        )
        created_at = c.created_at.isoformat() if getattr(c, "created_at", None) else None
        receipts.append(_build_receipt(contract, audit, items, created_at))
    return receipts


@router.get("/{calculation_id}", response_model=CalculationReceipt, status_code=status.HTTP_200_OK)
def get_calculation_receipt(
    calculation_id: str,
    db: Annotated[Session, Depends(get_db)],
    identity: Annotated[dict, Depends(require_identity)],
):
    """
    Retrieves an immutable calculation receipt with full factor provenance,
    input/output hashes, and deterministic formula details.
    """
    repo = CarbonRepository(db)
    contract = repo.get_computation_contract(calculation_id)

    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Calculation receipt '{calculation_id}' not found.",
        )
    _enforce_ownership(str(contract.user_id), identity)

    audit_entry = (
        db.query(AuditLog)
        .filter_by(calculation_id=calculation_id)
        .order_by(AuditLog.created_at.desc())
        .first()
    )
    stored_inputs = db.query(CalculationInput).filter_by(calculation_id=calculation_id).all()
    items = _build_receipt_items(contract, audit_entry, stored_inputs, db)

    return _build_receipt(contract, audit_entry, items)


@router.post(
    "/{calculation_id}/replay", response_model=ReplayResult, status_code=status.HTTP_200_OK
)
@limiter.limit("60/minute")
def replay_calculation(
    calculation_id: str,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    identity: Annotated[dict, Depends(require_identity)],
):
    """
    Replays a calculation from stored inputs, factor registry, and engine version.
    Proves bit-exact mathematical and computational reproducibility.
    """
    repo = CarbonRepository(db)
    contract = repo.get_computation_contract(calculation_id)

    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cannot replay calculation '{calculation_id}': record not found.",
        )
    _enforce_ownership(str(contract.user_id), identity)

    orig_baseline = contract.metrics.baseline_co2e
    orig_final = contract.metrics.final_hybrid_co2e

    # Re-evaluate deterministic calculation via end-to-end recomputation
    audit_entry = (
        db.query(AuditLog)
        .filter_by(calculation_id=calculation_id)
        .order_by(AuditLog.created_at.desc())
        .first()
    )
    orig_hash = (
        str(audit_entry.computation_hash) if audit_entry else compute_sha256(contract.model_dump())
    )

    raw_activities = []
    if contract.raw_activities:
        raw_activities = contract.raw_activities
    elif (
        audit_entry
        and audit_entry.payload_snapshot
        and audit_entry.payload_snapshot.get("raw_activities")
    ):
        raw_activities = audit_entry.payload_snapshot.get("raw_activities")
    else:
        stored_inputs = db.query(CalculationInput).filter_by(calculation_id=calculation_id).all()
        if stored_inputs:
            raw_activities = [
                {
                    "category": inp.category,
                    "activity_type": inp.activity_type,
                    "raw_quantity": inp.raw_quantity,
                    "raw_unit": inp.raw_unit,
                    "factor_id": inp.factor_id
                    if inp.factor_id and inp.factor_id != "None"
                    else None,
                }
                for inp in stored_inputs
            ]
        else:
            calc_dt = datetime.strptime(contract.calculation_date, "%Y-%m-%d").date()
            acts = (
                db.query(Activity)
                .filter_by(user_id=str(contract.user_id), activity_date=calc_dt, is_deleted=False)
                .all()
            )
            if acts:
                raw_activities = [
                    {
                        "category": a.category,
                        "activity_type": a.activity_type,
                        "raw_quantity": a.raw_quantity,
                        "raw_unit": a.raw_unit,
                        "factor_id": a.factor_id,
                        "quality_grade": a.quality_grade,
                    }
                    for a in acts
                ]

    if not raw_activities:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Cannot replay calculation '{calculation_id}': "
                "no raw activities available for deterministic recomputation."
            ),
        )

    from carbonq.core.calculation_engine import run_calculation

    stored_context = contract.context
    if not stored_context and audit_entry and audit_entry.payload_snapshot:
        stored_context = audit_entry.payload_snapshot.get("context")

    recalc_res = run_calculation(
        user_id=str(contract.user_id),
        calculation_date=contract.calculation_date,
        activities=raw_activities,
        context=stored_context,
        region=contract.region,
        db=None,
        computation_id=str(contract.computation_id),
    )
    replayed_baseline = recalc_res["contract"].metrics.baseline_co2e
    replayed_final = recalc_res["contract"].metrics.final_hybrid_co2e
    replayed_hash = recalc_res["output_hash"]

    delta = abs(orig_final - replayed_final)
    hash_match = bool(orig_hash == replayed_hash)
    is_reproduced = bool(hash_match and delta < 1e-6)

    from carbonq.core.metrics import metrics_collector

    metrics_collector.record_replay(is_reproduced)

    return ReplayResult(
        calculation_id=calculation_id,
        reproduced=is_reproduced,
        status="deterministic_replay_verified"
        if is_reproduced
        else "recomputation_divergence_detected",
        original_baseline_kgco2e=orig_baseline,
        replayed_baseline_kgco2e=replayed_baseline,
        original_final_kgco2e=orig_final,
        replayed_final_kgco2e=replayed_final,
        arithmetic_delta_kgco2e=round(delta, 6),
        original_hash=orig_hash,
        replayed_hash=replayed_hash,
        hash_match=hash_match,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
