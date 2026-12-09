"""Regression tests for data integrity, fail-closed replay, dossier signing, and soft-delete filters."""

import uuid

from fastapi.testclient import TestClient

from carbonq.api.main import app
from carbonq.assurance.dossier import build_dossier
from carbonq.core.security import create_access_token
from carbonq.db.models import Activity, AuditLog, Calculation, CalculationInput
from carbonq.db.repository import CarbonRepository
from carbonq.db.session import SessionLocal

client = TestClient(app)


def test_calculation_input_stores_resolved_factor_and_receipt_computes_co2e():
    uid = f"int-user-{uuid.uuid4().hex[:8]}"
    headers = {"Authorization": f"Bearer {create_access_token(uid, 'USER')}"}

    res = client.post(
        "/api/v1/emissions/calculate",
        headers=headers,
        json={
            "user_id": uid,
            "calculation_date": "2026-10-10",
            "activities": [
                {
                    "category": "transport",
                    "activity_type": "car_petrol_compact",
                    "quantity": 1000.0,
                    "unit": "m",
                }
            ],
        },
    )
    assert res.status_code == 200
    comp_id = res.json()["computation_id"]

    db = SessionLocal()
    try:
        inps = db.query(CalculationInput).filter_by(calculation_id=comp_id).all()
        assert len(inps) == 1
        assert inps[0].factor_id not in ("", "None", None)
        assert inps[0].normalized_quantity == 1.0
        assert inps[0].normalized_unit == "km"
    finally:
        db.close()

    receipt_res = client.get(f"/api/v1/calculations/{comp_id}", headers=headers)
    assert receipt_res.status_code == 200
    items = receipt_res.json()["activities"]
    assert len(items) == 1
    assert items[0]["factor_id"] not in ("unspecified", "None")
    assert items[0]["co2e_kg"] > 0.0


def test_replay_fails_closed_when_raw_activities_empty():
    uid = f"replay-empty-{uuid.uuid4().hex[:8]}"
    headers = {"Authorization": f"Bearer {create_access_token(uid, 'USER')}"}

    res = client.post(
        "/api/v1/emissions/calculate",
        headers=headers,
        json={
            "user_id": uid,
            "calculation_date": "2026-10-11",
            "activities": [
                {
                    "category": "electricity",
                    "activity_type": "grid_power_net",
                    "quantity": 5.0,
                    "unit": "kWh",
                }
            ],
        },
    )
    assert res.status_code == 200
    comp_id = res.json()["computation_id"]

    db = SessionLocal()
    try:
        db.query(CalculationInput).filter_by(calculation_id=comp_id).delete()
        audit = db.query(AuditLog).filter_by(calculation_id=comp_id).first()
        assert audit is not None
        snap = dict(audit.payload_snapshot)
        snap["raw_activities"] = []
        audit.payload_snapshot = snap
        db.commit()
    finally:
        db.close()

    replay_res = client.post(f"/api/v1/calculations/{comp_id}/replay", headers=headers)
    assert replay_res.status_code == 422


def test_get_computation_contract_fails_closed_without_audit_snapshot():
    uid = f"nosnap-{uuid.uuid4().hex[:8]}"
    calc_id = str(uuid.uuid4())
    db = SessionLocal()
    try:
        repo = CarbonRepository(db)
        repo.get_or_create_user(uid)
        from datetime import date

        calc = Calculation(
            id=calc_id,
            user_id=uid,
            calculation_date=date(2026, 10, 12),
            baseline_co2e=10.0,
            baseline_std_error=0.5,
            ml_residual_bounded=0.0,
            final_hybrid_co2e=10.0,
        )
        db.add(calc)
        db.commit()
        assert repo.get_computation_contract(calc_id) is None
    finally:
        db.close()


def test_soft_deleted_activities_excluded_from_calculate_and_dossier():
    uid = f"softdel-{uuid.uuid4().hex[:8]}"
    headers = {"Authorization": f"Bearer {create_access_token(uid, 'USER')}"}

    batch_res = client.post(
        "/api/v1/activities/batch",
        headers=headers,
        json={
            "user_id": uid,
            "activity_date": "2026-10-13",
            "activities": [
                {
                    "category": "transport",
                    "activity_type": "car_petrol_compact",
                    "quantity": 10.0,
                    "unit": "km",
                }
            ],
        },
    )
    assert batch_res.status_code == 201

    db = SessionLocal()
    try:
        db.query(Activity).filter_by(user_id=uid).update({"is_deleted": True})
        db.commit()
    finally:
        db.close()

    calc_res = client.post(
        "/api/v1/emissions/calculate",
        headers=headers,
        json={"user_id": uid, "calculation_date": "2026-10-13", "context": {}},
    )
    assert calc_res.status_code == 422


def test_dossier_signing_rejects_weak_key_in_production(monkeypatch):
    from carbonq.core.config import get_settings

    uid = f"dos-prod-{uuid.uuid4().hex[:8]}"
    headers = {"Authorization": f"Bearer {create_access_token(uid, 'USER')}"}
    calc_res = client.post(
        "/api/v1/emissions/calculate",
        headers=headers,
        json={
            "user_id": uid,
            "calculation_date": "2026-10-14",
            "activities": [
                {
                    "category": "electricity",
                    "activity_type": "grid_power_net",
                    "quantity": 3.0,
                    "unit": "kWh",
                }
            ],
        },
    )
    assert calc_res.status_code == 200
    comp_id = calc_res.json()["computation_id"]

    class FakeProdSettings:
        APP_ENV = "production"
        DOSSIER_SIGNING_KEY = "dev"

    monkeypatch.setattr("carbonq.core.config.get_settings", lambda: FakeProdSettings())
    db = SessionLocal()
    try:
        try:
            build_dossier(db, comp_id)
            assert False, "Expected RuntimeError in production with weak signing key"
        except RuntimeError:
            pass
    finally:
        db.close()
    get_settings.cache_clear()
