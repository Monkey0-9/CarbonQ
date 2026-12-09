"""Security tests: auth, ownership, input validation, error codes."""

import uuid

from fastapi.testclient import TestClient

from carbonq.api.main import app

client = TestClient(app, raise_server_exceptions=False)

VALID_ACT = {
    "category": "transport",
    "activity_type": "car_petrol_compact",
    "quantity": 10.0,
    "unit": "km",
}


def _register(email_prefix: str, password: str = "password123") -> dict:
    # Unique address per run: the dev sqlite DB persists across suite runs.
    email = f"{email_prefix}_{uuid.uuid4().hex[:8]}@t.com"
    r = client.post("/api/v1/auth/register", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    data = r.json()
    data["_email"] = email
    data["_password"] = password
    return data


def test_register_login_me_roundtrip():
    data = _register("sec_roundtrip")
    tok = data["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert me.status_code == 200
    assert me.json()["user_id"] == data["user_id"]


def test_login_wrong_password_is_401():
    data = _register("sec_wrong")
    r = client.post("/api/v1/auth/login", json={"email": data["_email"], "password": "nope-nope-1"})
    assert r.status_code == 401


def test_duplicate_register_is_409():
    data = _register("sec_dup")
    r = client.post(
        "/api/v1/auth/register", json={"email": data["_email"], "password": "password123"}
    )
    assert r.status_code == 409


def test_calculation_receipt_unauthorized_user_is_403():
    owner = _register("sec_owner")
    intruder = _register("sec_intruder")
    calc = client.post(
        "/api/v1/emissions/calculate",
        json={
            "user_id": owner["user_id"],
            "calculation_date": "2026-10-03",
            "activities": [VALID_ACT],
        },
    )
    assert calc.status_code == 200, calc.text
    cid = calc.json()["computation_id"]
    r = client.get(
        f"/api/v1/calculations/{cid}",
        headers={"Authorization": f"Bearer {intruder['access_token']}"},
    )
    assert r.status_code == 403
    ok = client.get(
        f"/api/v1/calculations/{cid}", headers={"Authorization": f"Bearer {owner['access_token']}"}
    )
    assert ok.status_code == 200

    # Cross-tenant replay isolation check
    replay_intruder = client.post(
        f"/api/v1/calculations/{cid}/replay",
        headers={"Authorization": f"Bearer {intruder['access_token']}"},
    )
    assert replay_intruder.status_code == 403
    replay_owner = client.post(
        f"/api/v1/calculations/{cid}/replay",
        headers={"Authorization": f"Bearer {owner['access_token']}"},
    )
    assert replay_owner.status_code == 200
    assert replay_owner.json()["reproduced"] is True

    # Cross-tenant dossier isolation check
    dossier_intruder = client.get(
        f"/api/v1/audit/dossier/{cid}",
        headers={"Authorization": f"Bearer {intruder['access_token']}"},
    )
    assert dossier_intruder.status_code == 403

    # Cross-tenant provenance isolation check
    prov_intruder = client.get(
        f"/api/v1/audit/provenance/{cid}",
        headers={"Authorization": f"Bearer {intruder['access_token']}"},
    )
    assert prov_intruder.status_code == 403

    # Cross-tenant what-if isolation check
    whatif_intruder = client.post(
        "/api/v1/scenarios/what-if",
        json={
            "calculation_id": cid,
            "modifications": [
                {
                    "original_category": "transport",
                    "original_type": "car_petrol_compact",
                    "target_type": "metro_rail",
                    "quantity": 10.0,
                    "unit": "km",
                }
            ],
        },
        headers={"Authorization": f"Bearer {intruder['access_token']}"},
    )
    assert whatif_intruder.status_code == 403

    # Cross-tenant assistant chat isolation check
    chat_intruder = client.post(
        "/api/v1/assistant/chat",
        json={"calculation_id": cid, "user_message": "Tell me about this footprint"},
        headers={"Authorization": f"Bearer {intruder['access_token']}"},
    )
    assert chat_intruder.status_code == 403

    # Corrupted / invalid bearer token is 401
    bad_token = client.get(
        f"/api/v1/calculations/{cid}",
        headers={"Authorization": "Bearer invalid.corrupted.token.signature"},
    )
    assert bad_token.status_code == 401


def test_missing_calculation_is_404():
    r = client.get("/api/v1/calculations/does-not-exist")
    assert r.status_code == 404


def test_negative_quantity_rejected_422():
    bad = dict(VALID_ACT, quantity=-5.0)
    r = client.post(
        "/api/v1/emissions/calculate",
        json={"user_id": "sec_neg", "calculation_date": "2026-10-03", "activities": [bad]},
    )
    assert r.status_code == 422


def test_impossible_unit_rejected_422():
    bad = dict(VALID_ACT, unit="parsecs")
    r = client.post(
        "/api/v1/emissions/calculate",
        json={"user_id": "sec_unit", "calculation_date": "2026-10-03", "activities": [bad]},
    )
    assert r.status_code in (422, 500)
    if r.status_code == 500:
        raise AssertionError("impossible unit must be validated to 4xx, not 500")


def test_security_headers_and_request_id():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.headers.get("X-Request-ID")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"


def test_operations_receipts_and_audit_events_tenant_isolation():
    """Proves that operational receipts and audit trail enforce tenant isolation."""
    user_a = _register("sec_ops_a")
    user_b = _register("sec_ops_b")

    # User A creates calculation
    calc_a = client.post(
        "/api/v1/emissions/calculate",
        json={
            "user_id": user_a["user_id"],
            "calculation_date": "2026-10-04",
            "activities": [VALID_ACT],
        },
        headers={"Authorization": f"Bearer {user_a['access_token']}"},
    )
    assert calc_a.status_code == 200
    cid_a = calc_a.json()["computation_id"]

    # User B creates calculation
    calc_b = client.post(
        "/api/v1/emissions/calculate",
        json={
            "user_id": user_b["user_id"],
            "calculation_date": "2026-10-04",
            "activities": [VALID_ACT],
        },
        headers={"Authorization": f"Bearer {user_b['access_token']}"},
    )
    assert calc_b.status_code == 200
    cid_b = calc_b.json()["computation_id"]

    # User B lists receipts: must see cid_b, but CANNOT see cid_a
    receipts_b = client.get(
        "/api/v1/operations/receipts",
        headers={"Authorization": f"Bearer {user_b['access_token']}"},
    )
    assert receipts_b.status_code == 200
    b_receipt_cids = [r["calculation_id"] for r in receipts_b.json()]
    assert cid_b in b_receipt_cids
    assert cid_a not in b_receipt_cids

    # User B lists audit events: must see cid_b, but CANNOT see cid_a
    audits_b = client.get(
        "/api/v1/operations/audit-events",
        headers={"Authorization": f"Bearer {user_b['access_token']}"},
    )
    assert audits_b.status_code == 200
    b_audit_cids = [a["calculation_id"] for a in audits_b.json()]
    assert cid_b in b_audit_cids
    assert cid_a not in b_audit_cids


def test_dev_anonymous_cannot_access_other_users_audit_or_dossier():
    """Confirms dev-anonymous callers cannot bypass tenant isolation to view other users' audit or dossier."""
    owner = _register("audit_owner_iso")
    calc = client.post(
        "/api/v1/emissions/calculate",
        json={
            "user_id": owner["user_id"],
            "calculation_date": "2026-10-05",
            "activities": [VALID_ACT],
        },
        headers={"Authorization": f"Bearer {owner['access_token']}"},
    )
    assert calc.status_code == 200
    cid = calc.json()["computation_id"]

    # 1. Unauthenticated in dev defaults to dev-anonymous identity: MUST BE 403 Forbidden
    anon_prov = client.get(f"/api/v1/audit/provenance/{cid}")
    assert anon_prov.status_code == 403
    assert "belongs to another user" in anon_prov.json()["detail"]

    anon_dossier = client.get(f"/api/v1/audit/dossier/{cid}")
    assert anon_dossier.status_code == 403
    assert "belongs to another user" in anon_dossier.json()["detail"]

    # 2. Owner access succeeds
    owner_prov = client.get(
        f"/api/v1/audit/provenance/{cid}",
        headers={"Authorization": f"Bearer {owner['access_token']}"},
    )
    assert owner_prov.status_code == 200
    pdata = owner_prov.json()
    assert pdata["audit_status"] == "verified"
    assert pdata["computation_hash"] is not None
    assert pdata["computation_hash"] != "00000000000000000000000000000000"
    assert pdata["merkle_proof_verified"] is True

    # 3. Auditor access succeeds
    from carbonq.core.security import create_access_token

    auditor_token = create_access_token("auditor_system_id", "AUDITOR")
    auditor_prov = client.get(
        f"/api/v1/audit/provenance/{cid}",
        headers={"Authorization": f"Bearer {auditor_token}"},
    )
    assert auditor_prov.status_code == 200


def test_operations_metrics_requires_privileged_role():
    """Global operations telemetry exposes tenant-wide counts, so it is admin/auditor only."""
    # Invalid token is rejected with 401
    bad_req = client.get(
        "/api/v1/operations/metrics",
        headers={"Authorization": "Bearer invalid_tampered_token"},
    )
    assert bad_req.status_code == 401

    # A plain USER must not see global database counts
    user = _register("ops_metrics_user")
    forbidden = client.get(
        "/api/v1/operations/metrics",
        headers={"Authorization": f"Bearer {user['access_token']}"},
    )
    assert forbidden.status_code == 403

    # An ADMIN sees the operational contract
    from carbonq.core.security import create_access_token

    admin_token = create_access_token("ops_admin_id", "ADMIN")
    good_req = client.get(
        "/api/v1/operations/metrics",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert good_req.status_code == 200
    data = good_req.json()
    assert "api_availability_pct" in data
    assert "receipt_replay_consistency_pct" in data


def test_production_rejects_insecure_defaults():
    """Proves that production environment fails closed if dev placeholder secrets or passwords are used."""
    import pytest

    from carbonq.core.config import Settings

    with pytest.raises(RuntimeError):
        s = Settings(
            APP_ENV="production",
            DATABASE_URL="postgresql+psycopg://carbonq:carbonq_secure_dev_pass_2026@localhost/db",
            JWT_SECRET="a" * 32,
        )
        s.assert_production_safe()

    with pytest.raises(RuntimeError):
        s = Settings(
            APP_ENV="production",
            DATABASE_URL="postgresql+psycopg://valid_user:valid_strong_pass@localhost/db",
            JWT_SECRET="dev_insecure_jwt_secret_token_123456789",
        )
        s.assert_production_safe()
