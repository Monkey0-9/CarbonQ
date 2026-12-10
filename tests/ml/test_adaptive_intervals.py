"""Adaptive conformal intervals: the online alpha must reach the served interval.

Regression for a real defect: ``AdaptiveMondrianCalibrator`` updated its
per-stratum alpha on every batch but scored/constructed intervals with the
base calibrator's *fixed* batch correction, so adaptation never changed the
interval width. These tests pin the corrected behaviour.
"""

import numpy as np
import pytest

from carbonq.models.cqr_uncertainty import (
    AdaptiveMondrianCalibrator,
    ConformalQuantileCalibrator,
)


def _fitted_base(n: int = 1200, seed: int = 7) -> ConformalQuantileCalibrator:
    rng = np.random.RandomState(seed)
    X = rng.normal(size=(n, 4))
    y = X[:, 0] * 1.5 + rng.normal(scale=0.5, size=n)
    groups = np.array((["a", "b"] * (n // 2))[:n], dtype=object)
    cal = ConformalQuantileCalibrator(alpha=0.10)
    cal.fit(X[:800], y[:800])
    cal.calibrate(X[800:], y[800:], groups=list(groups[800:]))
    return cal


def test_calibration_scores_are_retained_and_survive_roundtrip(tmp_path):
    base = _fitted_base()
    assert len(base.calibration_scores) > 0
    assert set(base.group_calibration_scores) == {"a", "b"}

    path = str(tmp_path / "cqr.pkl")
    base.save(path)
    loaded = ConformalQuantileCalibrator.load(path)

    assert np.allclose(loaded.calibration_scores, base.calibration_scores)
    assert set(loaded.group_calibration_scores) == {"a", "b"}


def test_explicit_alpha_widens_intervals_monotonically():
    base = _fitted_base()
    X = np.zeros((1, 4))
    e_base = np.array([5.0])

    _, _, wide = base.predict_interval_at_alpha(X, e_base, alpha=0.01)
    _, _, nominal = base.predict_interval_at_alpha(X, e_base, alpha=0.10)
    _, _, narrow = base.predict_interval_at_alpha(X, e_base, alpha=0.40)

    assert wide[0] > nominal[0] > narrow[0]


def test_aci_adaptation_changes_served_interval_width():
    base = _fitted_base()
    aci = AdaptiveMondrianCalibrator(base, gamma=0.02)
    X = np.random.RandomState(11).normal(size=(120, 4))
    groups = ["a"] * 120

    _, _, before = aci.predict_interval(X, np.zeros(len(X)), groups)

    # Persistent biased misses: the true residual is far above the centre.
    rng = np.random.RandomState(12)
    for _ in range(8):
        y = X[:, 0] * 1.5 + 4.0 + rng.normal(scale=0.5, size=len(X))
        aci.update(X, y, groups)

    _, _, after = aci.predict_interval(X, np.zeros(len(X)), groups)

    assert aci.stratum_alphas["a"] < 0.10
    assert after.mean() > before.mean(), (
        "adapted alpha did not widen the served interval: "
        f"before={before.mean():.4f} after={after.mean():.4f}"
    )


def test_adapted_intervals_cover_shifted_stream_better_than_static():
    base = _fitted_base()
    aci = AdaptiveMondrianCalibrator(base, gamma=0.02)
    rng = np.random.RandomState(21)
    X = rng.normal(size=(120, 4))
    groups = ["a"] * 120
    shifted_y = X[:, 0] * 1.5 + 4.0 + rng.normal(scale=0.5, size=len(X))

    for _ in range(12):
        aci.update(X, shifted_y, groups)

    zeros = np.zeros(len(X))
    static_lo, static_hi, _ = base.predict_interval(X, zeros, groups=groups)
    adapt_lo, adapt_hi, _ = aci.predict_interval(X, zeros, groups)

    static_cov = np.mean((shifted_y >= static_lo) & (shifted_y <= static_hi))
    adapt_cov = np.mean((shifted_y >= adapt_lo) & (shifted_y <= adapt_hi))

    assert adapt_cov >= static_cov, (
        f"adapted coverage {adapt_cov:.3f} below static {static_cov:.3f}"
    )


def test_legacy_calibrator_without_scores_still_serves_intervals():
    base = _fitted_base()
    base.calibration_scores = np.array([], dtype=float)
    base.group_calibration_scores = {}

    aci = AdaptiveMondrianCalibrator(base, gamma=0.02)
    X = np.zeros((3, 4))
    lo, hi, width = aci.predict_interval(X, np.ones(3), groups=["a"] * 3)

    assert np.all(hi >= lo)
    assert np.all(np.isfinite(width))


def test_legacy_group_corrections_survive_refactor():
    """Pre-score checkpoints keep their Mondrian corrections (no pooled collapse)."""
    base = _fitted_base()
    wide_group = max(base.group_corrections, key=base.group_corrections.get)
    narrow_group = min(base.group_corrections, key=base.group_corrections.get)
    assert base.group_corrections[wide_group] > base.group_corrections[narrow_group]

    # Simulate a legacy artifact: corrections retained, raw scores absent.
    base.calibration_scores = np.array([], dtype=float)
    base.group_calibration_scores = {}

    X = np.zeros((2, 4))
    _, _, width = base.predict_interval(X, np.ones(2), groups=[wide_group, narrow_group])
    assert width[0] > width[1]


def test_group_length_mismatch_raises():
    base = _fitted_base()
    aci = AdaptiveMondrianCalibrator(base, gamma=0.02)
    with pytest.raises(ValueError):
        aci.predict_interval(np.zeros((2, 4)), np.ones(2), groups=["a"])


def test_uncertainty_api_routes_wired_and_update_state():
    from fastapi.testclient import TestClient

    from carbonq.api.main import app
    from carbonq.core import aci_state
    from carbonq.core.security import create_access_token

    base = _fitted_base()
    aci = AdaptiveMondrianCalibrator(base, gamma=0.05)
    aci_state.set_aci_state(aci)
    try:
        client = TestClient(app)
        token = create_access_token("aci-tester", "USER")
        headers = {"Authorization": f"Bearer {token}"}

        get_resp = client.get("/api/v1/uncertainty/adaptive", headers=headers)
        assert get_resp.status_code == 200
        assert get_resp.json()["status"] == "adaptive_state_current"

        feedback_body = {
            "observations": [{"stratum": "a", "covered": False}],
            "persist": False,
        }

        # The ACI error budget is global: an ordinary USER must not be able to
        # shift the coverage intervals served to every other tenant.
        forbidden = client.post(
            "/api/v1/uncertainty/feedback", json=feedback_body, headers=headers
        )
        assert forbidden.status_code == 403

        researcher_token = create_access_token("aci-tester", "RESEARCHER")
        post_resp = client.post(
            "/api/v1/uncertainty/feedback",
            json=feedback_body,
            headers={"Authorization": f"Bearer {researcher_token}"},
        )
        assert post_resp.status_code == 200
        body = post_resp.json()
        assert body["status"] == "adaptive_state_updated"
        assert body["observations_ingested"] == 1
        assert body["persisted"] is False
    finally:
        aci_state.reset_aci_state()
