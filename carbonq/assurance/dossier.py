"""
CarbonQ ISO 14064-3 Assurance Dossier Builder (Roadmap Issue #3).

Aggregates daily activity records, factor lineage, GUM uncertainty, and ML
adjustments into a signed Merkle tree. Serves:
  - signed JSON-LD dossier with per-leaf Merkle proofs, and
  - a Section-6 style PDF summary (reportlab).

Tamper-evidence: mutating any leaf changes the root; verify_proof recomputes
the path and fails closed on mismatch.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from carbonq.core.registry import registry

LEAF_PREFIX = b"\x00"
NODE_PREFIX = b"\x01"


def sha256_hex(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def leaf_hash(record: Dict[str, Any]) -> str:
    """Computes RFC 6962 domain-separated leaf hash: SHA-256(0x00 || canonical_json)."""
    canonical_bytes = json.dumps(record, sort_keys=True, separators=(",", ":"), default=str).encode(
        "utf-8"
    )
    return hashlib.sha256(LEAF_PREFIX + canonical_bytes).hexdigest()


def hash_internal_node(left_hex: str, right_hex: str) -> str:
    """Computes RFC 6962 interior node hash: SHA-256(0x01 || left_bytes || right_bytes)."""
    left_bytes = bytes.fromhex(left_hex)
    right_bytes = bytes.fromhex(right_hex)
    return hashlib.sha256(NODE_PREFIX + left_bytes + right_bytes).hexdigest()


@dataclass
class MerkleProofStep:
    sibling: str
    position: str  # "left" | "right"


def merkle_root(leaves: List[str]) -> str:
    """RFC 6962 Merkle tree hash (MTH) over hex leaf hashes with domain separation."""
    if not leaves:
        raise ValueError("Cannot build Merkle tree: no leaves.")
    n = len(leaves)
    if n == 1:
        return leaves[0]
    k = 1 << ((n - 1).bit_length() - 1)
    left = merkle_root(leaves[:k])
    right = merkle_root(leaves[k:])
    return hash_internal_node(left, right)


def _rfc6962_proof(leaves: List[str], m: int) -> List[MerkleProofStep]:
    n = len(leaves)
    if n <= 1:
        return []
    k = 1 << ((n - 1).bit_length() - 1)
    if m < k:
        right_hash = merkle_root(leaves[k:])
        subpath = _rfc6962_proof(leaves[:k], m)
        return subpath + [MerkleProofStep(sibling=right_hash, position="right")]
    else:
        left_hash = merkle_root(leaves[:k])
        subpath = _rfc6962_proof(leaves[k:], m - k)
        return subpath + [MerkleProofStep(sibling=left_hash, position="left")]


def merkle_proof(leaves: List[str], index: int) -> Tuple[str, List[MerkleProofStep]]:
    """RFC 6962 Root + proof path for leaves[index]. Raises on bad index/empty."""
    if not leaves:
        raise ValueError("Cannot prove membership: no leaves.")
    if not (0 <= index < len(leaves)):
        raise ValueError(f"Leaf index {index} out of range ({len(leaves)}).")
    root = merkle_root(leaves)
    path = _rfc6962_proof(leaves, index)
    return root, path


def verify_proof(leaf: str, proof: List[MerkleProofStep], root: str) -> bool:
    """Recomputes RFC 6962 path with domain separation; True only on exact root match."""
    current = leaf
    for step in proof:
        if step.position == "right":
            current = hash_internal_node(current, step.sibling)
        else:
            current = hash_internal_node(step.sibling, current)
    return current == root


def get_audit_signing_key() -> str:
    from carbonq.core.config import get_settings

    try:
        settings = get_settings()
        return (
            getattr(settings, "AUDIT_SIGNING_KEY", None)
            or getattr(settings, "JWT_SECRET", None)
            or "dev-audit-key-32bytes-secure-hash"
        )
    except Exception:
        return "dev-audit-key-32bytes-secure-hash"


def compute_dossier_signature(root: str, signing_key: str) -> str:
    """Computes HMAC-SHA256 signature over the Merkle root with a signing key."""
    return hmac.new(signing_key.encode("utf-8"), root.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_dossier_signature(root: str, signature: str, signing_key: str) -> bool:
    """Verifies HMAC-SHA256 signature in constant time."""
    expected = compute_dossier_signature(root, signing_key)
    return hmac.compare_digest(expected, signature)


def verify_dossier_integrity(dossier: Dict[str, Any], signing_key: Optional[str] = None) -> bool:
    """
    Independently verifies all cryptographic claims in a dossier:
    1. Recomputed Merkle root matches declared merkle_root.
    2. Every leaf proof recomputes to the Merkle root.
    3. The HMAC signature verifies against the signing key.
    """
    key = signing_key or get_audit_signing_key()
    declared_root = dossier.get("merkle_root")
    if not declared_root:
        return False

    entries = dossier.get("entries", [])
    if not entries:
        return False

    recomputed_leaves = [leaf_hash(e) for e in entries]
    try:
        recomputed_root = merkle_root(recomputed_leaves)
    except Exception:
        return False

    if recomputed_root != declared_root:
        return False

    sig = dossier.get("signature")
    if not sig or not verify_dossier_signature(declared_root, sig, key):
        return False

    proofs = dossier.get("merkle_proofs", [])
    if len(proofs) != len(recomputed_leaves):
        return False

    for p in proofs:
        idx = p.get("leaf_index")
        if idx is None or not (0 <= idx < len(recomputed_leaves)):
            return False
        steps = [
            MerkleProofStep(sibling=s["sibling"], position=s["position"])
            for s in p.get("steps", [])
        ]
        if not verify_proof(recomputed_leaves[idx], steps, declared_root):
            return False

    return True


def build_dossier(db: Session, batch_id: str, signing_key: Optional[str] = None) -> Dict[str, Any]:
    """Bundle calculations for batch_id (calculation id, else user id)."""
    from carbonq.db.models import Activity, AuditLog, Calculation
    from carbonq.db.repository import CarbonRepository

    repo = CarbonRepository(db)
    calculations: List[Calculation] = []
    single = db.query(Calculation).filter_by(id=batch_id).first()
    if single is not None:
        calculations = [single]
    else:
        calculations = (
            db.query(Calculation)
            .filter_by(user_id=batch_id)
            .order_by(Calculation.calculation_date)
            .all()
        )
    if not calculations:
        raise KeyError(f"No calculations found for batch '{batch_id}'.")

    leaves: List[str] = []
    entries: List[Dict[str, Any]] = []
    for calc in calculations:
        calc_id = str(getattr(calc, "id"))
        contract = repo.get_computation_contract(calc_id)
        acts = (
            db.query(Activity)
            .filter_by(user_id=calc.user_id, activity_date=calc.calculation_date)
            .all()
        )
        activity_records = [
            {
                "activity_id": a.id,
                "category": a.category,
                "activity_type": a.activity_type,
                "raw_quantity": a.raw_quantity,
                "raw_unit": a.raw_unit,
                "normalized_quantity": a.normalized_quantity,
                "normalized_unit": a.normalized_unit,
                "factor_id": a.factor_id,
                "quality_grade": a.quality_grade,
            }
            for a in acts
        ]
        audit = (
            db.query(AuditLog)
            .filter_by(calculation_id=calc.id)
            .order_by(AuditLog.created_at.desc())
            .first()
        )
        leaf_record = {
            "calculation_id": calc.id,
            "calculation_date": calc.calculation_date.isoformat(),
            "baseline_co2e": calc.baseline_co2e,
            "final_hybrid_co2e": calc.final_hybrid_co2e,
            "factor_registry_hash": getattr(calc, "factor_registry_hash", None),
            "input_hash": getattr(calc, "input_hash", None),
            "activities": activity_records,
            "provenance": [p.model_dump() for p in contract.provenance] if contract else [],
            "computation_hash": audit.computation_hash if audit else None,
        }
        leaves.append(leaf_hash(leaf_record))
        entries.append(leaf_record)

    root = merkle_root(leaves)
    proofs = []
    for i in range(len(leaves)):
        _, path = merkle_proof(leaves, i)
        proofs.append(
            {
                "leaf_index": i,
                "leaf_hash": leaves[i],
                "steps": [{"sibling": s.sibling, "position": s.position} for s in path],
            }
        )
    dossier_body = {
        "@context": "https://schema.org/",
        "@type": "Dataset",
        "name": f"CarbonQ ISO 14064-3 assurance dossier for batch {batch_id}",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "standards": ["ISO 14064-1", "ISO 14064-3", "GHG Protocol", "ISAE 3410"],
        "registry_hash": registry.registry_hash,
        "merkle_root": root,
        "leaf_count": len(leaves),
        "entries": entries,
        "merkle_proofs": proofs,
    }
    key = signing_key or get_audit_signing_key()
    signature = compute_dossier_signature(root, key)
    dossier_body["signature"] = signature
    dossier_body["signing_algorithm"] = "HMAC-SHA256"
    return dossier_body


def render_dossier_pdf(dossier: Dict[str, Any]) -> bytes:
    """Section-6 style PDF summary of the dossier."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, _ = A4
    y = 800.0
    c.setFont("Helvetica-Bold", 16)
    c.drawString(20 * mm, y, "CarbonQ ISO 14064-3 Assurance Dossier")
    y -= 10 * mm
    c.setFont("Helvetica", 10)
    lines = [
        f"Generated: {dossier.get('generated_at')}",
        f"Standards: {', '.join(dossier.get('standards', []))}",
        f"Merkle root: {dossier.get('merkle_root')}",
        f"Registry hash: {dossier.get('registry_hash')}",
        f"Entries: {dossier.get('leaf_count')}",
        f"Signature: {dossier.get('signature')}",
        "",
        "Per-calculation entries (factor lineage, GUM error, ML adjustment):",
    ]
    for entry in dossier.get("entries", [])[:25]:
        prov = entry.get("provenance", [])
        lines.append(
            f"- {entry.get('calculation_date')} {entry.get('calculation_id')}: "
            f"baseline={entry.get('baseline_co2e')} kg, final={entry.get('final_hybrid_co2e')} kg, "
            f"factors={len(prov)}, activities={len(entry.get('activities', []))}"
        )
    for line in lines:
        if y < 20 * mm:
            c.showPage()
            c.setFont("Helvetica", 10)
            y = 280 * mm
        c.drawString(15 * mm, y, line[:110])
        y -= 5 * mm
    c.showPage()
    c.save()
    return buf.getvalue()
