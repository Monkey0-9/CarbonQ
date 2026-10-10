"""Issue #3: ISO 14064-3 dossier — Merkle proofs, tamper-evidence, JSON-LD + PDF."""

import uuid

from fastapi.testclient import TestClient

from carbonq.api.main import app
from carbonq.assurance.dossier import (
    MerkleProofStep,
    leaf_hash,
    merkle_proof,
    merkle_root,
    verify_proof,
)

client = TestClient(app)


def test_merkle_root_and_proof_verify():
    leaves = [leaf_hash({"i": i}) for i in range(5)]
    root, path = merkle_proof(leaves, 2)
    assert root == merkle_root(leaves)
    steps = [MerkleProofStep(sibling=s.sibling, position=s.position) for s in path]
    assert verify_proof(leaves[2], steps, root) is True


def test_merkle_tamper_detected():
    leaves = [leaf_hash({"i": i}) for i in range(4)]
    root, path = merkle_proof(leaves, 1)
    steps = [MerkleProofStep(sibling=s.sibling, position=s.position) for s in path]
    assert verify_proof(leaf_hash({"i": "tampered"}), steps, root) is False


def _seed_calculation(user_id: str, act_date: str = "2026-10-03") -> str:
    batch_res = client.post(
        "/api/v1/activities/batch",
        json={
            "user_id": user_id,
            "activity_date": act_date,
            "activities": [
                {
                    "category": "transport",
                    "activity_type": "car_petrol_compact",
                    "quantity": 18.0,
                    "unit": "km",
                },
                {
                    "category": "electricity",
                    "activity_type": "grid_power_net",
                    "quantity": 4.5,
                    "unit": "kWh",
                },
            ],
        },
    )
    assert batch_res.status_code == 201
    calc_res = client.post(
        "/api/v1/emissions/calculate",
        json={"user_id": user_id, "calculation_date": act_date, "context": {}},
    )
    assert calc_res.status_code == 200
    return calc_res.json()["computation_id"]


def test_dossier_json_and_pdf():
    user_id = f"dossier-user-{uuid.uuid4().hex[:8]}"
    comp_id = _seed_calculation(user_id)

    res = client.get(f"/api/v1/audit/dossier/{comp_id}")
    assert res.status_code == 200
    dossier = res.json()
    assert dossier["merkle_root"] and len(dossier["merkle_root"]) == 64
    assert dossier["leaf_count"] >= 1
    assert "signature" in dossier
    assert any("ISO 14064-3" in s for s in dossier["standards"])
    # Every proof must verify against the root.
    for proof in dossier["merkle_proofs"]:
        steps = [
            MerkleProofStep(sibling=s["sibling"], position=s["position"]) for s in proof["steps"]
        ]
        assert verify_proof(proof["leaf_hash"], steps, dossier["merkle_root"]) is True

    # User-level batch bundles the same calculation.
    user_res = client.get(f"/api/v1/audit/dossier/{user_id}")
    assert user_res.status_code == 200
    assert user_res.json()["leaf_count"] >= 1

    pdf_res = client.get(f"/api/v1/audit/dossier/{comp_id}?format=pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:5] == b"%PDF-"

    missing = client.get("/api/v1/audit/dossier/does-not-exist-zzz")
    assert missing.status_code == 404
