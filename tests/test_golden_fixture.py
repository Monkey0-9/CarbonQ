"""Release gate: golden fixture with hand-computed values + fail-closed proofs.

Golden ledger:
  car_petrol_compact 18.0 km x 0.142 kg/km  = 2.556 kg
  grid_power_net      4.5 kWh x 0.716 kg/kWh = 3.222 kg
  baseline E_base                        = 5.778 kg
No 0.0 means, no synthetic anchors: every number below is derived, and every
failure mode returns an explicit status instead of a fabricated zero.
"""

import uuid

from fastapi.testclient import TestClient

from carbonq.api.main import app
from carbonq.core.metrology_engine import calculate_baseline

client = TestClient(app)

GOLDEN_ACTIVITIES = [
    {
        "category": "transport",
        "activity_type": "car_petrol_compact",
        "raw_quantity": 18.0,
        "raw_unit": "km",
    },
    {
        "category": "electricity",
        "activity_type": "grid_power_net",
        "raw_quantity": 4.5,
        "raw_unit": "kWh",
    },
]
EXPECTED_BASELINE = round(18.0 * 0.142 + 4.5 * 0.716, 4)  # 5.778


def test_golden_baseline_matches_hand_computation():
    res = calculate_baseline(GOLDEN_ACTIVITIES)
    assert abs(res["baseline_co2e"] - EXPECTED_BASELINE) < 1e-6
    assert res["baseline_co2e"] > 0.0  # never a silent 0.0 on real input
    assert res["baseline_std_error"] > 0.0  # GUM propagated, never zero-width
    factor_ids = {i["factor_id"] for i in res["items"]}
    assert factor_ids == {"trans_car_petrol_compact_arai2024", "elec_grid_in_cea_v22_net"}


def test_golden_end_to_end_contract():
    user_id = f"golden-{uuid.uuid4().hex[:8]}"
    batch = client.post(
        "/api/v1/activities/batch",
        json={
            "user_id": user_id,
            "activity_date": "2026-10-05",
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
    assert batch.status_code == 201
    calc = client.post(
        "/api/v1/emissions/calculate",
        json={
            "user_id": user_id,
            "calculation_date": "2026-10-05",
            "context": {},
        },
    )
    assert calc.status_code == 200
    body = calc.json()
    assert abs(body["metrics"]["baseline_co2e"] - EXPECTED_BASELINE) < 1e-3
    assert body["metrics"]["final_hybrid_co2e"] > 0.0
    conf = body["conformal_uncertainty"]
    assert conf["upper_bound"] >= conf["lower_bound"] >= 0.0
    assert conf["upper_bound"] > conf["lower_bound"]  # non-degenerate interval
    assert len(body["provenance"]) == 2
    assert len(body["computation_hash"]) == 64


def test_fail_closed_no_synthetic_numbers():
    # Unknown factor: explicit 422, never a guessed number.
    bad = client.post(
        "/api/v1/activities/batch",
        json={
            "user_id": "golden-bad",
            "activity_date": "2026-10-05",
            "activities": [
                {
                    "category": "transport",
                    "activity_type": "rocket_ship",
                    "quantity": 5.0,
                    "unit": "km",
                }
            ],
        },
    )
    assert bad.status_code == 422

    # What-if without any resolvable baseline: explicit 422, never anchor 10.0.
    whatif = client.post(
        "/api/v1/scenarios/what-if",
        json={
            "modifications": [
                {
                    "original_type": "car_petrol_compact",
                    "target_type": "metro_rail",
                    "quantity": 18.0,
                    "unit": "km",
                }
            ],
        },
    )
    assert whatif.status_code == 422

    # Empty batch: explicit 422, never Mean 0.0.
    empty = client.post(
        "/api/v1/activities/batch",
        json={
            "user_id": "golden-empty",
            "activity_date": "2026-10-05",
            "activities": [],
        },
    )
    assert empty.status_code == 422
