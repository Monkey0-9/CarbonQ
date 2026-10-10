"""
CarbonQ Adversarial Stress & Robustness Testing Suite
Tests edge cases, extreme boundary values, rapid calculation bursts,
calendar anomalies (leap day), and fail-closed safety under adversarial inputs.
Audience: Technology Risk, Red Team Auditing, Enterprise SRE.
"""

from fastapi.testclient import TestClient

from carbonq.api.main import app

client = TestClient(app)


def test_rapid_burst_calculations():
    """Validates gateway stability, memory safety, and determinism under rapid bursts."""
    payload = {
        "user_id": "stress_user_burst",
        "calculation_date": "2026-05-15",
        "activities": [
            {
                "category": "transport",
                "activity_type": "car_petrol_compact",
                "quantity": 12.5,
                "unit": "km",
            },
            {
                "category": "electricity",
                "activity_type": "grid_power_net",
                "quantity": 4.2,
                "unit": "kWh",
            },
        ],
    }
    results = []
    for _ in range(25):
        resp = client.post("/api/v1/emissions/calculate", json=payload)
        assert resp.status_code == 200
        results.append(resp.json()["metrics"]["final_hybrid_co2e"])

    # Strict invariant: all 25 burst calculations must yield bit-exact identical values
    assert all(r == results[0] for r in results)


def test_leap_year_and_boundary_dates():
    """Validates leap day (2024-02-29) and boundary year dates."""
    dates = ["2024-02-29", "2026-01-01", "2026-12-31"]
    for dt in dates:
        payload = {
            "user_id": "calendar_tester",
            "calculation_date": dt,
            "activities": [
                {
                    "category": "transport",
                    "activity_type": "metro_rail",
                    "quantity": 10.0,
                    "unit": "km",
                }
            ],
        }
        resp = client.post("/api/v1/emissions/calculate", json=payload)
        assert resp.status_code == 200
        assert resp.json()["calculation_date"] == dt


def test_extreme_operational_context():
    """Validates system stability under extreme environmental conditions."""
    payload = {
        "user_id": "extreme_context_user",
        "calculation_date": "2026-06-01",
        "context": {
            "ambient_temp_c": 52.0,  # Extreme heatwave
            "congestion_index": 5.0,  # Gridlock traffic
            "co_occupants": 8,
        },
        "activities": [
            {
                "category": "transport",
                "activity_type": "car_petrol_compact",
                "quantity": 25.0,
                "unit": "km",
            },
            {
                "category": "electricity",
                "activity_type": "grid_power_net",
                "quantity": 10.0,
                "unit": "kWh",
            },
        ],
    }
    resp = client.post("/api/v1/emissions/calculate", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    # Physical invariant: hybrid co2e must be positive and bounded
    assert data["metrics"]["final_hybrid_co2e"] > 0.0
    assert data["metrics"]["ml_residual_applied"] is not None


def test_fail_closed_on_invalid_units_and_negatives():
    """Validates fail-closed 422 HTTP responses on illegal inputs."""
    # Negative quantity
    resp1 = client.post(
        "/api/v1/emissions/calculate",
        json={
            "user_id": "malicious_user",
            "calculation_date": "2026-06-01",
            "activities": [
                {
                    "category": "transport",
                    "activity_type": "car_petrol_compact",
                    "quantity": -50.0,
                    "unit": "km",
                }
            ],
        },
    )
    assert resp1.status_code == 422

    # Unknown unit
    resp2 = client.post(
        "/api/v1/emissions/calculate",
        json={
            "user_id": "malicious_user",
            "calculation_date": "2026-06-01",
            "activities": [
                {
                    "category": "transport",
                    "activity_type": "car_petrol_compact",
                    "quantity": 50.0,
                    "unit": "parsecs",
                }
            ],
        },
    )
    assert resp2.status_code == 422


def test_liveness_and_readiness_probes():
    """Validates Kubernetes liveness and readiness probe responses."""
    live_resp = client.get("/health/live")
    assert live_resp.status_code == 200
    assert live_resp.json()["status"] == "alive"

    ready_resp = client.get("/health/ready")
    assert ready_resp.status_code == 200
    assert ready_resp.json()["status"] == "ready"
