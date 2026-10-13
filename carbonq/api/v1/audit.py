"""
FastAPI Route: Audit & Cryptographic Provenance Ledger
GET /api/v1/audit/provenance/{id}
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from carbonq.assurance.dossier import build_dossier, render_dossier_pdf
from carbonq.core.security import require_identity
from carbonq.db.models import AuditLog, Calculation
from carbonq.db.repository import CarbonRepository
from carbonq.db.session import get_db

router = APIRouter(prefix="/audit", tags=["Audit & Provenance"])


@router.get("/provenance/{calculation_id}", status_code=status.HTTP_200_OK)
def get_audit_provenance(
    calculation_id: str,
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """
    Exports complete factor lineage ledger, cryptographic SHA-256 audit hash,
    and GHG Protocol compliance record for third-party institutional audits.
    Enforces strict tenant isolation: only the calculation owner or an auditor may access.
    """
    repo = CarbonRepository(db)
    contract = repo.get_computation_contract(calculation_id)

    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Calculation record '{calculation_id}' not found.",
        )

    caller_id = str(identity.get("sub", ""))
    caller_role = str(identity.get("role", "USER"))
    if caller_role not in ("ADMIN", "AUDITOR") and caller_id != str(contract.user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: calculation record belongs to another user",
        )

    audit_entry = (
        db.query(AuditLog)
        .filter_by(calculation_id=calculation_id)
        .order_by(AuditLog.created_at.desc())
        .first()
    )
    if not audit_entry or not audit_entry.computation_hash:
        audit_status = "missing"
        computation_hash = None
        merkle_proof_verified = False
        merkle_root_hash = None
    else:
        import hashlib
        import json

        from carbonq.assurance.dossier import (
            get_audit_signing_key,
            verify_dossier_integrity,
        )

        computation_hash = str(audit_entry.computation_hash)

        # 1. Snapshot Rehash Integrity Verification
        try:
            expected_hash = hashlib.sha256(
                json.dumps(audit_entry.payload_snapshot, sort_keys=True).encode("utf-8")
            ).hexdigest()
            snapshot_verified = bool(expected_hash == computation_hash)
        except Exception:
            snapshot_verified = False

        # 2. Independent Merkle Tree & Cryptographic Signature Verification
        signing_key = get_audit_signing_key()
        try:
            dossier = build_dossier(db, calculation_id, signing_key=signing_key)
            dossier_verified = verify_dossier_integrity(dossier, signing_key=signing_key)
            merkle_root_hash = dossier.get("merkle_root")
        except Exception:
            dossier_verified = False
            merkle_root_hash = None

        if snapshot_verified and dossier_verified:
            audit_status = "verified"
            merkle_proof_verified = True
        else:
            audit_status = "unverified"
            merkle_proof_verified = False

    merkle_hash_to_report = merkle_root_hash or computation_hash

    return {
        "calculation_id": calculation_id,
        "computation_id": contract.computation_id,
        "calculation_date": contract.calculation_date,
        "user_id": contract.user_id,
        "audit_status": audit_status,
        "merkle_proof_verified": merkle_proof_verified,
        "cryptographic_merkle_hash": merkle_hash_to_report,
        "computation_hash": computation_hash,
        "compliance_standards": ["GHG Protocol Scope 3", "ISO 14064-1", "PCAF Global Standard"],
        "metrics_summary": {
            "baseline_co2e": contract.metrics.baseline_co2e,
            "ml_residual_applied": contract.metrics.ml_residual_applied,
            "final_hybrid_co2e": contract.metrics.final_hybrid_co2e,
            "conformal_90_interval": [
                contract.conformal_uncertainty.lower_bound,
                contract.conformal_uncertainty.upper_bound,
            ],
        },
        "metrics": contract.metrics.model_dump(),
        "factor_lineage": [p.model_dump() for p in contract.provenance],
        "provenance": [p.model_dump() for p in contract.provenance],
        "category_breakdown": {k: v.model_dump() for k, v in contract.category_breakdown.items()},
        "top_drivers": [d.model_dump() for d in contract.shap_drivers],
    }


@router.get("/dossier/{batch_id}", status_code=status.HTTP_200_OK)
def get_audit_dossier(
    batch_id: str,
    format: str = Query("json", pattern="^(json|pdf)$"),
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """
    ISO 14064-3 assurance dossier: signed JSON-LD with Merkle proofs
    (format=json), or Section-6 style PDF summary (format=pdf).
    batch_id resolves to a calculation id, else to all of a user's calculations.
    Enforces strict tenant isolation: only the owner or an auditor may access.
    """
    caller_id = str(identity.get("sub", ""))
    caller_role = str(identity.get("role", "USER"))

    single = db.query(Calculation).filter_by(id=batch_id).first()
    owner_user_id = str(single.user_id) if single else batch_id

    if caller_role not in ("ADMIN", "AUDITOR") and caller_id != owner_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: assurance dossier belongs to another user",
        )

    try:
        dossier = build_dossier(db, batch_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if format == "pdf":
        pdf = render_dossier_pdf(dossier)
        return Response(content=pdf, media_type="application/pdf")
    return JSONResponse(content=dossier)
