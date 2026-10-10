"""
Unit & Integration Tests: Activity Logging Lifecycle, Idempotency, and Audit Ledger
Target Standard: ISO 14064-1, GUM Uncertainty Propagation
"""

import math

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from carbonq.api.main import app
from carbonq.core.metrology_engine import calculate_activity_emission
from carbonq.core.normalization import normalize_quantity
from carbonq.core.registry import registry
from carbonq.db.models import Base
from carbonq.db.session import get_db

# Use in-memory SQLite with StaticPool and check_same_thread=False for multi-threaded TestClient
unit_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=unit_engine)


@pytest.fixture(autouse=True)
def setup_unit_db():
    Base.metadata.create_all(bind=unit_engine)
    yield
    Base.metadata.drop_all(bind=unit_engine)


@pytest.fixture
def db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()


class TestMetrologyFormulasAndUnits:
    """Verifies deterministic physics and GUM uncertainty propagation."""

    def test_unit_conversion_miles_to_km(self):
        norm_qty, canon_unit, mult = normalize_quantity(10.0, "miles", "km")
        assert canon_unit == "km"
        assert math.isclose(norm_qty, 16.0934, rel_tol=1e-4)

    def test_unit_conversion_mwh_to_kwh(self):
        norm_qty, canon_unit, mult = normalize_quantity(2.5, "MWh", "kWh")
        assert canon_unit == "kWh"
        assert math.isclose(norm_qty, 2500.0, rel_tol=1e-5)

    def test_invalid_unit_dimension_rejected(self):
        with pytest.raises(ValueError, match="Unsupported dimensional normalization"):
            normalize_quantity(10.0, "km", "kWh")

    def test_negative_quantity_violates_physical_invariant(self):
        with pytest.raises(ValueError, match="Physical Invariant Violated"):
            calculate_activity_emission(
                {
                    "category": "transport",
                    "activity_type": "car_petrol_compact",
                    "raw_quantity": -15.0,
                    "raw_unit": "km",
                }
            )

    def test_zero_quantity_emits_zero_emission(self):
        res = calculate_activity_emission(
            {
                "category": "transport",
                "activity_type": "car_petrol_compact",
                "raw_quantity": 0.0,
                "raw_unit": "km",
            }
        )
        assert res["co2e_kg"] == 0.0
        assert res["variance"] == 0.0

    def test_gum_uncertainty_propagation(self):
        factor = registry.find_factor("transport", "car_petrol_compact")
        res = calculate_activity_emission(
            {
                "category": "transport",
                "activity_type": "car_petrol_compact",
                "raw_quantity": 50.0,
                "raw_unit": "km",
                "quality_grade": "tier3_sensor_telemetry",
            }
        )
        expected_co2e = 50.0 * float(factor["co2e_factor"])
        assert math.isclose(res["co2e_kg"], expected_co2e, rel_tol=1e-3)
        assert res["variance"] > 0.0
        u_kg = math.sqrt(res["variance"])
        assert u_kg > 0.0


class TestActivityApiLifecycle:
    """Verifies end-to-end REST lifecycle, idempotency, and audit trails."""

    def test_activity_preview_returns_deterministic_trace(self, client):
        resp = client.post(
            "/api/v1/activities/preview",
            json={
                "category": "transport",
                "activity_type": "car_petrol_compact",
                "quantity": 25.0,
                "unit": "km",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["category"] == "transport"
        assert data["normalized_quantity"] == 25.0
        assert data["co2e_kg"] > 0.0
        assert "trace_equation" in data
        assert "ARAI" in data["trace_equation"] or "BS-VI" in data["trace_equation"]

    def test_single_activity_creation_and_idempotency(self, client):
        payload = {
            "user_id": "iso_auditor",
            "activity_date": "2026-10-10",
            "category": "electricity",
            "activity_type": "grid_power_net",
            "factor_id": "elec_grid_in_cea_v22_net",
            "quantity": 100.0,
            "unit": "kWh",
            "idempotency_key": "idem_batch_xyz_999",
            "location": "Bengaluru, IN",
            "source": "sensor_telemetry",
        }
        # First creation
        r1 = client.post("/api/v1/activities", json=payload)
        assert r1.status_code == 201
        created = r1.json()
        assert created["co2e_kg"] == 71.60
        assert created["idempotency_key"] == "idem_batch_xyz_999"

        # Duplicate submission with identical key
        r2 = client.post("/api/v1/activities", json=payload)
        assert r2.status_code == 201
        duplicate = r2.json()
        assert duplicate["id"] == created["id"]
        assert duplicate["co2e_kg"] == created["co2e_kg"]

    def test_activity_crud_lifecycle_and_audit_delta(self, client):
        # 1. Create
        create_payload = {
            "user_id": "audit_user_1",
            "activity_date": "2026-10-10",
            "category": "transport",
            "activity_type": "car_petrol_compact",
            "quantity": 20.0,
            "unit": "km",
        }
        r_create = client.post("/api/v1/activities", json=create_payload)
        assert r_create.status_code == 201
        act = r_create.json()
        act_id = act["id"]
        initial_co2e = act["co2e_kg"]

        # 2. Get by ID
        r_get = client.get(f"/api/v1/activities/{act_id}", params={"user_id": "audit_user_1"})
        assert r_get.status_code == 200
        assert r_get.json()["id"] == act_id

        # 3. List
        r_list = client.get("/api/v1/activities", params={"user_id": "audit_user_1"})
        assert r_list.status_code == 200
        assert r_list.json()["total"] == 1

        # 4. Update (Edit quantity and recalculate)
        r_update = client.put(
            f"/api/v1/activities/{act_id}",
            params={"user_id": "audit_user_1"},
            json={"quantity": 40.0},
        )
        assert r_update.status_code == 200
        updated = r_update.json()
        assert updated["raw_quantity"] == 40.0
        assert math.isclose(updated["co2e_kg"], initial_co2e * 2.0, rel_tol=1e-3)

        # 5. Audit History Verification
        r_audit = client.get(
            f"/api/v1/activities/{act_id}/audit", params={"user_id": "audit_user_1"}
        )
        assert r_audit.status_code == 200
        logs = r_audit.json()
        assert len(logs) == 2
        actions = [entry["action"] for entry in logs]
        assert "UPDATED" in actions
        assert "CREATED" in actions
        # Check delta in update log
        update_log = next(entry for entry in logs if entry["action"] == "UPDATED")
        assert update_log["old_values"]["raw_quantity"] == 20.0
        assert update_log["new_values"]["raw_quantity"] == 40.0

        # 6. Soft Delete (Archive)
        r_del = client.delete(f"/api/v1/activities/{act_id}", params={"user_id": "audit_user_1"})
        assert r_del.status_code == 200

        # Verify omitted from active list
        r_list_after = client.get("/api/v1/activities", params={"user_id": "audit_user_1"})
        assert r_list_after.json()["total"] == 0

        # Verify present when include_deleted=True
        r_list_del = client.get(
            "/api/v1/activities",
            params={"user_id": "audit_user_1", "include_deleted": True},
        )
        assert r_list_del.json()["total"] == 1

    def test_error_states_fail_closed(self, client):
        # Unknown factor raises 422
        r_bad_factor = client.post(
            "/api/v1/activities",
            json={
                "user_id": "u1",
                "activity_date": "2026-10-10",
                "category": "transport",
                "activity_type": "space_rocket_nuclear",
                "quantity": 10.0,
                "unit": "km",
            },
        )
        assert r_bad_factor.status_code == 422

        # Invalid date format raises 400
        r_bad_date = client.post(
            "/api/v1/activities",
            json={
                "user_id": "u1",
                "activity_date": "10-10-2026",
                "category": "transport",
                "activity_type": "car_petrol_compact",
                "quantity": 10.0,
                "unit": "km",
            },
        )
        assert r_bad_date.status_code == 400

        # Non-existent ID raises 404
        r_not_found = client.get(
            "/api/v1/activities/00000000-0000-0000-0000-000000000000",
            params={"user_id": "u1"},
        )
        assert r_not_found.status_code == 404
