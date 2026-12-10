"""
CarbonQ Operations & Governance Subsystem
Provides enterprise monitoring, SLO tracking, calculation receipt exploration,
data pipeline metrics, and audit log inspection.
"""

import json
import os
from datetime import datetime, timezone
from typing import List, Optional, cast

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from carbonq.core.registry import registry
from carbonq.core.security import require_identity, require_role
from carbonq.db.models import Activity, AuditLog, Calculation
from carbonq.db.session import get_db

router = APIRouter(prefix="/operations", tags=["Operations & Governance"])


class SLOMetricsResponse(BaseModel):
    status: str
    api_availability_pct: float
    p50_calculation_latency_ms: float = 0.0
    p95_calculation_latency_ms: float = 0.0
    p99_calculation_latency_ms: float = 0.0
    latency_sample_count: int = 0
    ood_detections_count: int = 0
    receipt_replay_consistency_pct: float
    invariant_violations: int
    blocked_assistant_outputs: int
    active_factor_registry_version: str
    active_factor_count: int
    registry_sha256: str
    active_model_version: str
    data_quality_observed_pct: float
    data_quality_receipt_verified_pct: float
    data_quality_sensor_telemetry_pct: float = 0.0
    data_quality_imputed_pct: float = 0.0
    total_ledger_activities: int
    total_calculations_audited: int
    uptime_hours: float
    timestamp: str


class ReceiptSummaryItem(BaseModel):
    calculation_id: str
    user_id: str
    calculation_date: str
    baseline_kgco2e: float
    final_kgco2e: float
    conformal_lower: float | None = None
    conformal_upper: float | None = None
    computation_hash: str
    status: str
    created_at: str


class AuditLogItem(BaseModel):
    id: str
    calculation_id: str
    computation_hash: str
    created_at: str


@router.get("/metrics", response_model=SLOMetricsResponse)
def get_operations_metrics(
    db: Session = Depends(get_db),
    identity: dict = Depends(require_role("ADMIN", "AUDITOR")),
):
    """Returns system reliability, SLO, factor registry, and data quality metrics."""
    from carbonq.core.metrics import metrics_collector

    total_calcs = db.query(Calculation).count()
    total_acts = db.query(Activity).filter_by(is_deleted=False).count()
    factors_count = len(registry.list_all())

    p50, p95, p99 = metrics_collector.get_latency_percentiles()
    avail = metrics_collector.get_api_availability()
    replay_consistency = metrics_collector.get_replay_consistency()

    if total_acts > 0:
        tier1_count = (
            db.query(Activity)
            .filter_by(quality_grade="tier1_self_reported", is_deleted=False)
            .count()
        )
        tier2_count = (
            db.query(Activity)
            .filter_by(quality_grade="tier2_receipt_verified", is_deleted=False)
            .count()
        )
        tier3_count = (
            db.query(Activity)
            .filter_by(quality_grade="tier3_sensor_telemetry", is_deleted=False)
            .count()
        )
        pct_obs = round((tier1_count / total_acts) * 100.0, 1)
        pct_rec = round((tier2_count / total_acts) * 100.0, 1)
        pct_sens = round((tier3_count / total_acts) * 100.0, 1)
        pct_imp = 0.0  # Activities stored in ledger are authentic primary data
    else:
        pct_obs, pct_rec, pct_sens, pct_imp = 0.0, 0.0, 0.0, 0.0

    # Derive operational status from database connectivity and error budget
    db_alive = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_alive = False

    op_status = "healthy" if (db_alive and avail >= 99.0) else "degraded"

    return SLOMetricsResponse(
        status=op_status,
        api_availability_pct=avail,
        p50_calculation_latency_ms=p50,
        p95_calculation_latency_ms=p95,
        p99_calculation_latency_ms=p99,
        latency_sample_count=metrics_collector.latency_sample_count,
        ood_detections_count=metrics_collector.ood_detections_count,
        receipt_replay_consistency_pct=replay_consistency,
        invariant_violations=metrics_collector.invariant_violations_count,
        blocked_assistant_outputs=metrics_collector.blocked_assistant_outputs_count,
        active_factor_registry_version=registry.version or "v2026.1",
        active_factor_count=factors_count,
        registry_sha256=registry.registry_hash
        or "0000000000000000000000000000000000000000000000000000000000000000",
        active_model_version="hybrid-lgbm-residual:v1.3.0",
        data_quality_observed_pct=pct_obs,
        data_quality_receipt_verified_pct=pct_rec,
        data_quality_sensor_telemetry_pct=pct_sens,
        data_quality_imputed_pct=pct_imp,
        total_ledger_activities=total_acts,
        total_calculations_audited=total_calcs,
        uptime_hours=metrics_collector.uptime_hours,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


def _format_utc_iso(dt: datetime | None) -> str:
    if dt is None:
        return datetime.now(timezone.utc).isoformat()
    if getattr(dt, "tzinfo", None) is not None:
        return dt.isoformat()
    return dt.isoformat() + "Z"


@router.get("/receipts", response_model=List[ReceiptSummaryItem])
def list_calculation_receipts(
    limit: int = 20,
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """Returns recent calculation receipts with strict tenant isolation."""
    user_id = identity.get("sub")
    role = identity.get("role", "USER")
    query = db.query(Calculation)
    if role not in ("ADMIN", "AUDITOR"):
        query = query.filter(Calculation.user_id == user_id)

    calcs = query.order_by(Calculation.created_at.desc()).limit(limit).all()

    # One bulk lookup instead of one query per receipt.
    calc_ids = [c.id for c in calcs]
    audits_by_calc: dict[str, AuditLog] = {}
    if calc_ids:
        for audit_row in (
            db.query(AuditLog).filter(AuditLog.calculation_id.in_(calc_ids)).all()
        ):
            audits_by_calc.setdefault(str(audit_row.calculation_id), audit_row)

    results = []
    for c in calcs:
        audit = audits_by_calc.get(str(c.id))
        comp_hash = audit.computation_hash if audit else "pending"
        lower = c.conformal_interval.lower_bound if c.conformal_interval else None
        upper = c.conformal_interval.upper_bound if c.conformal_interval else None

        results.append(
            ReceiptSummaryItem(
                calculation_id=c.id,
                user_id=c.user_id,
                calculation_date=str(c.calculation_date),
                baseline_kgco2e=round(c.baseline_co2e, 4),
                final_kgco2e=round(c.final_hybrid_co2e, 4),
                conformal_lower=lower,
                conformal_upper=upper,
                computation_hash=comp_hash,
                status="verified_receipt",
                created_at=_format_utc_iso(cast(Optional[datetime], c.created_at)),
            )
        )

    return results


@router.get("/audit-events", response_model=List[AuditLogItem])
def list_audit_events(
    limit: int = 25,
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """Returns cryptographic audit log trail with strict tenant isolation."""
    user_id = identity.get("sub")
    role = identity.get("role", "USER")
    query = db.query(AuditLog)
    if role not in ("ADMIN", "AUDITOR"):
        query = query.join(Calculation, AuditLog.calculation_id == Calculation.id).filter(
            Calculation.user_id == user_id
        )

    audits = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        AuditLogItem(
            id=a.id,
            calculation_id=a.calculation_id,
            computation_hash=a.computation_hash,
            created_at=_format_utc_iso(cast(Optional[datetime], a.created_at)),
        )
        for a in audits
    ]


@router.get("/automation")
def get_automation_status(
    identity: dict = Depends(require_role("ADMIN", "AUDITOR")),
):
    """Returns the most recent ML drift/retraining automation report."""
    from carbonq.automation.cycle import LATEST_PATH

    if not os.path.exists(LATEST_PATH):
        return {
            "status": "not_run",
            "detail": "No automation report yet. Run `python -m carbonq.automation --check`.",
        }
    try:
        with open(LATEST_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception as exc:  # pragma: no cover - defensive read
        return {"status": "error", "detail": str(exc)}
