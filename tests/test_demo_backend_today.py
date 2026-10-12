"""Today-ship contract: lightweight demo gateway (backend/app/main.py, docker target)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app.main import app
from fastapi.testclient import TestClient

c = TestClient(app)


def test_demo_gateway_full_flow():
    assert c.get("/health").status_code == 200
    b = c.post(
        "/api/v1/activities/batch",
        json={
            "user_id": "demo",
            "activity_date": "2026-10-02",
            "activities": [
                {
                    "category": "transport",
                    "activity_type": "car_petrol",
                    "quantity": 18,
                    "unit": "km",
                },
                {
                    "category": "electricity",
                    "activity_type": "grid_power",
                    "quantity": 4.5,
                    "unit": "kWh",
                },
                {
                    "category": "food",
                    "activity_type": "food_mixed",
                    "quantity": 1.0,
                    "unit": "day",
                },
            ],
        },
    )
    assert b.status_code == 201
    e = c.post(
        "/api/v1/emissions/calculate",
        json={"user_id": "demo", "calculation_date": "2026-10-02", "context": {}},
    )
    assert e.status_code == 200
    cid = e.json()["computation_id"]
    from carbonq.core.security import create_access_token

    auth_headers = {"Authorization": f"Bearer {create_access_token('demo', 'USER')}"}
    w = c.post(
        "/api/v1/scenarios/what-if",
        json={
            "calculation_id": cid,
            "modifications": [
                {"original_type": "car_petrol", "target_type": "metro", "quantity": 18}
            ],
        },
        headers=auth_headers,
    )
    assert (
        w.status_code == 200
        and w.json()["scenario_emissions_kg"] < w.json()["current_emissions_kg"]
    )
    a = c.post(
        "/api/v1/assistant/chat",
        json={"calculation_id": cid, "user_message": "hi"},
        headers=auth_headers,
    )
    assert a.status_code == 200 and a.json()["guardrail_status"] in (
        "passed",
        "fallback",
        "fallback_engaged",
    )
    p = c.get(f"/api/v1/audit/provenance/{cid}", headers=auth_headers)
    assert p.status_code == 200 and len(p.json()["provenance"]) >= 3
