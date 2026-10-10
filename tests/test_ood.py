"""
Test Suite: Out-Of-Distribution (OOD) Detector & Distribution Shift Safety
Verifies Mahalanobis distance, confidence, and extreme input protection.
"""

import numpy as np

from carbonq.core.calculation_engine import run_calculation
from carbonq.models.ood_detector import default_ood_detector


def test_ood_detector_nominal_activity():
    """Typical daily activities must score IN_DISTRIBUTION with HIGH."""
    # [km_car, km_metro, km_2w, kwh, food, waste, goods,
    #  temp, cdd, temp_dev, cong, occ, sin, cos, e_base]
    nominal_feats = np.array(
        [[18.0, 5.0, 0.0, 4.5, 2.5, 1.0, 0.2, 28.0, 4.0, 6.0, 1.25, 1, 0.0, 1.0, 6.5]]
    )
    score, status, conf, warning = default_ood_detector.score_features(nominal_feats)
    assert status == "IN_DISTRIBUTION"
    assert conf == "HIGH"
    assert warning is None
    assert score < 3.5


def test_ood_detector_extreme_activity():
    """Extreme inputs must trigger FAR_OOD and LOW confidence."""
    extreme_feats = np.array(
        [[1500.0, 0.0, 0.0, 800.0, 2.5, 1.0, 0.2, 28.0, 4.0, 6.0, 1.25, 1, 0.0, 1.0, 400.0]]
    )
    score, status, conf, warning = default_ood_detector.score_features(extreme_feats)
    assert status == "FAR_OOD"
    assert conf == "LOW"
    assert warning is not None
    assert score >= 5.5


def test_ood_in_canonical_calculation_pipeline():
    """Verify run_calculation embeds ood_status and ood_score in contract."""
    activities = [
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
    res = run_calculation(
        user_id="ood_test_user",
        calculation_date="2026-10-05",
        activities=activities,
        context={"ambient_temp_c": 28.0, "congestion_index": 1.2},
    )
    contract = res["contract"]
    assert contract.ood_status in ("IN_DISTRIBUTION", "NEAR_OOD", "FAR_OOD")
    assert contract.ood_score >= 0.0


def test_extreme_ood_propagation_and_metrics():
    """Verify extreme inputs propagate FAR_OOD and increment metrics collector."""
    from carbonq.core.metrics import metrics_collector

    initial_ood_count = metrics_collector.ood_detections_count
    extreme_activities = [
        {
            "category": "transport",
            "activity_type": "car_petrol_compact",
            "raw_quantity": 1500.0,
            "raw_unit": "km",
        },
        {
            "category": "electricity",
            "activity_type": "grid_power_net",
            "raw_quantity": 800.0,
            "raw_unit": "kWh",
        },
    ]
    res = run_calculation(
        user_id="extreme_user",
        calculation_date="2026-10-05",
        activities=extreme_activities,
        context={"ambient_temp_c": 45.0, "congestion_index": 2.5},
    )
    contract = res["contract"]
    assert contract.ood_status == "FAR_OOD"
    assert contract.ood_score >= 6.0
    assert contract.conformal_uncertainty.confidence_level == 0.70
    assert metrics_collector.ood_detections_count == initial_ood_count + 1
