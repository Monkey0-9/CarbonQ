"""
End-to-End API Integration Test Suite
Verifies all FastAPI route contracts, data persistence, and calculations.
"""

from fastapi.testclient import TestClient

from carbonq.api.main import app
from carbonq.core.security import create_access_token

client = TestClient(app)


def test_health_and_root():
    res = client.get("/")
    assert res.status_code == 200
    assert "CarbonQ" in res.text
    assert "Executive Overview" in res.text

    h_res = client.get("/health")
    assert h_res.status_code == 200
    health = h_res.json()
    assert health["status"] in ("healthy", "degraded")
    assert health["database"]["status"] == "healthy"
    assert health["database"]["latency_ms"] is not None
    assert health["factor_registry"]["factors_loaded"] >= 15
    assert len(health["factor_registry"]["hash"]) == 64
    assert health["ollama"]["status"] in ("healthy", "unreachable", "disabled", "degraded")


def test_factors_endpoint():
    res = client.get("/api/v1/factors")
    assert res.status_code == 200
    data = res.json()
    assert "factors" in data
    assert data["total_factors"] >= 15


def test_batch_activity_and_emission_calculation_flow():
    user_id = "3fa85f64-5717-4562-b3fc-2c963f66afa6"
    act_date = "2026-10-02"

    # 1. Batch activity ingestion
    batch_payload = {
        "user_id": user_id,
        "activity_date": act_date,
        "activities": [
            {
                "category": "transport",
                "activity_type": "car_petrol_compact",
                "quantity": 18.0,
                "unit": "km",
                "quality_grade": "tier1_self_reported",
            },
            {
                "category": "electricity",
                "activity_type": "grid_power_net",
                "quantity": 4.5,
                "unit": "kWh",
                "quality_grade": "tier2_receipt_verified",
            },
        ],
    }
    batch_res = client.post("/api/v1/activities/batch", json=batch_payload)
    assert batch_res.status_code == 201
    b_data = batch_res.json()
    assert b_data["status"] == "success"
    assert len(b_data["items"]) == 2

    # 2. Emissions calculation
    calc_payload = {
        "user_id": user_id,
        "calculation_date": act_date,
        "context": {"ambient_temp_c": 34.0, "congestion_index": 1.35, "co_occupants": 1},
    }
    calc_res = client.post("/api/v1/emissions/calculate", json=calc_payload)
    assert calc_res.status_code == 200
    calc_data = calc_res.json()

    # Validate Canonical Contract Fields
    assert "computation_id" in calc_data
    assert "metrics" in calc_data
    assert calc_data["metrics"]["baseline_co2e"] > 0.0
    assert calc_data["metrics"]["final_hybrid_co2e"] > 0.0
    assert "conformal_uncertainty" in calc_data
    conf = calc_data["conformal_uncertainty"]
    assert conf["upper_bound"] >= conf["lower_bound"]
    assert len(calc_data["shap_drivers"]) > 0
    assert len(calc_data["provenance"]) > 0

    comp_id = calc_data["computation_id"]
    auth_headers = {"Authorization": f"Bearer {create_access_token(user_id, 'USER')}"}

    # 3. What-If Scenario
    whatif_payload = {
        "calculation_id": comp_id,
        "modifications": [
            {
                "original_category": "transport",
                "original_type": "car_petrol_compact",
                "target_type": "metro_rail",
                "quantity": 18.0,
                "unit": "km",
            }
        ],
    }
    whatif_res = client.post("/api/v1/scenarios/what-if", json=whatif_payload, headers=auth_headers)
    assert whatif_res.status_code == 200
    w_data = whatif_res.json()
    assert w_data["scenario_emissions_kg"] < w_data["current_emissions_kg"]
    assert w_data["absolute_reduction_kg"] > 0.0
    assert len(w_data["factor_provenance_citations"]) > 0

    # 4. Guardrailed Assistant Chat
    chat_payload = {
        "calculation_id": comp_id,
        "user_message": "Why are my emissions elevated today?",
    }
    chat_res = client.post("/api/v1/assistant/chat", json=chat_payload, headers=auth_headers)
    assert chat_res.status_code == 200
    c_data = chat_res.json()
    assert "response_text" in c_data
    assert c_data["guardrail_status"] in ["passed", "fallback_engaged"]
    assert c_data["verified_numbers_count"] > 0

    # 5. Provenance & Cryptographic Audit Hash
    audit_res = client.get(f"/api/v1/audit/provenance/{comp_id}", headers=auth_headers)
    assert audit_res.status_code == 200
    a_data = audit_res.json()
    assert len(a_data["cryptographic_merkle_hash"]) == 64
    assert len(a_data["factor_lineage"]) > 0

    # 6. Immutable Calculation Receipt & Deterministic Replay
    receipt_res = client.get(f"/api/v1/calculations/{comp_id}", headers=auth_headers)
    assert receipt_res.status_code == 200
    r_data = receipt_res.json()
    assert r_data["calculation_id"] == comp_id
    assert r_data["final_kgco2e"] > 0.0
    assert len(r_data["output_hash"]) == 64
    assert len(r_data["activities"]) > 0
    first_item = r_data["activities"][0]
    assert first_item["raw_quantity"] == 18.0
    assert first_item["raw_unit"] == "km"
    assert first_item["factor_value"] > 0.0
    assert first_item["co2e_kg"] > 0.0

    replay_res = client.post(f"/api/v1/calculations/{comp_id}/replay", headers=auth_headers)
    assert replay_res.status_code == 200
    rep_data = replay_res.json()
    assert rep_data["reproduced"] is True
    assert rep_data["hash_match"] is True
    assert rep_data["arithmetic_delta_kgco2e"] == 0.0
    assert rep_data["status"] == "deterministic_replay_verified"
    assert rep_data["replayed_hash"] == r_data["output_hash"]

    # 7. List user calculation receipts
    list_res = client.get("/api/v1/calculations", headers=auth_headers)
    assert list_res.status_code == 200
    l_data = list_res.json()
    assert isinstance(l_data, list)
    assert len(l_data) > 0
    assert any(x["calculation_id"] == comp_id for x in l_data)


def test_operations_endpoints():
    """Validates Enterprise Console operations, SLO metrics, and receipts."""
    from carbonq.core.security import create_access_token

    auditor_headers = {"Authorization": f"Bearer {create_access_token('ops-auditor', 'AUDITOR')}"}
    user_headers = {"Authorization": f"Bearer {create_access_token('ops-user', 'USER')}"}

    # 0. Regular USER role cannot access global operations metrics
    forbidden_res = client.get("/api/v1/operations/metrics", headers=user_headers)
    assert forbidden_res.status_code == 403

    # 1. SLO metrics (ADMIN/AUDITOR only)
    m_res = client.get("/api/v1/operations/metrics", headers=auditor_headers)
    assert m_res.status_code == 200
    m_data = m_res.json()
    assert m_data["status"] == "healthy"
    assert m_data["api_availability_pct"] >= 99.9
    assert m_data["receipt_replay_consistency_pct"] == 100.0
    assert m_data["invariant_violations"] == 0
    assert m_data["active_factor_count"] >= 15
    assert m_data["active_factor_registry_version"] == "v2026.1"
    assert m_data["active_model_version"] == "hybrid-lgbm-residual:v1.3.0"

    # 2. Receipts list
    r_res = client.get("/api/v1/operations/receipts")
    assert r_res.status_code == 200
    r_list = r_res.json()
    assert isinstance(r_list, list)

    # 3. Audit trail
    a_res = client.get("/api/v1/operations/audit-events")
    assert a_res.status_code == 200
    a_list = a_res.json()
    assert isinstance(a_list, list)

    # 4. ML automation report (ADMIN/AUDITOR only)
    auto_forbidden = client.get("/api/v1/operations/automation", headers=user_headers)
    assert auto_forbidden.status_code == 403
    auto_res = client.get("/api/v1/operations/automation", headers=auditor_headers)
    assert auto_res.status_code == 200
    assert "status" in auto_res.json()


def test_forecast_provenance_and_cold_start_priors():
    """Validates that cold-start forecast uses versioned priors and strictly separates observed vs imputed."""
    res = client.get("/api/v1/forecast/7-day?user_id=cold_start_test_user")
    assert res.status_code == 200
    data = res.json()
    assert data["cold_start_warning"] is True
    assert data["prior_version"] == "v2026.1_in_urban_tier1"
    assert "CEA" in str(data["prior_citation"])
    # All historical points in cold start are imputed, so observed_co2e must be strictly None
    for pt in data["historical"]:
        assert pt["is_imputed"] is True
        assert pt["data_quality"] == "reference_prior"
        assert pt["observed_co2e"] is None
        assert pt["co2e"] > 0.0


def test_forecast_evaluation_endpoint():
    """Validates that GET /api/v1/forecast/evaluation returns verified empirical external validation."""
    res = client.get("/api/v1/forecast/evaluation")
    assert res.status_code == 200
    data = res.json()
    assert "external_real_world_validation" in data
    ext = data["external_real_world_validation"]
    assert ext["dataset_name"] == "uk_desnz_household_energy_transport_2023.csv"
    assert ext["forecaster_mae_kg"] > 0.0
    assert ext["empirical_coverage_pct"] >= 80.0


def test_database_initialization():
    """Validates standalone database schema and factor synchronization."""
    from carbonq.db.init_db import init_database

    init_database()
