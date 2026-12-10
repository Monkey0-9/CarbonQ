"""Regression tests for the hardening pass.

Each test pins a failure mode that was previously silent:

* a batch-level idempotency key collapsing every item after the first,
* a same-day recalculation overwriting the earlier audit receipt,
* ``/auth/refresh`` being unusable once the access token expired,
* a missing research artifact reported as both available and missing,
* malformed query dates / incompatible units surfacing as HTTP 500.
"""

import json
import uuid

from fastapi.testclient import TestClient

from carbonq.api.main import app
from carbonq.core.security import create_access_token
from carbonq.db.models import Activity, Calculation
from carbonq.db.session import SessionLocal

client = TestClient(app)


def _user_headers(uid: str) -> dict:
    return {"Authorization": f"Bearer {create_access_token(uid, 'USER')}"}


def test_batch_idempotency_key_keeps_every_item():
    uid = f"batch-key-{uuid.uuid4().hex[:8]}"
    batch_key = f"batch-{uuid.uuid4().hex}"

    res = client.post(
        "/api/v1/activities/batch",
        headers=_user_headers(uid),
        json={
            "user_id": uid,
            "activity_date": "2026-11-01",
            "idempotency_key": batch_key,
            "activities": [
                {
                    "category": "transport",
                    "activity_type": "car_petrol_compact",
                    "quantity": 10.0,
                    "unit": "km",
                },
                {
                    "category": "transport",
                    "activity_type": "car_petrol_compact",
                    "quantity": 25.0,
                    "unit": "km",
                },
            ],
        },
    )
    assert res.status_code == 201
    items = res.json()["items"]
    assert len(items) == 2
    assert items[0]["id"] != items[1]["id"]

    db = SessionLocal()
    try:
        rows = db.query(Activity).filter_by(user_id=uid).all()
        assert len(rows) == 2
        assert len({r.idempotency_key for r in rows}) == 2
    finally:
        db.close()


def test_batch_without_idempotency_key_keeps_every_item():
    uid = f"batch-nokey-{uuid.uuid4().hex[:8]}"
    res = client.post(
        "/api/v1/activities/batch",
        headers=_user_headers(uid),
        json={
            "user_id": uid,
            "activity_date": "2026-11-02",
            "activities": [
                {
                    "category": "transport",
                    "activity_type": "car_petrol_compact",
                    "quantity": 5.0,
                    "unit": "km",
                },
                {
                    "category": "transport",
                    "activity_type": "car_petrol_compact",
                    "quantity": 7.0,
                    "unit": "km",
                },
            ],
        },
    )
    assert res.status_code == 201
    assert len(res.json()["items"]) == 2


def test_second_calculation_same_day_preserves_both_receipts():
    uid = f"same-day-{uuid.uuid4().hex[:8]}"
    headers = _user_headers(uid)
    payload = {
        "user_id": uid,
        "calculation_date": "2026-11-03",
        "activities": [
            {
                "category": "electricity",
                "activity_type": "grid_power_net",
                "quantity": 4.0,
                "unit": "kWh",
            }
        ],
    }

    first = client.post("/api/v1/emissions/calculate", headers=headers, json=payload)
    second = client.post("/api/v1/emissions/calculate", headers=headers, json=payload)
    assert first.status_code == 200
    assert second.status_code == 200

    first_id = first.json()["computation_id"]
    second_id = second.json()["computation_id"]
    assert first_id != second_id

    db = SessionLocal()
    try:
        assert db.query(Calculation).filter_by(id=first_id).first() is not None
        assert db.query(Calculation).filter_by(id=second_id).first() is not None
    finally:
        db.close()

    # Both audit receipts remain retrievable after the recomputation.
    assert client.get(f"/api/v1/calculations/{first_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/calculations/{second_id}", headers=headers).status_code == 200


def test_research_artifacts_never_both_available_and_missing(tmp_path, monkeypatch):
    import carbonq.api.v1.research as research

    (tmp_path / "models.json").write_text(json.dumps([]), encoding="utf-8")
    monkeypatch.setattr(research, "_RESULTS_DIR", tmp_path)

    res = client.get("/api/v1/research/artifacts")
    assert res.status_code == 200
    body = res.json()
    assert "models.json" in body["available_artifacts"]
    assert "ablation.json" in body["missing_artifacts"]
    assert set(body["available_artifacts"]).isdisjoint(body["missing_artifacts"])


def test_refresh_token_flow_survives_access_expiry_and_rejects_wrong_type():
    email = f"refresh-{uuid.uuid4().hex[:8]}@example.com"
    register = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "correct-horse-battery", "home_region": "IN-KA"},
    )
    assert register.status_code == 201
    session = register.json()
    assert session["refresh_token"]

    refreshed = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": session["refresh_token"]}
    )
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]
    assert refreshed.json()["user_id"] == session["user_id"]

    # An access token must not be replayable at the refresh endpoint.
    wrong_type = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": session["access_token"]}
    )
    assert wrong_type.status_code == 401

    # A refresh token must not be usable as a resource bearer token.
    as_bearer = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {session['refresh_token']}"},
    )
    assert as_bearer.status_code == 401


def test_invalid_query_date_returns_422_not_500():
    uid = f"bad-date-{uuid.uuid4().hex[:8]}"
    res = client.get("/api/v1/activities?start_date=2026-13-45", headers=_user_headers(uid))
    assert res.status_code == 422


def test_incompatible_scenario_unit_returns_422_not_500():
    uid = f"bad-unit-{uuid.uuid4().hex[:8]}"
    res = client.post(
        "/api/v1/scenarios/what-if",
        headers=_user_headers(uid),
        json={
            "baseline_co2e": 10.0,
            "modifications": [
                {
                    "original_category": "transport",
                    "original_type": "car_petrol_compact",
                    "target_type": "car_petrol_compact",
                    "quantity": 5.0,
                    "unit": "kWh",
                }
            ],
        },
    )
    assert res.status_code == 422
