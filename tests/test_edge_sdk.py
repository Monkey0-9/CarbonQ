"""Issue #4: edge SDK — vectorizer, masks, buffer, compression, server contract."""

import json
import math

import pytest

from carbonq.edge.buffer import OfflineBuffer
from carbonq.edge.masks import ACTIVITY_COLUMNS, build_mask, to_imputer_row, validate_mask
from carbonq.edge.vectorizer import haversine_km, vectorize_pings


def _bengaluru_commute(n: int = 120) -> list:
    # ~18.4 km northward commute, 1 ping / 30 s.
    return [
        {"lat": 12.9716 + i * 0.00138, "lon": 77.5946, "t": 1700000000 + i * 30} for i in range(n)
    ]


def test_haversine_bengaluru_scale():
    d = haversine_km(12.9716, 77.5946, 13.0358, 77.5970)
    assert 6.0 < d < 8.5


def test_vectorizer_commute_distance():
    vec = vectorize_pings(_bengaluru_commute())
    assert abs(vec.km - 18.4) < 0.6
    assert vec.ping_count == 120
    assert vec.avg_velocity_kmh > 5.0


def test_vectorizer_rejects_bad_input():
    with pytest.raises(ValueError):
        vectorize_pings([{"lat": 0.0, "lon": 0.0, "t": 0.0}])
    with pytest.raises(ValueError):
        vectorize_pings(
            [
                {"lat": 12.9, "lon": 77.5, "t": 10.0},
                {"lat": 12.91, "lon": 77.5, "t": 5.0},
            ]
        )


def test_payload_compression_ge_65_percent():
    pings = _bengaluru_commute(240)
    raw_bytes = len(json.dumps(pings).encode())
    vec = vectorize_pings(pings)
    vec_bytes = len(json.dumps(vec.as_dict()).encode())
    reduction = 1.0 - vec_bytes / raw_bytes
    assert reduction >= 0.65, f"compression {reduction:.1%} below 65% bar"


def test_mask_conformance_and_rejection():
    mask = build_mask({"km_car": True})
    assert set(mask) == set(ACTIVITY_COLUMNS)
    assert mask["km_car"] is True and mask["kwh_elec"] is False
    row = to_imputer_row({"km_car": 18.4}, mask)
    assert row[0] == 18.4 and all(math.isnan(v) for v in row[1:])
    with pytest.raises(ValueError):
        validate_mask({"rocket_fuel": True})  # type: ignore[dict-item]


def test_offline_buffer_zero_loss_on_disconnect():
    buf = OfflineBuffer()
    payloads = [{"trip": i, "km": 5.0 + i} for i in range(5)]
    for p in payloads:
        buf.enqueue(p)
    assert buf.pending_count() == 5

    failures = {"left": 2}

    def flaky_sender(row):
        if failures["left"] > 0:
            failures["left"] -= 1
            raise ConnectionError("tunnel dropout")
        delivered.append(row)

    delivered = []
    with pytest.raises(ConnectionError):
        buf.flush(flaky_sender)
    # Nothing acknowledged => nothing lost.
    assert buf.pending_count() == 5
    sent = buf.flush(delivered.append)
    assert sent == 5 and buf.pending_count() == 0
    assert [d["trip"] for d in delivered] == [0, 1, 2, 3, 4]
    buf.close()


def test_batch_accepts_trip_vectors_end_to_end():
    import uuid

    from fastapi.testclient import TestClient

    from carbonq.api.main import app
    from carbonq.edge.vectorizer import vectorize_pings as vp

    client = TestClient(app)
    user_id = f"edge-user-{uuid.uuid4().hex[:8]}"
    vec = vp(_bengaluru_commute(60))
    res = client.post(
        "/api/v1/activities/batch",
        json={
            "user_id": user_id,
            "activity_date": "2026-10-04",
            "trip_vectors": [
                {
                    "mode": "car",
                    "km": vec.km,
                    "missingness_mask": build_mask({"km_car": True}),
                }
            ],
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert len(body["trip_vectors_accepted"]) == 1
    item = body["items"][0]
    assert item["quality_grade"] == "tier3_sensor_telemetry"

    empty = client.post(
        "/api/v1/activities/batch",
        json={"user_id": user_id, "activity_date": "2026-10-04"},
    )
    assert empty.status_code == 422
