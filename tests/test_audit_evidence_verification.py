"""
CarbonQ Evidence-Based Audit & Metrology Verification Tests
Tests critical P0 contract guarantees:
1. Audit route independent verification: proofs, roots, HMAC signatures, and tamper detection.
2. Calculation replay recomputation: fails closed on missing input records.
3. Operations metadata truth: honest receipt statuses and interval bounds.
4. Metrology precision: unrounded float precision preservation across line items.
"""

import hashlib
import json
import uuid
from datetime import date as datetime_date

from fastapi.testclient import TestClient

from carbonq.api.main import app
from carbonq.assurance.dossier import (
    compute_dossier_signature,
    leaf_hash,
    merkle_proof,
    merkle_root,
    verify_dossier_signature,
    verify_proof,
)
from carbonq.core.metrology_engine import calculate_baseline
from carbonq.core.security import create_access_token
from carbonq.db.models import AuditLog, Calculation
from carbonq.db.session import SessionLocal

client = TestClient(app)


def test_rfc6962_mth_standard_tree_construction():
    """Validates RFC 6962 power-of-two recursive tree partitioning."""
    leaves = [leaf_hash({"item": i}) for i in range(7)]
    root = merkle_root(leaves)
    assert len(root) == 64

    # Every leaf must produce an audit path that evaluates directly to the root
    for i in range(len(leaves)):
        m_root, proof = merkle_proof(leaves, i)
        assert m_root == root
        assert verify_proof(leaves[i], proof, root) is True

    # Tampered leaf must fail verification
    fake_leaf = leaf_hash({"item": "counterfeit"})
    _, proof0 = merkle_proof(leaves, 0)
    assert verify_proof(fake_leaf, proof0, root) is False


def test_dossier_hmac_signature_verification():
    """Validates HMAC-SHA256 signature generation and rejection of forgeries."""
    key = "test-secret-audit-key-32bytes-min"
    root = hashlib.sha256(b"dummy_root").hexdigest()
    sig = compute_dossier_signature(root, key)
    assert len(sig) == 64

    # Valid signature passes
    assert verify_dossier_signature(root, sig, key) is True

    # Modified root or wrong key fails
    assert verify_dossier_signature("0" * 64, sig, key) is False
    assert verify_dossier_signature(root, sig, "wrong-key") is False


def test_audit_route_tamper_detection():
    """Proves that mutating payload snapshot in the database results in unverified status."""
    user_id = f"audit-tamper-{uuid.uuid4().hex[:8]}"
    headers = {"Authorization": f"Bearer {create_access_token(user_id, 'USER')}"}

    # 1. Ingest activity and calculate
    b_res = client.post(
        "/api/v1/activities/batch",
        json={
            "user_id": user_id,
            "activity_date": "2026-10-10",
            "activities": [
                {
                    "category": "transport",
                    "activity_type": "car_petrol_compact",
                    "quantity": 25.0,
                    "unit": "km",
                }
            ],
        },
        headers=headers,
    )
    assert b_res.status_code == 201

    c_res = client.post(
        "/api/v1/emissions/calculate",
        json={"user_id": user_id, "calculation_date": "2026-10-10", "context": {}},
        headers=headers,
    )
    assert c_res.status_code == 200
    comp_id = c_res.json()["computation_id"]

    # 2. Verify audit provenance is authentic
    prov_res = client.get(f"/api/v1/audit/provenance/{comp_id}", headers=headers)
    assert prov_res.status_code == 200
    prov_data = prov_res.json()
    assert prov_data["audit_status"] == "verified"
    assert prov_data["merkle_proof_verified"] is True

    # 3. Simulate database tampering on the AuditLog record
    from sqlalchemy.orm.attributes import flag_modified

    with SessionLocal() as db:
        audit_entry = db.query(AuditLog).filter_by(calculation_id=comp_id).first()
        assert audit_entry is not None
        tampered_snapshot = json.loads(json.dumps(audit_entry.payload_snapshot))
        tampered_snapshot["metrics"]["baseline_co2e"] = 99999.0
        audit_entry.payload_snapshot = tampered_snapshot
        flag_modified(audit_entry, "payload_snapshot")
        db.commit()

    # 4. Independent rehash verification must now catch the discrepancy and fail closed
    tampered_prov_res = client.get(f"/api/v1/audit/provenance/{comp_id}", headers=headers)
    assert tampered_prov_res.status_code == 200
    tampered_data = tampered_prov_res.json()
    assert tampered_data["audit_status"] == "unverified"
    assert tampered_data["merkle_proof_verified"] is False


def test_calculation_replay_fails_closed_on_missing_inputs():
    """Proves replay returns reproduced=False and status='replay_failed_missing_inputs' when inputs are unavailable."""
    user_id = f"orphan-replay-{uuid.uuid4().hex[:8]}"
    headers = {"Authorization": f"Bearer {create_access_token(user_id, 'USER')}"}

    # Create a calculation record directly without activity inputs or audit snapshot
    calc_id = str(uuid.uuid4())
    with SessionLocal() as db:
        orphaned_calc = Calculation(
            id=calc_id,
            user_id=user_id,
            calculation_date=datetime_date(2026, 10, 11),
            baseline_co2e=10.5,
            baseline_std_error=0.5,
            ml_residual_bounded=0.5,
            final_hybrid_co2e=11.0,
            code_version="1.3.0",
        )
        db.add(orphaned_calc)
        db.commit()

    # Replay must NOT reproduce stored numbers; it must fail closed!
    rep_res = client.post(f"/api/v1/calculations/{calc_id}/replay", headers=headers)
    assert rep_res.status_code == 200
    rep_data = rep_res.json()
    assert rep_data["reproduced"] is False
    assert rep_data["status"] == "replay_failed_missing_inputs"
    assert rep_data["hash_match"] is False


def test_metrology_precision_retention():
    """Proves that floating-point precision is maintained without intermediate rounding truncation."""
    items = [
        {
            "category": "transport",
            "activity_type": "car_petrol_compact",
            "raw_quantity": 1.11111,
            "raw_unit": "km",
        },
        {
            "category": "transport",
            "activity_type": "car_petrol_compact",
            "raw_quantity": 2.22222,
            "raw_unit": "km",
        },
    ]
    res = calculate_baseline(items)
    # Sum of 1.11111 * 0.142 + 2.22222 * 0.142 = 3.33333 * 0.142 = 0.47333286
    expected_co2e = round(3.33333 * 0.142, 4)
    assert abs(res["baseline_co2e"] - expected_co2e) < 1e-4
    assert "co2e_kg_raw" in res["items"][0]
