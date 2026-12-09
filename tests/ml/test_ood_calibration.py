"""Data-calibrated OOD detector: fit, persist, and serving resolution.

The served pipeline used a hardcoded diagonal prior forever. Training now fits
a Mahalanobis manifold on the actual training population and serving prefers
that artifact; these tests cover both the artifact contract and the fallback.
"""

import numpy as np

from carbonq.models import ood_detector as ood_module
from carbonq.models.ood_detector import OutOfDistributionDetector


def _population(n: int = 500, seed: int = 0) -> np.ndarray:
    rng = np.random.RandomState(seed)
    X = rng.normal(size=(n, 15))
    X[:, 0] = np.abs(X[:, 0]) * 10.0  # km_car
    X[:, 3] = np.abs(X[:, 3]) * 4.0  # kWh
    X[:, 14] = 5.0 + np.abs(X[:, 14])  # e_base
    return X


def test_fitted_detector_separates_in_distribution_from_extreme():
    X = _population()
    detector = OutOfDistributionDetector.fit_from_data(
        X, feature_names=[f"f{i}" for i in range(15)]
    )

    centre = X.mean(axis=0, keepdims=True)
    _, status, conf, _ = detector.score_features(centre)
    assert status == "IN_DISTRIBUTION"
    assert conf == "HIGH"

    far = centre.copy()
    far[0, 0] = 900.0
    far[0, 14] = 200.0
    _, status_far, conf_far, warning = detector.score_features(far)
    assert status_far == "FAR_OOD"
    assert conf_far == "LOW"
    assert warning


def test_save_load_preserves_decision_boundary(tmp_path):
    X = _population()
    detector = OutOfDistributionDetector.fit_from_data(X)
    path = str(tmp_path / "ood_detector.pkl")
    detector.save(path)

    loaded = OutOfDistributionDetector.load(path)
    probe = X[:20]
    assert np.isclose(detector.score_features(probe)[0], loaded.score_features(probe)[0])


def test_serving_prefers_checkpoint_and_falls_back(monkeypatch, tmp_path):
    X = _population()
    fitted = OutOfDistributionDetector.fit_from_data(X)
    fitted.save(str(tmp_path / "ood_detector.pkl"))

    monkeypatch.setattr(
        "carbonq.core.config.get_settings",
        lambda: type("S", (), {"MODEL_PATH": str(tmp_path)})(),
    )
    ood_module.reset_ood_detector()
    resolved = ood_module.get_ood_detector()
    assert resolved is not ood_module.default_ood_detector
    assert np.allclose(resolved.mean, fitted.mean)

    # Missing artifact degrades to the static prior, never to no screening.
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setattr(
        "carbonq.core.config.get_settings",
        lambda: type("S", (), {"MODEL_PATH": str(empty)})(),
    )
    ood_module.reset_ood_detector()
    assert ood_module.get_ood_detector() is ood_module.default_ood_detector
    ood_module.reset_ood_detector()
