"""
Test Suite: Out-Of-Distribution (OOD) Detector & Distribution Shift Safety
Verifies Mahalanobis distance scoring, confidence degradation, and extreme input protection.
"""

import numpy as np
from carbonq.models.ood_detector import OutOfDistributionDetector, default_ood_detector
from carbonq.core.calculation_engine import run_calculation


def test_ood_detector_nominal_activity():
    """Typical daily activities must score IN_DISTRIBUTION with HIGH confidence."""
    # [km_car, km_metro, km_2w, kwh, food, waste, goods, temp, cdd, temp_dev, cong, occ, sin, cos, e_base]
    nominal_feats = np.array([[18.0, 5.0, 0.0, 4.5, 2.5, 1.0, 0.2, 28.0, 4.0, 6.0, 1.25, 1, 0.0, 1.0, 6.5]])
    score, status, conf, warning = default_ood_detector.score_features(nominal_feats)
    assert status == "IN_DISTRIBUTION"
    assert conf == "HIGH"
    assert warning is None
    assert score < 3.5


def test_ood_detector_extreme_activity():
    """Extreme inputs (e.g. 1000 kWh/day or 1500 km car) must trigger FAR_OOD and LOW confidence."""
    extreme_feats = np.array([[1500.0, 0.0, 0.0, 800.0, 2.5, 1.0, 0.2, 28.0, 4.0, 6.0, 1.25, 1, 0.0, 1.0, 400.0]])
    score, status, conf, warning = default_ood_detector.score_features(extreme_feats)
    assert status == "FAR_OOD"
    assert conf == "LOW"
    assert warning is not None
    assert score >= 5.5


def test_ood_in_canonical_calculation_pipeline():
    """Verify that run_calculation embeds ood_status and ood_score in the contract."""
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
        }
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
