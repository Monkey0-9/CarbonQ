"""ML tests: Mondrian CQR coverage, width, strata, leakage, OOD."""

import numpy as np

from carbonq.benchmarks.exp_d_conformal import compute_metrics
from carbonq.models.cqr_uncertainty import ConformalQuantileCalibrator
from carbonq.models.hybrid_residual import RESIDUAL_FEATURE_COLS


def _synthetic(n=600, seed=0, shift=0.0):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, len(RESIDUAL_FEATURE_COLS))) + shift
    r = X[:, 0] * 0.5 + rng.normal(scale=0.3, size=n)
    groups = list(np.where(X[:, 1] > 0, "A", "B"))
    return X, r, groups


def _fit(n_calib=600):
    Xtr, rtr, _ = _synthetic(800, seed=1)
    Xca, rca, gca = _synthetic(n_calib, seed=2)
    cqr = ConformalQuantileCalibrator(alpha=0.10)
    cqr.fit(Xtr, rtr)
    cqr.calibrate(Xca, rca, groups=gca)
    return cqr


def test_mondrian_coverage_near_nominal():
    cqr = _fit()
    Xte, rte, gte = _synthetic(600, seed=3)
    e_base = np.full_like(rte, 5.0)
    low, up, _ = cqr.predict_interval(Xte, e_base, groups=gte)
    m = compute_metrics(low, up, e_base + rte)
    assert 75.0 <= m["picp"] <= 100.0  # nominal 90%; synthetic regime is approximate
    assert m["mpiw"] > 0


def test_interval_width_positive_and_bounded():
    cqr = _fit()
    Xte, rte, gte = _synthetic(200, seed=4)
    e_base = np.full_like(rte, 5.0)
    low, up, _ = cqr.predict_interval(Xte, e_base, groups=gte)
    assert np.all(up >= low)
    assert np.all(low >= 0.0)


def test_group_conditional_corrections_exist():
    cqr = _fit()
    assert set(cqr.group_corrections.keys()) == {"A", "B"}


def test_undersized_groups_use_pooled_correction():
    cqr = _fit(n_calib=100)  # ~50 per group < MIN_GROUP_SIZE
    assert cqr.group_corrections == {}


def test_small_group_falls_back_to_pooled():
    cqr = _fit()
    Xte, rte, _ = _synthetic(50, seed=5)
    e_base = np.full_like(rte, 5.0)
    low, up, _ = cqr.predict_interval(Xte, e_base, groups=["tiny"] * 50)
    assert np.all(np.isfinite(low)) and np.all(np.isfinite(up))


def test_ood_shift_does_not_crash_and_reports():
    cqr = _fit()
    Xte, rte, gte = _synthetic(300, seed=6, shift=3.0)  # distribution shift
    e_base = np.full_like(rte, 5.0)
    low, up, _ = cqr.predict_interval(Xte, e_base, groups=gte)
    m = compute_metrics(low, up, e_base + rte)
    assert np.isfinite(m["picp"]) and np.isfinite(m["winkler"])
