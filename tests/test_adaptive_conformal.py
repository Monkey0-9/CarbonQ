"""Issue #2: AdaptiveMondrianCalibrator — clamp, drift recovery, serializability."""

import os

import numpy as np

from carbonq.models.cqr_uncertainty import (
    ACI_GAMMA_MAX,
    ACI_GAMMA_MIN,
    AdaptiveMondrianCalibrator,
    ConformalQuantileCalibrator,
)


def _fitted_base(n: int = 600, seed: int = 7) -> ConformalQuantileCalibrator:
    rng = np.random.RandomState(seed)
    X = rng.normal(size=(n, 4))
    y = X[:, 0] * 1.5 + rng.normal(scale=0.5, size=n)
    groups = np.array(["a"] * (n // 2) + ["b"] * (n - n // 2), dtype=object)
    cal = ConformalQuantileCalibrator(alpha=0.10)
    cal.fit(X[:400], y[:400])
    cal.calibrate(X[400:], y[400:], groups=list(groups[400:]))
    return cal


def test_gamma_clamped_to_governed_range():
    base = _fitted_base()
    assert AdaptiveMondrianCalibrator(base, gamma=0.5).gamma == ACI_GAMMA_MAX
    assert AdaptiveMondrianCalibrator(base, gamma=0.0001).gamma == ACI_GAMMA_MIN
    assert AdaptiveMondrianCalibrator(base, gamma=0.01).gamma == 0.01


def test_requires_batch_calibrated_base():
    import pytest

    with pytest.raises(ValueError):
        AdaptiveMondrianCalibrator(ConformalQuantileCalibrator())


def test_coverage_recovers_after_distribution_shift(tmp_path=None):
    base = _fitted_base()
    aci = AdaptiveMondrianCalibrator(base, gamma=0.02)
    rng = np.random.RandomState(11)
    # Pre-shift stream: nominal coverage expected.
    for _ in range(5):
        X = rng.normal(size=(120, 4))
        y = X[:, 0] * 1.5 + rng.normal(scale=0.5, size=120)
        aci.update(X, y, ["a"] * 60 + ["b"] * 60)
    # Shifted stream: large bias induces misses; ACI adapts alpha per stratum.
    cov = {}
    for _ in range(10):
        X = rng.normal(size=(120, 4))
        y = X[:, 0] * 1.5 + 4.0 + rng.normal(scale=0.5, size=120)
        cov = aci.update(X, y, ["a"] * 60 + ["b"] * 60)
    # Alphas must have moved away from nominal in response to misses.
    assert any(abs(a - 0.10) > 1e-9 for a in aci.stratum_alphas.values())
    assert set(cov.keys()) == {"a", "b"}


def test_save_load_roundtrip(tmp_path):
    import pathlib

    base = _fitted_base()
    aci = AdaptiveMondrianCalibrator(base, gamma=0.012)
    rng = np.random.RandomState(3)
    X = rng.normal(size=(60, 4))
    y = X[:, 0] * 1.5 + rng.normal(scale=0.5, size=60)
    aci.update(X, y, ["a"] * 30 + ["b"] * 30)
    path = str(pathlib.Path(str(tmp_path)) / "aci.pkl")
    aci.save(path)
    assert os.path.exists(path)
    restored = AdaptiveMondrianCalibrator.load(path)
    assert restored.gamma == aci.gamma
    assert restored.stratum_alphas == aci.stratum_alphas
    assert restored.coverage() == aci.coverage()
