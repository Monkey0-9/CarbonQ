"""Unit tests for the drift-detection policy used by the automation cycle."""

import numpy as np

from carbonq.automation.cycle import build_report
from carbonq.automation.drift import (
    DECISION_NONE,
    DECISION_RETRAIN,
    DECISION_WATCH,
    DriftThresholds,
    evaluate_drift,
    mahalanobis_distances,
    population_stability_index,
)


def _gaussian(rows=2000, cols=3, shift=0.0, seed=7):
    rng = np.random.RandomState(seed)
    return rng.normal(loc=shift, scale=1.0, size=(rows, cols))


def test_psi_is_zero_for_identical_distributions():
    data = _gaussian()
    assert population_stability_index(data[:, 0], data[:, 0]) == 0.0


def test_psi_flags_large_shift():
    reference = _gaussian(shift=0.0)
    current = _gaussian(shift=4.0)
    psi = population_stability_index(reference[:, 0], current[:, 0])
    assert psi > DriftThresholds().psi_retrain


def test_mahalanobis_rejects_width_mismatch():
    try:
        mahalanobis_distances(np.zeros((10, 2)), np.zeros((10, 3)))
    except ValueError:
        return
    raise AssertionError("expected ValueError on feature-width mismatch")


def test_stable_population_is_not_retrained():
    reference = _gaussian(seed=1)
    current = _gaussian(seed=2)
    report = evaluate_drift(reference, current, ["a", "b", "c"])
    assert report.decision == DECISION_NONE
    assert report.outlier_rate < DriftThresholds().outlier_watch


def test_shifted_population_requests_retrain():
    reference = _gaussian(seed=3)
    current = _gaussian(shift=5.0, seed=4)
    report = evaluate_drift(reference, current, ["a", "b", "c"])
    assert report.decision == DECISION_RETRAIN
    assert report.max_psi > DriftThresholds().psi_retrain
    assert report.reasons


def test_cycle_report_runs_neural_and_ml_signals():
    report = build_report(window_days=14)
    assert report["status"] == "ok"
    assert report["decision"] in (DECISION_NONE, DECISION_WATCH, DECISION_RETRAIN)
    assert report["neural_available"] is True
    assert report["sample_sizes"]["reference"] > 0
    assert report["sample_sizes"]["current"] > 0
    assert report["artifacts"]["carbon_autoencoder.pt"].startswith("sha256:")


def test_neural_ratio_escalates_to_watch():
    reference = _gaussian(seed=5)
    current = _gaussian(seed=6)
    report = evaluate_drift(
        reference,
        current,
        ["a", "b", "c"],
        recon_mae_reference=1.0,
        recon_mae_current=1.4,
    )
    assert report.decision == DECISION_WATCH
    assert report.recon_ratio == 1.4
    assert report.neural_available is True
